"""Build a clean source and compiled-web release using an allow-list."""

from pathlib import Path
import zipfile
from hashlib import sha256

root = Path(__file__).resolve().parents[1]
files = """README.md LICENSE AGENTS.md SECURITY.md CONTRIBUTING.md CHECKLIST.md CHANGELOG.md PRIVACY.md THIRD_PARTY.md Makefile .gitattributes .gitignore .dockerignore .env.example Dockerfile docker-compose.yml requirements.txt run.py Start-Madadgaar.cmd models/README.md frontend/package.json frontend/package-lock.json frontend/tsconfig.json frontend/index.html ingestion/starter.json ingestion/starter.sha256 configs/whisper.json evaluations/questions.json .github/workflows/ci.yml""".split()
for folder, glob in [
    ("backend", "*.py"),
    ("ingestion", "*.py"),
    ("tests", "*.py"),
    ("evaluations", "*.py"),
    ("docs", "*.md"),
    ("scripts", "*.py"),
    ("scripts", "*.ps1"),
    ("scripts", "*.sh"),
    ("frontend/src", "*"),
    ("frontend/dist", "*"),
    ("frontend/public", "*"),
    ("frontend/tests", "*"),
]:
    files.extend(
        p.relative_to(root).as_posix()
        for p in (root / folder).rglob(glob)
        if p.is_file()
    )
out = root / "Madadgaar-0.1.0.zip"
with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for name in sorted(set(files)):
        p = root / name
        assert (
            p.resolve().is_relative_to(root)
            and p.stat().st_size < 2_000_000
            and not p.is_symlink()
        )
        assert p.suffix.lower() not in {
            ".db",
            ".sqlite",
            ".wav",
            ".gguf",
            ".bin",
            ".onnx",
            ".pyc",
            ".env",
        }
        assert not any(
            x in p.parts
            for x in ("storage", "data", "node_modules", ".local", "__pycache__")
        )
        contents = p.read_bytes()
        if name.endswith(".cmd"):
            contents = contents.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        z.writestr("Madadgaar/" + name, contents)
with zipfile.ZipFile(out) as z:
    assert z.testzip() is None
    print(
        len(z.namelist()),
        "files",
        out.stat().st_size,
        "bytes",
        sha256(out.read_bytes()).hexdigest(),
    )
    assert "Madadgaar/frontend/dist/index.html" in z.namelist()
    assert not any(b"\\Users\\Abhinav" in z.read(n) for n in z.namelist())
