import os
import logging
import asyncio
import json
import tempfile
import numpy as np
import soundfile as sf
import webrtcvad
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from core import VoiceBot

# Config
SAMPLE_RATE = 16000
FRAME_DURATION_MS = 20
VAD_AGGRESSIVENESS = 2
SILENCE_DURATION_MS = 700
MIN_VOICED_MS = 400

logging.basicConfig(level=logging.INFO, format='[%(asctime)s] %(levelname)s: %(message)s')
logger = logging.getLogger("Server")

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

bot = VoiceBot()

@app.websocket("/ws/audio")
async def audio_websocket(websocket: WebSocket):
    await websocket.accept()
    logger.info("Client connected")
    
    vad = webrtcvad.Vad(VAD_AGGRESSIVENESS)
    frame_samples = int(SAMPLE_RATE * (FRAME_DURATION_MS / 1000.0))
    frame_bytes = frame_samples * 2 # 16-bit PCM
    
    buffer = b""
    speech_frames = []
    is_speaking = False
    silence_ms = 0
    voiced_ms = 0
    
    history = [
        {"role": "system", "content": "You are a helpful voice assistant. Keep answers concise."}
    ]

    try:
        while True:
            message = await websocket.receive()
            
            if "bytes" in message:
                chunk = message["bytes"]
                buffer += chunk
                
                while len(buffer) >= frame_bytes:
                    frame = buffer[:frame_bytes]
                    buffer = buffer[frame_bytes:]
                    
                    # We assume client sends 16-bit PCM at 16kHz
                    is_speech = vad.is_speech(frame, SAMPLE_RATE)
                    
                    if not is_speaking:
                        if is_speech:
                            is_speaking = True
                            speech_frames.append(frame)
                            silence_ms = 0
                            voiced_ms = FRAME_DURATION_MS
                            await websocket.send_json({"type": "status", "content": "listening"})
                    else:
                        speech_frames.append(frame)
                        if is_speech:
                            silence_ms = 0
                            voiced_ms += FRAME_DURATION_MS
                        else:
                            silence_ms += FRAME_DURATION_MS
                            
                        if silence_ms >= SILENCE_DURATION_MS and voiced_ms >= MIN_VOICED_MS:
                            # End of speech detected
                            logger.info("Speech ended, processing...")
                            await websocket.send_json({"type": "status", "content": "thinking"})
                            
                            # Save to WAV
                            fd, path = tempfile.mkstemp(prefix="web_upload_", suffix=".wav")
                            os.close(fd)
                            
                            samples = np.frombuffer(b"".join(speech_frames), dtype=np.int16)
                            sf.write(path, samples, SAMPLE_RATE, subtype='PCM_16')
                            
                            # Reset VAD state
                            speech_frames = []
                            is_speaking = False
                            silence_ms = 0
                            voiced_ms = 0
                            
                            # Process
                            try:
                                user_text = bot.transcribe(path)
                                logger.info(f"User: {user_text}")
                                await websocket.send_json({"type": "transcription", "content": user_text})
                                
                                if user_text:
                                    full_reply = ""
                                    async for text_chunk, audio_chunk in bot.process_turn_stream(history, user_text):
                                        if text_chunk:
                                            full_reply += text_chunk
                                            await websocket.send_json({"type": "text_delta", "content": text_chunk})
                                        
                                        if audio_chunk:
                                            # Send audio bytes
                                            await websocket.send_bytes(audio_chunk)
                                    
                                    history.append({"role": "user", "content": user_text})
                                    history.append({"role": "assistant", "content": full_reply})
                                    if len(history) > 10:
                                        history = [history[0]] + history[-9:]
                                        
                                    await websocket.send_json({"type": "status", "content": "idle"})
                                else:
                                    await websocket.send_json({"type": "status", "content": "idle"})
                                    
                            except Exception as e:
                                logger.error(f"Processing Error: {e}")
                                await websocket.send_json({"type": "error", "content": str(e)})
                            finally:
                                if os.path.exists(path):
                                    os.remove(path)

            elif "text" in message:
                # Handle control messages if any
                pass

    except WebSocketDisconnect:
        logger.info("Client disconnected")
    except Exception as e:
        logger.error(f"WebSocket Error: {e}")
