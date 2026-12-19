"""All speech stays in memory. No browser speech APIs or model downloads."""

from collections import deque
import importlib.util
import io
import os
import shutil
import subprocess
import threading
import wave
import numpy as np
from .local import HOME, ROOT


def checkpoints():
    result = {}
    for variant in ("tiny", "base", "small", "medium"):
        paths = [ROOT / "models/asr" / variant]
        paths += list(
            (
                HOME
                / ".cache/huggingface/hub"
                / ("models--Systran--faster-whisper-" + variant)
                / "snapshots"
            ).glob("*")
        )
        for path in paths:
            if all(
                (path / file).is_file()
                for file in ("model.bin", "config.json", "tokenizer.json")
            ):
                result[variant] = path
                break
    return result


def espeak():
    return shutil.which("espeak-ng") or shutil.which("espeak")


def voices():
    result = []
    if os.name == "nt" and importlib.util.find_spec("win32com"):
        import pythoncom
        from win32com.client import Dispatch

        pythoncom.CoInitialize()
        try:
            speaker = Dispatch("SAPI.SpVoice")
            collection = speaker.GetVoices()
            for i in range(collection.Count):
                token = collection.Item(i)
                lcid = int(token.GetAttribute("Language").split(";")[0], 16) & 1023
                if lcid in (9, 57):
                    result.append(
                        dict(
                            id="sapi-" + str(i),
                            name=token.GetDescription(),
                            lang="hi" if lcid == 57 else "en",
                        )
                    )
        except Exception:
            try:
                token = speaker.Voice
                lang = int(token.GetAttribute("Language").split(";")[0], 16) & 1023
                if lang in (9, 57):
                    result.append(
                        dict(
                            id="sapi-default",
                            name=token.GetDescription(),
                            lang="hi" if lang == 57 else "en",
                        )
                    )
            except Exception:
                pass
        finally:
            token = collection = speaker = stream = None
            pythoncom.CoUninitialize()
    if espeak():
        codes = subprocess.run(
            [espeak(), "--voices"], capture_output=True, timeout=4
        ).stdout.decode(errors="ignore")
        for lang in ("en", "hi"):
            if any(
                x.split()[1].split("-")[0] == lang
                for x in codes.splitlines()
                if len(x.split()) >= 2
            ):
                result.append(
                    dict(
                        id="espeak-" + lang,
                        name="eSpeak NG · " + lang.upper(),
                        lang=lang,
                    )
                )
    return result


def capabilities():
    fast = bool(importlib.util.find_spec("faster_whisper"))
    paths = checkpoints()
    allowed = [k for k in paths if fast or k in ("tiny", "base")]
    return dict(
        voices=voices(),
        asr=allowed,
        backend="faster-whisper" if fast else "Whisper · NumPy CPU",
        vad="Adaptive energy",
        recording=False,
    )


class Recognition:
    def __init__(self):
        self.lock = threading.Lock()
        self.name = None
        self.model = None

    def transcribe(self, pcm, lang, variant):
        with self.lock:
            if self.name != variant:
                folder = checkpoints()[variant]
                self.fast = bool(importlib.util.find_spec("faster_whisper"))
                if self.fast:
                    from faster_whisper import WhisperModel

                    self.model = WhisperModel(
                        str(folder),
                        device="cpu",
                        compute_type="int8",
                        local_files_only=True,
                        cpu_threads=4,
                    )
                else:
                    from .whisper_numpy import NumpyWhisper

                    self.model = NumpyWhisper(folder)
                self.name = variant
            if not self.fast:
                return self.model.transcribe(pcm, lang)
            segments, _ = self.model.transcribe(
                np.frombuffer(pcm, dtype="<i2").astype("f") / 32768,
                language={"hi": "hi", "en": "en"}.get(lang),
                beam_size=1,
                without_timestamps=True,
                condition_on_previous_text=False,
            )
            return "".join(seg.text for seg in segments).strip()


def synthesize(text, voice, speed):
    if voice.startswith("sapi-"):
        import pythoncom
        from win32com.client import Dispatch

        pythoncom.CoInitialize()
        try:
            speaker = Dispatch("SAPI.SpVoice")
            if voice != "sapi-default":
                speaker.Voice = speaker.GetVoices().Item(int(voice[5:]))
            speaker.Rate = round((speed - 1) * 7)
            stream = Dispatch("SAPI.SpMemoryStream")
            stream.Format.Type = 18  # 16 kHz 16-bit mono
            speaker.AudioOutputStream = stream
            speaker.Speak(text[:800], 16)  # SPF_IS_NOT_XML
            return 16000, bytes(stream.GetData())
        finally:
            token = collection = speaker = stream = None
            pythoncom.CoUninitialize()
    if voice not in {"espeak-en", "espeak-hi"} or not espeak():
        raise ValueError
    wav = subprocess.run(
        [
            espeak(),
            "-v",
            voice[-2:],
            "-s",
            str(round(160 * speed)),
            "--stdout",
            "--stdin",
        ],
        input=text[:800].encode(),
        capture_output=True,
        timeout=10,
        check=True,
    ).stdout
    with wave.open(io.BytesIO(wav)) as w:
        if w.getnchannels() != 1 or w.getsampwidth() != 2:
            raise ValueError
        return w.getframerate(), w.readframes(60 * w.getframerate())


class TurnDetector:
    """20 ms frames, bounded preroll and a 620 ms hangover."""

    def __init__(self):
        self.noise = 0.003
        self.reset()

    def reset(self):
        self.pre = deque(maxlen=12)
        self.data = bytearray()
        self.hot = self.quiet = 0
        self.active = False

    def push(self, frame, playing=False, manual=False):
        level = float(
            np.sqrt(np.mean(np.square(np.frombuffer(frame, "<i2").astype("f") / 32768)))
        )
        loud = level > max(
            0.026 if playing else 0.012, self.noise * (4 if playing else 3)
        )
        if not self.active:
            self.pre.append(frame)
            if not loud:
                self.noise = 0.97 * self.noise + 0.03 * min(0.018, level)
            self.hot = self.hot + 1 if loud else 0
            if self.hot >= (7 if playing else 4) or manual:
                self.active = True
                self.data.extend(b"".join(self.pre))
                return "start"
        else:
            self.data.extend(frame)
            self.quiet = 0 if loud else self.quiet + 1
            if (self.quiet >= 31 and not manual) or len(self.data) >= 25 * 32000:
                return "end"

    def take(self):
        audio = bytes(self.data)
        self.reset()
        return audio
