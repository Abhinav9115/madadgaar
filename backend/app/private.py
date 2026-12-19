"""Local private storage, separate from the read-only legal catalog."""

from contextlib import contextmanager
from pathlib import Path
from hashlib import sha256
import io
import json
import os
import re
import sqlite3
import time
import zipfile
import secrets
from .legal import words
from .local import STORE

MAX_UPLOAD = 6 * 1024 * 1024


class Vault:
    def __init__(self, root=STORE):
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path = root / "private.sqlite"
        with self.db() as db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS objects(kind TEXT, id TEXT, title TEXT, updated INTEGER, body TEXT, PRIMARY KEY(kind,id));
                PRAGMA user_version=1;
            """
            )
        if os.name != "nt":
            self.path.chmod(0o600)

    @contextmanager
    def db(self):
        con = sqlite3.connect(self.path)
        con.execute("pragma secure_delete=ON")
        try:
            with con:
                yield con
        finally:
            con.close()

    def list(self, kind):
        with self.db() as db:
            rows = db.execute(
                "select id,title,updated from objects where kind=? order by updated desc",
                (kind,),
            )
            return [dict(id=i, title=n, updated=t) for i, n, t in rows]

    def get(self, kind, key):
        with self.db() as db:
            row = db.execute(
                "select body from objects where kind=? and id=?", (kind, key)
            ).fetchone()
        return json.loads(row[0]) if row else None

    def save(self, kind, body, key=None):
        key = key or secrets.token_hex(12)
        body = {**body, "id": key}
        with self.db() as db:
            db.execute(
                "insert or replace into objects values(?,?,?,?,?)",
                (
                    kind,
                    key,
                    body.get("title", ""),
                    int(time.time() * 1000),
                    json.dumps(body, ensure_ascii=False),
                ),
            )
        return body

    def delete(self, kind=None, key=None):
        with self.db() as db:
            if kind:
                db.execute("delete from objects where kind=? and id=?", (kind, key))
            else:
                db.execute("delete from objects")

    def export(self):
        with self.db() as db:
            return [
                {"kind": k, "data": json.loads(body)}
                for k, body in db.execute("select kind,body from objects")
            ]


def extract(filename, data):
    suffix = Path(filename).suffix.lower()
    if suffix == ".txt" and b"\0" not in data:
        text = data.decode("utf-8-sig")
    elif suffix == ".pdf" and data.startswith(b"%PDF-"):
        from pypdf import PdfReader

        pdf = PdfReader(io.BytesIO(data), strict=True)
        if pdf.is_encrypted or len(pdf.pages) > 80:
            raise ValueError
        text = "\n".join((p.extract_text() or "") for p in pdf.pages)
    elif suffix == ".docx" and data.startswith(b"PK"):
        from defusedxml.ElementTree import fromstring

        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if (
                len(z.filelist) > 1500
                or sum(i.file_size for i in z.filelist) > 20_000_000
            ):
                raise ValueError
            root = fromstring(z.read("word/document.xml"))
            text = "\n".join(
                "".join(t.text or "" for t in p.iter() if t.tag.endswith("}t"))
                for p in root.iter()
                if p.tag.endswith("}p")
            )
    else:
        raise ValueError
    if not text.strip() or len(text) > 300000:
        raise ValueError
    return dict(
        title=filename.replace("\\", "/").split("/")[-1][:120],
        text=text,
        hash=sha256(data).hexdigest(),
    )


def analyse(doc, query):
    expressions = {
        "Dates and deadlines": r"\d{1,4}[-/.]\d{1,2}|within|days|months|deadline|notice period|दिन|महीने",
        "Obligations": r"\b(must|shall|required|agrees|undertakes|responsible)\b|होगा",
        "Money and terms": r"₹|rupees|inr|payment|penalty|deposit|termination|indemnity|liable|rent|ब्याज|किराया",
    }
    pieces = [
        p.strip()[:1300]
        for p in re.split(r"(?<=[.?!।])\s+|\n+", doc["text"])
        if p.strip()
    ]
    sections = {
        k: [p for p in pieces if re.search(pattern, p, re.I)][:8]
        for k, pattern in expressions.items()
    }
    if query:
        terms = set(words(query))
        hits = sorted([(len(set(words(p)) & terms), p) for p in pieces], reverse=True)
        sections = {"Matching excerpts": [p for score, p in hits if score][:8]}
    return dict(title=doc["title"], sections=sections, characters=len(doc["text"]))
