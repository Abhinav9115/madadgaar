import asyncio
from collections import deque
from enum import Enum
import json
import re
import time
from fastapi import WebSocket, WebSocketDisconnect
from .speech import TurnDetector, Recognition, synthesize


asr = Recognition()
decode_gate = asyncio.Semaphore(1)
latencies = {k: deque(maxlen=100) for k in ("asr", "first_audio", "interruption")}


class State(str, Enum):
    IDLE = "IDLE"
    INITIALISING = "INITIALISING"
    LISTENING = "LISTENING"
    USER_SPEAKING = "USER_SPEAKING"
    TRANSCRIBING = "TRANSCRIBING"
    RETRIEVING = "RETRIEVING"
    THINKING = "THINKING"
    SYNTHESISING = "SYNTHESISING"
    ASSISTANT_SPEAKING = "ASSISTANT_SPEAKING"
    INTERRUPTED = "INTERRUPTED"
    MUTED = "MUTED"
    PAUSED = "PAUSED"
    ERROR = "ERROR"
    ENDED = "ENDED"


def diagnostics():
    return {
        k: dict(
            n=len(v),
            p50=round(sorted(v)[(len(v) - 1) // 2]),
            p95=round(sorted(v)[int(0.95 * len(v))]),
        )
        for k, v in latencies.items()
        if v
    }


async def recognize(pcm, options):
    async with decode_gate:
        job = asyncio.create_task(
            asyncio.to_thread(asr.transcribe, pcm, options.language, options.asr)
        )
        try:
            return await asyncio.shield(job)
        except asyncio.CancelledError:
            # No queue of abandoned CPU decoders after an interruption.
            await job
            raise


class Call:
    def __init__(self, sid, ws: WebSocket, options, respond):
        self.sid, self.ws, self.options, self.respond = sid, ws, options, respond
        self.vad = TurnDetector()
        self.turn = self.seq = 0
        self.state = State.IDLE
        self.muted = self.paused = self.playing = self.hold = False
        self.task = self.partial = None
        self.context = options.context
        self.last = None
        self.sending = asyncio.Lock()
        self.next_partial = 32000
        self.delivered = 0
        self.sentences = 0

    async def emit(self, event, state=None, turn=None, **extra):
        async with self.sending:
            if turn is not None and turn != self.turn:
                return
            if state:
                self.state = state
            self.seq += 1
            packet = dict(
                v=1,
                event=event,
                session=self.sid,
                seq=self.seq,
                turn=self.turn,
                timestamp=int(1000 * time.time()),
                state=self.state,
                **extra
            )
            await asyncio.wait_for(self.ws.send_json(packet), 4)

    async def cancel(self, reset=True):
        old = self.turn
        self.turn += 1
        for job in (self.task, self.partial):
            if job and not job.done():
                job.cancel()
        self.task = self.partial = None
        if reset:
            self.vad.reset()
        self.next_partial = 32000
        if self.playing or self.state in {
            State.THINKING,
            State.TRANSCRIBING,
            State.SYNTHESISING,
            State.RETRIEVING,
        }:
            await self.emit(
                "interruption.detected",
                State.INTERRUPTED,
                previous=old,
                delivered=self.delivered,
            )
        self.delivered = self.sentences = 0
        self.playing = False

    async def partial_text(self, t, pcm):
        try:
            text = await recognize(pcm, self.options)
            if t == self.turn and self.vad.active and text:
                await self.emit("transcript.partial", turn=t, text=text)
        except Exception:
            pass

    async def output(self, t, pcm, repeat=False):
        start = time.perf_counter()
        try:
            if not repeat:
                await self.emit("speech.ended", State.TRANSCRIBING, t)
                question = await asyncio.wait_for(recognize(pcm, self.options), 40)
                latencies["asr"].append((time.perf_counter() - start) * 1000)
                if not question.strip():
                    return await self.emit("transcript.empty", State.LISTENING, t)
                await self.emit("transcript.final", turn=t, text=question)
                await self.emit("retrieval.started", State.RETRIEVING, t)
                await self.emit("response.started", State.THINKING, t)
                response = await self.respond(question, self.context, self.options)
                if t != self.turn:
                    return
                self.last = (question, response)
                await self.emit("retrieval.completed", turn=t)
                await self.emit(
                    "response.citations", turn=t, citations=response["citations"]
                )
                await self.emit(
                    "response.text.delta", turn=t, answer=response, question=question
                )
            else:
                question, response = self.last
            lang = "hi" if response["language"] == "hi" else "en"
            voice = next(
                (
                    v
                    for v in self.options.voices
                    if v["id"] == self.options.voice and v["lang"] == lang
                ),
                None,
            )
            voice = voice or next(
                (v for v in self.options.voices if v["lang"] == lang), None
            )
            if not voice:
                return await self.emit(
                    "error",
                    State.LISTENING,
                    t,
                    message="No installed voice for this language. The answer is in captions.",
                )
            await self.emit("response.synthesis", State.SYNTHESISING, t)
            parts = re.split(r"(?<=[.?!।])\s+", response["spoken"])
            self.sentences = len(parts)
            for index, phrase in enumerate(parts):
                rate, audio = await asyncio.wait_for(
                    asyncio.to_thread(
                        synthesize, phrase, voice["id"], self.options.speed
                    ),
                    15,
                )
                if not audio:
                    raise ValueError("No samples")
                if t != self.turn:
                    return
                if not index:
                    latencies["first_audio"].append(
                        (time.perf_counter() - start) * 1000
                    )
                self.playing = True
                for i in range(0, len(audio), 8192):
                    chunk = audio[i : i + 8192]
                    async with self.sending:
                        if t != self.turn:
                            return
                        self.seq += 1
                        # JSON header + binary body sent as a serialized pair.
                        await asyncio.wait_for(
                            self.ws.send_json(
                                dict(
                                    v=1,
                                    event="response.audio.chunk",
                                    session=self.sid,
                                    turn=t,
                                    seq=self.seq,
                                    timestamp=int(time.time() * 1000),
                                    rate=rate,
                                    index=index,
                                    end=i + len(chunk) >= len(audio),
                                    total=len(parts),
                                )
                            ),
                            4,
                        )
                        await asyncio.wait_for(self.ws.send_bytes(chunk), 4)
                    await asyncio.sleep(0)
            await self.emit("response.completed", turn=t)
        except asyncio.CancelledError:
            raise
        except Exception:
            self.playing = False
            await self.emit(
                "error",
                State.ERROR,
                t,
                message="Local speech processing failed. Try a shorter turn or change engine.",
            )

    async def finish(self):
        if self.partial:
            self.partial.cancel()
        pcm = self.vad.take()
        if len(pcm) < 8000:
            return await self.emit("transcript.empty", State.LISTENING)
        self.task = asyncio.create_task(self.output(self.turn, pcm))

    async def frame(self, frame):
        if self.paused or self.muted or (self.options.ptt and not self.hold):
            return
        step = self.vad.push(frame, self.playing, self.hold)
        if step == "start":
            await self.cancel(False)
            await self.emit("speech.started", State.USER_SPEAKING)
        elif step == "end":
            self.hold = False
            await self.finish()
        elif len(self.vad.data) >= self.next_partial and (
            not self.partial or self.partial.done()
        ):
            self.partial = asyncio.create_task(
                self.partial_text(self.turn, bytes(self.vad.data))
            )
            self.next_partial += 48000

    async def control(self, p):
        e = p.get("event")
        if e == "session.end":
            return False
        if e in (
            "session.pause",
            "session.resume",
            "session.mute",
            "response.cancel",
            "session.configure",
        ):
            if e != "session.mute":
                await self.cancel()
            if e == "session.pause":
                self.paused = True
            if e == "session.resume":
                self.paused = False
            if e == "session.mute":
                self.muted = bool(p.get("muted"))
                if self.vad.active:
                    await self.cancel()
                self.vad.reset()
            if e == "session.configure":
                self.options = type(self.options).model_validate(
                    {
                        **self.options.model_dump(),
                        **{
                            k: v
                            for k, v in p.items()
                            if k in ("language", "speed", "voice", "ptt")
                        },
                    }
                )
            self.hold = False
            await self.emit(
                e,
                (
                    State.PAUSED
                    if self.paused
                    else State.MUTED if self.muted else State.LISTENING
                ),
            )
        elif e == "ptt.start":
            self.hold = True
        elif e == "ptt.end":
            self.hold = False
            if self.vad.active:
                await self.finish()
        elif e == "response.repeat" and self.last and not self.paused:
            await self.cancel()
            await self.emit("response.repeated")
            self.task = asyncio.create_task(self.output(self.turn, b"", True))
        elif e == "playback.started" and p.get("turn") == self.turn:
            await self.emit(e, State.ASSISTANT_SPEAKING)
        elif e == "playback.ack" and p.get("turn") == self.turn and self.playing:
            if p.get("index") == self.delivered:
                self.delivered += 1
                if self.delivered == self.sentences:
                    self.playing = False
                    if self.last[1]["citations"]:
                        self.context = self.last[1]["citations"][0]["id"]
                    await self.emit(
                        "playback.complete",
                        State.MUTED if self.muted else State.LISTENING,
                    )
        elif (
            e == "playback.stopped"
            and isinstance(p.get("ms"), (int, float))
            and 0 <= p["ms"] <= 60000
        ):
            latencies["interruption"].append(p["ms"])
        return True

    async def run(self):
        try:
            await self.emit("session.ready", State.LISTENING)
            while True:
                data = await asyncio.wait_for(self.ws.receive(), 120)
                if data["type"] == "websocket.disconnect":
                    break
                if data.get("bytes") is not None:
                    if len(data["bytes"]) != 640:
                        break
                    await self.frame(data["bytes"])
                else:
                    if len(data["text"]) > 2000:
                        break
                    command = json.loads(data["text"])
                    if not isinstance(command, dict) or not await self.control(command):
                        break
        except (WebSocketDisconnect, asyncio.TimeoutError, ValueError, RuntimeError):
            pass
        finally:
            self.turn += 1
            for job in (self.task, self.partial):
                if job:
                    job.cancel()
            self.state = State.ENDED
            self.vad.reset()
            self.last = None
            try:
                await self.ws.close()
            except RuntimeError:
                pass
