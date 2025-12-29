import os
import time
import queue
import logging
import tempfile
import asyncio
import io
import threading
import numpy as np
import sounddevice as sd
import soundfile as sf
import webrtcvad
from dotenv import load_dotenv

# Core Logic
from core import VoiceBot

# ---------------- Logging ----------------
logging.basicConfig(level=logging.INFO, format='[%(asctime)s] %(levelname)s: %(message)s')
logger = logging.getLogger("assistant_bot")

# ---------------- Config ----------------
load_dotenv()

# Audio Recording Config
SAMPLE_RATE = 16000
CHANNELS = 1
SAMPLE_WIDTH = 2
FRAME_DURATION_MS = 20
VAD_AGGRESSIVENESS = 2
SILENCE_DURATION_MS = 700
MAX_TURN_SECONDS = 30
MIN_VOICED_MS = 400

# ---------------- Globals ----------------
# Queue for audio playback (Thread-safe)
# Items in queue: (numpy_array, sample_rate) or None (to signal stop)
audio_queue = queue.Queue()

# Initialize Bot Core
bot = VoiceBot()

# ---------------- Playback Worker (Thread) ----------------

def playback_worker():
    """
    Runs in a separate thread. continuously pulls audio from the queue 
    and plays it. This ensures playback never blocks the LLM/Network loop.
    """
    while True:
        try:
            item = audio_queue.get()
            if item is None:
                break  # Sentinel to stop thread if needed
            
            data, fs = item
            # sd.play is non-blocking, but we need to wait here 
            # so we don't overlap audio segments in the queue
            sd.play(data, samplerate=fs)
            sd.wait() 
            
            audio_queue.task_done()
        except Exception as e:
            logger.error(f"Playback thread error: {e}")

# Start the player thread immediately
player_thread = threading.Thread(target=playback_worker, daemon=True)
player_thread.start()

# ---------------- Audio capture (VAD) ----------------

def record_until_silence() -> str | None:
    # Clear the queue from previous interaction to stop overlapping old speech
    # if user interrupts (optional but good UX)
    while not audio_queue.empty():
        try:
            audio_queue.get_nowait()
        except queue.Empty:
            pass

    vad = webrtcvad.Vad(VAD_AGGRESSIVENESS)
    frame_samples = int(SAMPLE_RATE * (FRAME_DURATION_MS / 1000.0))
    frame_bytes = frame_samples * SAMPLE_WIDTH

    speech_frames = []
    started = False
    silence_ms = 0
    voiced_ms = 0
    
    q_frames: "queue.Queue[bytes]" = queue.Queue()

    def audio_callback(indata, frames, time_info, status):
        if status:
            logger.warning("Audio status: %s", status)
        data_int16 = (indata[:, 0] * 32767.0).astype(np.int16)
        buf = data_int16.tobytes()
        audio_callback.remainder += buf
        while len(audio_callback.remainder) >= frame_bytes:
            chunk = audio_callback.remainder[:frame_bytes]
            audio_callback.remainder = audio_callback.remainder[frame_bytes:]
            q_frames.put(chunk)

    audio_callback.remainder = b""  # type: ignore

    stream = sd.InputStream(
        samplerate=SAMPLE_RATE, channels=CHANNELS, dtype='float32', 
        blocksize=frame_samples, callback=audio_callback
    )
    
    start_time = time.time()
    logger.info("Listening...")

    try:
        with stream:
            while True:
                try:
                    frame = q_frames.get(timeout=0.1)
                except queue.Empty:
                    if started and (time.time() - start_time > MAX_TURN_SECONDS):
                        break
                    continue

                is_speech = vad.is_speech(frame, SAMPLE_RATE)

                if not started:
                    if is_speech:
                        started = True
                        start_time = time.time()
                        speech_frames.append(frame)
                        silence_ms = 0
                        voiced_ms = FRAME_DURATION_MS
                else:
                    speech_frames.append(frame)
                    if is_speech:
                        silence_ms = 0
                        voiced_ms += FRAME_DURATION_MS
                    else:
                        silence_ms += FRAME_DURATION_MS
                        if silence_ms >= SILENCE_DURATION_MS and voiced_ms >= MIN_VOICED_MS:
                            break
        
        if not speech_frames:
            return None

        fd, path = tempfile.mkstemp(prefix="utterance_", suffix=".wav")
        os.close(fd)
        samples = np.frombuffer(b"".join(speech_frames), dtype=np.int16)
        sf.write(path, samples, SAMPLE_RATE, subtype='PCM_16')
        return path

    except KeyboardInterrupt:
        return None

# ---------------- Main Loop ----------------

def main():
    history = [
        {"role": "system", "content": "You are a helpful voice assistant. Keep answers concise."}
    ]
    
    logger.info(f"Bot ready.")
    
    try:
        while True:
            # 1. Listen (Blocking Main Thread)
            wav_path = record_until_silence()
            if not wav_path:
                continue
            
            # 2. Transcribe
            try:
                user_text = bot.transcribe(wav_path)
                logger.info(f"User: {user_text}")
            except Exception as e:
                logger.error(f"STT Error: {e}")
                if os.path.exists(wav_path): os.remove(wav_path)
                continue
            finally:
                if os.path.exists(wav_path):
                    os.remove(wav_path)

            if not user_text:
                continue

            # 3. Think & Stream (Async)
            # This triggers the LLM -> Queue -> Playback Thread pipeline
            try:
                # We need to run the async generator in the sync loop
                # Since we can't easily iterate an async generator in sync code without a helper,
                # we'll wrap the iteration in an async function and run it.
                
                async def run_interaction():
                    full_reply = ""
                    async for text_chunk, audio_chunk in bot.process_turn_stream(history, user_text):
                        if text_chunk:
                            full_reply += text_chunk
                            # print(text_chunk, end="", flush=True) 
                        
                        if audio_chunk:
                            data, fs = bot.mp3_to_pcm(audio_chunk)
                            audio_queue.put((data, fs))
                    return full_reply

                full_reply = asyncio.run(run_interaction())
                
                # Update history
                history.append({"role": "user", "content": user_text})
                history.append({"role": "assistant", "content": full_reply})
                
                if len(history) > 10:
                    history = [history[0]] + history[-9:]
                    
            except Exception as e:
                logger.error(f"Interaction Error: {e}")
            
            # Optional: Wait for playback to fully finish before listening again?
            audio_queue.join()

    except KeyboardInterrupt:
        logger.info("Shutting down...")

if __name__ == "__main__":
    main()