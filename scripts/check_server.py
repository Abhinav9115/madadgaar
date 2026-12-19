"""Real loopback HTTP + WebSocket smoke test using temporary private and public stores."""

import os
from pathlib import Path
import tempfile
import threading
import time
from run import server_for
import json
import re
import httpx
from websockets.sync.client import connect


def main():
    address = "http://127.0.0.1:8765"
    import socket

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 8765))
    with tempfile.TemporaryDirectory() as root:
        os.environ.update(
            {
                "MADAD_OPEN": "0",
                "MADAD_STORAGE": root,
                "MADAD_INDEX": str(Path(root) / "index.sqlite"),
            }
        )
        srv = server_for()
        runner = threading.Thread(target=srv.run, daemon=True)
        runner.start()
        for _ in range(150):
            if srv.started:
                break
            time.sleep(0.1)
        try:
            with httpx.Client(
                base_url=address,
                trust_env=False,
                timeout=10,
                headers={"origin": address, "x-madadgaar": "1"},
            ) as c:
                for _ in range(30):
                    if not runner.is_alive():
                        raise RuntimeError("Local server startup failed")
                    try:
                        if c.get("/api/v1/health").status_code == 200:
                            break
                    except httpx.ConnectError:
                        time.sleep(0.25)
                html = c.get("/")
                assert html.status_code == 200
                assets = re.findall(r'(?:src|href)="(/[^"]+)"', html.text)
                assert len(assets) >= 3 and all(
                    c.get(url).status_code == 200 for url in assets
                )
                assert c.get("/pcm.js").status_code == 200
                assert (
                    c.patch("/api/v1/settings", json={"model": "lookup"}).status_code
                    == 200
                )
                r = c.post("/api/v1/chat/stream", json={"question": "Article 14"})
                assert (
                    json.loads(r.text.splitlines()[-1])["result"]["citations"][0]["id"]
                    == "art14"
                )
                print(
                    "Loaded web app and static assets. HTTP streaming passed.",
                    flush=True,
                )
                caps = c.get("/api/v1/voice/capabilities").json()
                if not caps["voices"] or not caps["asr"]:
                    print("Voice handshake skipped. Install both providers.")
                    return
                ticket = c.post(
                    "/api/v1/voice/sessions", json={"asr": caps["asr"][0]}
                ).json()
                with connect(
                    "ws://127.0.0.1:8765/api/v1/voice/ws/" + ticket["id"],
                    origin=address,
                    proxy=None,
                ) as ws:
                    assert json.loads(ws.recv(8))["event"] == "session.ready"
                    for event in ("session.mute", "session.pause", "session.resume"):
                        ws.send(json.dumps({"event": event, "muted": True}))
                        assert json.loads(ws.recv(8))["event"] == event
                    ws.send(json.dumps({"event": "session.end"}))
                print(
                    "Local WebSocket handshake, mute, pause, resume and close passed.",
                    flush=True,
                )
        finally:
            srv.should_exit = True
            runner.join(10)


if __name__ == "__main__":
    main()
