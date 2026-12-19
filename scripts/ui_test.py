"""Compile each top-level React view against a real status response and check capture resampling."""

import os
import subprocess
from pathlib import Path
import tempfile


def main():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(
            MADAD_STORAGE=tmp, MADAD_INDEX=str(Path(tmp) / "public.sqlite")
        )
        from fastapi.testclient import TestClient
        from backend.app.main import app, API

        with TestClient(app, base_url="http://127.0.0.1:8765") as c:
            data = c.get(API + "/system/status").content
        ui = Path("frontend")
        subprocess.run(["node", "tests/worklet.mjs"], cwd=ui, check=True)
        script = "require('esbuild').buildSync({entryPoints:['tests/smoke.tsx'],bundle:true,loader:{'.css':'empty'},platform:'node',outfile:'node_modules/.test.cjs',jsx:'automatic'})"
        subprocess.run(["node", "-e", script], cwd=ui, check=True)
        subprocess.run(
            ["node", "node_modules/.test.cjs"], cwd=ui, input=data, check=True
        )


if __name__ == "__main__":
    main()
