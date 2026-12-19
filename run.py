"""Local single-user launcher. Does not install, download, or enable public access."""

import os
import threading
import time
import webbrowser
from pathlib import Path
import uvicorn


def server_for():
    config = uvicorn.Config(
        "backend.app.main:app",
        host="127.0.0.1",
        port=8765,
        access_log=False,
        log_level="warning",
        proxy_headers=False,
        ws_max_size=4096,
        ws_max_queue=16,
        ws_per_message_deflate=False,
    )
    return uvicorn.Server(config)


def main():
    os.umask(0o077)
    root = Path(__file__).resolve().parent
    if not (root / "frontend/dist/index.html").is_file():
        raise SystemExit("Build the web interface first. See README.md.")
    url = "http://127.0.0.1:8765"
    server = server_for()

    def ready():
        for _ in range(240):
            if server.started:
                print(f"Madadgaar is ready at {url}  |  Ctrl+C to stop", flush=True)
                if os.getenv("MADAD_OPEN") == "1":
                    webbrowser.open(url)
                return
            time.sleep(0.1)

    threading.Thread(target=ready, daemon=True).start()
    server.run()


if __name__ == "__main__":
    main()
