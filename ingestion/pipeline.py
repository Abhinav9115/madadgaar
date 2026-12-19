"""Offline public index builder. No network or private application imports."""

import argparse
from datetime import date
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
SEED = HERE / "starter.json"
DEFAULT = HERE.parent / "data/public.sqlite"


def digest(data):
    return sha256(data).hexdigest()


def checksum(row):
    return digest(
        json.dumps(
            {k: v for k, v in row.items() if k != "hash"},
            ensure_ascii=False,
            sort_keys=True,
        ).encode()
    )


def starter():
    data = SEED.read_bytes()
    if digest(data) != (HERE / "starter.sha256").read_text().strip():
        raise ValueError("Bundled record integrity check failed")
    return json.loads(data)


def valid_url(url):
    parsed = urlparse(url)
    return (
        parsed.scheme == "https"
        and not parsed.username
        and not parsed.password
        and (parsed.hostname or "").endswith((".nic.in", ".gov.in", ".sci.gov.in"))
    )


def validate(row):
    for k in [
        "id",
        "title",
        "ref",
        "quote",
        "url",
        "version",
        "jurisdiction",
        "retrieved",
        "kind",
    ]:
        if not isinstance(row.get(k), str) or not row[k].strip():
            raise ValueError(f"Missing {k}")
    if not re.fullmatch(r"[\w.-]{1,120}", row["id"]) or not valid_url(row["url"]):
        raise ValueError("Invalid id or public URL")
    for k in ("retrieved", "effective_from", "effective_until"):
        if row.get(k):
            date.fromisoformat(row[k])
    if (
        row.get("effective_from")
        and row.get("effective_until")
        and row["effective_from"] > row["effective_until"]
    ):
        raise ValueError("Invalid effective dates")
    if len(row["quote"]) > 12000:
        raise ValueError("Split long material into passages")


def build(index=DEFAULT, extras=()):
    index = Path(index)
    index.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=index.parent, suffix=".tmp")
    os.close(fd)
    db = sqlite3.connect(tmp)
    seen = set()
    try:
        db.executescript(
            """
        CREATE TABLE passages(id TEXT PRIMARY KEY, body TEXT NOT NULL);
        CREATE VIRTUAL TABLE search USING fts5(id UNINDEXED,title,ref,topic,tags,quote,tokenize='unicode61 remove_diacritics 0');
        CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
        """
        )
        for bundled, rows in [(True, starter()), (False, extras)]:
            for item in rows:
                validate(item)
                row = dict(item)
                if not bundled:
                    row = {
                        k: row.get(k)
                        for k in (
                            "id",
                            "title",
                            "ref",
                            "topic",
                            "tags",
                            "quote",
                            "kind",
                            "url",
                            "page",
                            "retrieved",
                            "jurisdiction",
                            "effective_from",
                            "effective_until",
                            "version",
                            "court",
                            "citation",
                            "decision_date",
                            "document_hash",
                        )
                    }
                    row["status"] = "unknown"
                row["reviewed"] = bundled
                row["hash"] = checksum(row)
                identity = (row["url"], row["version"], row["ref"], row["quote"])
                if identity in seen:
                    continue
                seen.add(identity)
                db.execute(
                    "INSERT INTO passages VALUES (?,?)",
                    (row["id"], json.dumps(row, ensure_ascii=False)),
                )
                db.execute(
                    "INSERT INTO search VALUES (?,?,?,?,?,?)",
                    tuple(
                        row.get(k) or ""
                        for k in ("id", "title", "ref", "topic", "tags", "quote")
                    ),
                )
        db.execute(
            "INSERT INTO metadata VALUES ('starter',?)", (digest(SEED.read_bytes()),)
        )
        db.commit()
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("Index failed verification")
        db.close()
        os.replace(tmp, index)
        return len(seen)
    finally:
        db.close()
        Path(tmp).unlink(missing_ok=True)


def pdf_rows(path, meta):
    """Use page boundaries and explicit headings. Do not infer commencement."""
    from pypdf import PdfReader

    if path.stat().st_size > 100 * 1024**2:
        raise ValueError("PDF exceeds 100 MiB")
    h = digest(path.read_bytes())
    pdf = PdfReader(path)
    for n, page in enumerate(pdf.pages, 1):
        text = (page.extract_text() or "").strip()
        if len(text) < 35:
            print(f"Page {n} needs OCR or review. Skipped.")
            continue
        sections = re.split(r"(?m)(?=^\s{0,4}\d{1,4}[A-Z]?\.\s+[A-Z])", text)
        for i, chunk in enumerate(sections):
            if not chunk.strip():
                continue
            heading = re.match(r"^\s*(\d{1,4}[A-Z]?)\.\s+[A-Z]", chunk)
            prefix = "Article" if meta["kind"] == "Constitution" else "Section"
            ref = (
                f"{prefix} {heading[1]}"
                if heading and meta["kind"] != "Judgment"
                else f"Page {n}"
            )
            yield {
                **meta,
                "id": f"{h[:18]}-{n}-{i}",
                "page": n,
                "document_hash": h,
                "quote": chunk.strip(),
                "ref": ref,
                "url": meta["url"].split("#")[0] + f"#page={n}",
            }


def main():
    cli = argparse.ArgumentParser(description="Build an atomic offline public snapshot")
    cli.add_argument("--index", type=Path, default=DEFAULT)
    cli.add_argument("--jsonl", type=Path, action="append", default=[])
    cli.add_argument(
        "--pdf", nargs=2, action="append", default=[], metavar=("PDF", "METADATA_JSON")
    )
    cli.add_argument("--export", type=Path)
    args = cli.parse_args()
    if args.export:
        with sqlite3.connect(
            args.index.resolve().as_uri() + "?mode=ro", uri=True
        ) as db, args.export.open("x", encoding="utf8") as out:
            for (body,) in db.execute("select body from passages"):
                if not json.loads(body)["reviewed"]:
                    print(body, file=out)
        return

    def extras():
        for path in args.jsonl:
            with path.open(encoding="utf8") as file:
                for line in file:
                    if line.strip():
                        yield json.loads(line)
        for doc, metadata in args.pdf:
            yield from pdf_rows(
                Path(doc), json.loads(Path(metadata).read_text(encoding="utf8"))
            )

    print(f"Indexed {build(args.index,extras())} distinct passages.")


if __name__ == "__main__":
    main()
