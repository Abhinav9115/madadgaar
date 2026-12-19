"""Exercise real speech models and a real model-selected response on synthetic input."""

import json
import os
import socket
import tempfile
import time
from pathlib import Path


def main():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(MADAD_STORAGE=tmp, MADAD_INDEX=str(Path(tmp) / "test.sqlite"))
        from backend.app.main import app, API
        from backend.app.speech import synthesize
        from fastapi.testclient import TestClient

        prior = socket.socket.connect
        attempts = []

        def local(s, addr):
            if isinstance(addr, tuple) and addr[0] not in ("127.0.0.1", "::1"):
                attempts.append(addr[0])
                raise RuntimeError("Unexpected outbound connection")
            return prior(s, addr)

        socket.socket.connect = local
        try:
            with TestClient(
                app, base_url="http://127.0.0.1:8765", headers={"X-Madadgaar": "1"}
            ) as c:
                info = c.get(API + "/system/status").json()
                print("Detected:", info["hardware"], info["voice"], flush=True)
                if not info["voice"]["asr"] or not info["voice"]["voices"]:
                    raise SystemExit("Missing offline speech engines")
                if not info["models"]["options"]:
                    raise SystemExit("Missing local LLM")
                for question, want in [
                    ("What does Article 14 protect?", "art14"),
                    ("अनुच्छेद 21 समझाओ", "art21"),
                    ("RTI ke liye reason batana zaroori hai?", "rti6"),
                    (
                        "Which provision protects consumer access to product prices?",
                        "consumer2",
                    ),
                ]:
                    start = time.monotonic()
                    result = c.post(API + "/chat", json={"question": question}).json()
                    print(
                        want,
                        result["engine"],
                        result["language"],
                        [s["id"] for s in result["citations"]],
                        round(time.monotonic() - start, 3),
                        flush=True,
                    )
                    assert result["citations"] and result["citations"][0]["id"] == want
                    assert result["engine"] != "Source lookup"
                voice = next(
                    v["id"] for v in info["voice"]["voices"] if v["lang"] == "en"
                )
                rate, audio = synthesize(
                    "Explain Article fourteen of the Constitution.", voice, 1
                )
                if rate != 16000:
                    import numpy as np

                    x = np.frombuffer(audio, "<i2")
                    audio = (
                        np.interp(
                            np.arange(0, len(x) - 1, rate / 16000), np.arange(len(x)), x
                        )
                        .astype("<i2")
                        .tobytes()
                    )
                sess = c.post(
                    API + "/voice/sessions",
                    json={
                        "voice": voice,
                        "language": "auto",
                        "asr": info["voice"]["asr"][0],
                    },
                ).json()
                with c.websocket_connect(
                    "ws://127.0.0.1:8765" + API + "/voice/ws/" + sess["id"],
                    headers={
                        "host": "127.0.0.1:8765",
                        "origin": "http://127.0.0.1:8765",
                    },
                ) as ws:
                    assert ws.receive_json()["event"] == "session.ready"
                    for turn in (1, 2):
                        pcm = audio + b"\0" * 32000
                        for off in range(0, len(pcm) - 639, 640):
                            ws.send_bytes(pcm[off : off + 640])
                            time.sleep(0.02)
                        events = []
                        count = 0
                        while True:
                            packet = ws.receive_json()
                            event = packet["event"]
                            if event != "response.audio.chunk":
                                print(turn, event, packet.get("text", ""), flush=True)
                                events.append(event)
                            if event == "transcript.final":
                                assert (
                                    "14" in packet["text"]
                                    or "fourteen" in packet["text"].lower()
                                )
                            if event == "response.text.delta":
                                assert packet["answer"]["citations"][0]["id"] == "art14"
                            if event == "response.audio.chunk":
                                count += len(ws.receive_bytes())
                                if packet["end"] and turn == 2:
                                    ws.send_json(
                                        {
                                            "event": "playback.ack",
                                            "turn": packet["turn"],
                                            "index": packet["index"],
                                        }
                                    )
                            assert event != "error", packet
                            if event == "response.completed":
                                break
                        assert count > 10000 and "transcript.final" in events
                        if turn == 2:
                            assert "interruption.detected" in events
                            assert ws.receive_json()["event"] == "playback.complete"
                        print("Synthesized bytes", count, flush=True)
                    ws.send_json({"event": "session.end"})
                print(c.get(API + "/privacy/status").json())
                assert not attempts and not c.get(API + "/conversations").json()
                assert not list(Path(tmp).rglob("*.wav"))
        finally:
            socket.socket.connect = prior
        print(
            "Passed. Synthetic audio and Python socket guard only. No physical microphone or speaker test."
        )


if __name__ == "__main__":
    main()
