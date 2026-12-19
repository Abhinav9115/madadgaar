"""Optional installation command. Never invoked by the application."""

from argparse import ArgumentParser
import json
import hashlib
from pathlib import Path
import os
import shutil
import httpx

ROOT = Path(__file__).resolve().parents[1]


def install(name, allow):
    spec = json.loads((ROOT / "configs/whisper.json").read_text())[name]
    size = sum(m["bytes"] for m in spec["files"].values())
    print(name, "checkpoint:", round(size / 1e6, 2), "MB", spec["revision"])
    if not allow:
        print(
            "Dry run. Supply --approve-download to install from the pinned Systran repository."
        )
        return
    if shutil.disk_usage(ROOT).free < size + 50_000_000:
        raise SystemExit("Insufficient disk space")
    folder = ROOT / "models/asr" / name
    folder.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=60, trust_env=False) as c:
        for file, info in spec["files"].items():
            dest = folder / file
            if dest.exists():
                if hashlib.sha256(dest.read_bytes()).hexdigest() == info["sha256"]:
                    continue
                raise SystemExit(
                    f"Existing {file} differs. Move it before installation."
                )
            url = f"https://huggingface.co/Systran/faster-whisper-{name}/resolve/{spec['revision']}/{file}"
            partial = dest.with_suffix(".part")
            h = hashlib.sha256()
            n = 0
            try:
                for _ in range(6):
                    u = httpx.URL(url)
                    if u.scheme != "https" or not (
                        u.host == "huggingface.co"
                        or u.host.endswith((".huggingface.co", ".hf.co"))
                    ):
                        raise ValueError("Unexpected download host")
                    with c.stream("GET", url) as r:
                        if r.is_redirect:
                            url = str(u.join(r.headers["location"]))
                            continue
                        r.raise_for_status()
                        with partial.open("wb") as out:
                            for chunk in r.iter_bytes(65536):
                                n += len(chunk)
                                if n > info["bytes"]:
                                    raise ValueError("Unexpected file size")
                                h.update(chunk)
                                out.write(chunk)
                        break
                if n != info["bytes"] or h.hexdigest() != info["sha256"]:
                    raise ValueError("Checkpoint verification failed")
                os.replace(partial, dest)
                print(file, "verified")
            finally:
                partial.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("name", choices=["tiny", "base"])
    parser.add_argument("--approve-download", action="store_true")
    args = parser.parse_args()
    install(args.name, args.approve_download)
