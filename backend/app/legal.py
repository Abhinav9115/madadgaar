"""Retrieval, support gating and multilingual rendering."""

from collections import Counter
import json
import math
import re
import sqlite3
import unicodedata as ud
from contextlib import closing
from functools import lru_cache
from ingestion.pipeline import checksum, starter
from .local import INDEX

REF = re.compile(
    r"(?<!\w)(article|art|अनुच्छेद|section|sec|धारा|dhaara|dhara|§)\.?\s*(\d+[a-z]?((?:\(\w+\))*))",
    re.I,
)
ACTS = {
    "bns": "bharatiya nyaya",
    "bnss": "bharatiya nagarik",
    "rti": "right to information",
    "ipc": "indian penal",
    "crpc": "code of criminal procedure",
    "bsa": "bharatiya sakshya",
    "dpdp": "digital personal data",
    "constitution": "constitution",
    "contract": "contract",
    "consumer": "consumer",
    "it act": "information technology",
    "संविधान": "constitution",
    "आरटीआई": "right to information",
}
FOLLOW = re.compile(
    r"\b(it|this|that|more|simpler|again|repeat|example|hindi|english|hinglish|isko|iska|samjhao|detail|explain|why)\b|समझा|बताइए|इसका|हिंदी",
    re.I,
)
UNSUPPORTED = re.compile(
    r"\b(guarantee|verdict|win my|sentence length|punishment|penalty|deadline|appeal|bail|latest|repealed|amendment|overruled|supreme court|high court|historical|as of|how many days|tax|ipc|crpc|dpdp|bsa)\b|सजा|सज़ा|जमानत|ज़मानत|समय सीमा",
    re.I,
)
UNKNOWN = {
    "en": "I couldn’t verify that from the local sources. Which Act and section, or constitutional article, should I check?",
    "hi": "मुझे स्थानीय स्रोतों में इसकी पुष्टि नहीं मिली। आप किस कानून की धारा या संविधान के किस अनुच्छेद के बारे में पूछ रहे हैं?",
    "mix": "Local sources se ye verify nahi hua. Aap kis Act ke section ya Constitution ke article ke baare mein pooch rahe hain?",
}
LIMIT = {
    "en": "This is legal information from a limited extract. Current applicability and later changes have not been checked. For a specific case, consult an advocate.",
    "hi": "यह जानकारी एक छोटे अंश पर आधारित है। मौजूदा स्थिति और बदलावों की जाँच बाकी है। अपने मामले के लिए वकील की सलाह लें।",
    "mix": "Yeh limited extract par based hai. Current applicability aur changes verify nahi hue hain. Apne case ke liye advocate se baat karein.",
}
STOP = set(
    "and the for my his her they me do i a an what when how is do can to have need give does please on this about of in by article section explain tell law indian India rights right who are under mujhe ko hai kya hain ki ka ke mein aur se par ko mein क्या में के है का की हैं और".lower().split()
)


def norm(q):
    return "".join(
        str(ud.digit(c)) if c.isdecimal() else c
        for c in ud.normalize("NFKC", q).casefold()
    ).replace("21क", "21a")


def words(q):
    return [
        t
        for t in re.findall(r"[\w\u0900-\u097f]+", norm(q))
        if len(t) > 1 and t not in STOP
    ][:70]


def language(q, choice):
    if choice != "auto":
        return choice
    if re.search("[ऀ-ॿ]", q):
        return "hi"
    if re.search(
        r"\b(kya|hai|kaise|kanoon|adhikar|mujhe|kaun|batao|mera|chahiye|hota|samjhao|wajah|kare|karo|ki|ke|mein)\b",
        q,
        re.I,
    ):
        return "mix"
    return "en"


def ref_filter(q):
    matches = list(REF.finditer(norm(q)))
    return [
        ("article" if m[1] in {"article", "art", "अनुच्छेद"} else "section", m[2])
        for m in matches
    ]


def matches(row, refs):
    full = row["ref"].casefold()
    return any(
        full == k + " " + n or full.startswith(k + " " + n + "(") for k, n in refs
    )


def applicable(row, when, state):
    if state and row["jurisdiction"].casefold() not in {"india", state.casefold()}:
        return False
    if when:
        return bool(
            row.get("effective_from")
            and row["effective_from"] <= when
            and (not row.get("effective_until") or row["effective_until"] >= when)
        )
    return True


@lru_cache(maxsize=1)
def approved():
    return {r["id"]: {**r, "reviewed": True} for r in starter()}


def verified(r):
    return (
        r.get("reviewed")
        and checksum(r) == r.get("hash")
        and r["id"] in approved()
        and checksum(approved()[r["id"]]) == r["hash"]
    )


class ConceptVectors:
    """Sparse bilingual concept vectors. Vocabulary comes from the curated tags."""

    def __init__(self):
        self.vocab = {k: set(words(r["tags"])) for k, r in approved().items()}

    def embed(self, tokens):
        bag = set(tokens)
        return {
            k: len(bag & v) / math.sqrt(len(v))
            for k, v in self.vocab.items()
            if bag & v
        }

    def rank(self, query, rows):
        v = self.embed(words(query))
        if not v:
            return []

        def score(row):
            doc = self.embed(words(row.get("tags") or row.get("topic") or ""))
            return sum(v.get(k, 0) * f for k, f in doc.items()) / (
                math.sqrt(sum(f * f for f in doc.values())) or 1
            )

        return [
            r["id"]
            for s, r in sorted([(score(r), r) for r in rows], key=lambda pair: -pair[0])
            if s > 0
        ]


class Library:
    def __init__(self, path=INDEX):
        self.path = path
        self.semantic = ConceptVectors()

    def db(self):
        return closing(
            sqlite3.connect(self.path.resolve().as_uri() + "?mode=ro", uri=True)
        )

    def get(self, key):
        with self.db() as db:
            x = db.execute("SELECT body FROM passages WHERE id=?", (key,)).fetchone()
        if x and checksum(r := json.loads(x[0])) == r["hash"]:
            return r

    def status(self):
        with self.db() as db:
            rows = db.execute(
                "SELECT json_extract(body,'$.title'),json_extract(body,'$.kind'),count(*) FROM passages GROUP BY 1,2"
            ).fetchall()
        return dict(total=sum(r[2] for r in rows), titles=rows, starter=len(approved()))

    def search(self, q="", when="", state="", kind="", limit=40, answer=False):
        q = norm(q)
        refs = ref_filter(q)
        terms = words(q)
        acts = [
            v
            for k, v in ACTS.items()
            if re.search(r"(?<!\w)" + re.escape(k) + r"(?!\w)", q)
        ]
        with self.db() as db:
            fts = []
            if terms:
                expr = " OR ".join('"' + w + '"' for w in dict.fromkeys(terms))
                fts = [
                    r[0]
                    for r in db.execute(
                        "SELECT id FROM search WHERE search MATCH ? ORDER BY bm25(search,0,2,4,4,5,1) LIMIT 150",
                        (expr,),
                    )
                ]
            ids = list(dict.fromkeys([*approved(), *fts]))
            if refs:
                for k, n in refs:
                    ids.extend(
                        r[0]
                        for r in db.execute(
                            "SELECT id FROM passages WHERE lower(json_extract(body,'$.ref')) LIKE ? LIMIT 200",
                            (k + " " + n + "%",),
                        )
                    )
            if not q.strip():
                records = db.execute(
                    "SELECT body FROM passages WHERE (?='' OR json_extract(body,'$.kind')=?) LIMIT 1000",
                    (kind, kind),
                )
            else:
                records = db.execute(
                    "SELECT body FROM passages WHERE id IN (SELECT value FROM json_each(?))",
                    (json.dumps(ids),),
                )
            rows = [json.loads(x[0]) for x in records]
        rows = [
            r
            for r in rows
            if (not kind or r["kind"] == kind)
            and applicable(r, when, state)
            and (not refs or matches(r, refs))
            and checksum(r) == r["hash"]
            and (not answer or verified(r))
        ]
        if acts and (refs or answer):
            rows = [r for r in rows if any(a in r["title"].casefold() for a in acts)]
        if not q.strip() or refs:
            return rows[:limit]
        concept = self.semantic.rank(q, rows)
        rrf = Counter()
        for ranking in (fts, concept):
            for rank, key in enumerate(ranking):
                rrf[key] += 1 / (60 + rank)
        if answer:
            rows = [r for r in rows if r["id"] in concept or (acts and r["id"] in fts)]
        return sorted((r for r in rows if rrf[r["id"]]), key=lambda r: -rrf[r["id"]])[
            :limit
        ]


def fallback(lang, why="No matching verified passage"):
    return dict(
        text=UNKNOWN[lang],
        spoken=UNKNOWN[lang],
        citations=[],
        engine=why,
        language=lang,
        notice=LIMIT[lang],
    )


async def answer(req, model, library, selected):
    q = req.question.strip()
    lang = language(q, req.language)
    if req.language == "auto" and re.search(r"\bin hindi\b", q, re.I):
        lang = "hi"
    if (
        not q
        or UNSUPPORTED.search(q)
        or re.search(r"\b(?:18|19|20)\d{2}\b", q)
        and not ref_filter(q)
    ):
        return fallback(lang)
    if req.when or req.state:
        return fallback(lang, "Date or jurisdiction not verified")
    refs = ref_filter(q)
    if len(refs) > 1:
        return fallback(lang, "Ask about one reference at a time")
    if re.search(
        r"(?i)\b(?:income tax|motor vehicles|divorce|tenancy|employment|right to privacy|loan|murder|fraudulent investment|copyright|cyberbullying|data protection|labour|property dispute)\b",
        q,
    ):
        return fallback(lang)
    rows = library.search(q, limit=4, answer=True)
    if (
        not refs
        and not re.search(
            r"\b(?:rti|information|request|application|suchna|jankari|jaankari)\b|आरटीआई|सूचना|जानकारी",
            q,
            re.I,
        )
        and req.context not in ("rti3", "rti6")
    ):
        rows = [r for r in rows if r["id"] != "rti6"]
    follow = False
    if not rows and not refs and req.context and FOLLOW.search(q) and len(q) < 100:
        prev = library.get(req.context)
        tokens = re.findall(r"[\w\u0900-\u097f]+", norm(q))
        clarify = set(
            "can you please explain repeat tell me say simplify what does it this that mean in hindi english hinglish simpler words detail more again isko iska aur samjhao matlab kya hai बताइए में हिंदी समझाओ और".split()
        )
        if prev and verified(prev) and tokens and all(t in clarify for t in tokens):
            rows = [prev]
            follow = True
    if not rows:
        return fallback(lang)
    if not refs and not follow and not set(words(q)) & set(words(rows[0]["tags"])):
        return fallback(lang)
    prompt = (("Previous reference: " + rows[0]["ref"] + ". ") if follow else "") + q
    cards = [r["title"] + " " + r["ref"] + " " + r["en"] for r in rows]
    choice = await model.select(selected, prompt, cards)
    if choice == 0 and not follow and (not refs or len(words(q)) > 7):
        return fallback(lang, "Local model abstained")
    if choice and not 1 <= choice <= len(rows):
        return fallback(lang)
    r = rows[(choice or 1) - 1]
    # Re-read before output. Free-form model output never becomes a claim.
    if not verified(r) or r != library.get(r["id"]):
        return fallback(lang, "Source verification failed")
    text = r[lang]
    if req.mode != "citizen" or follow:
        text += (
            "\n\n"
            + r["title"]
            + " · "
            + r["ref"]
            + " (p. "
            + str(r["page"])
            + ")\n“"
            + r["quote"]
            + "”"
        )
    if req.mode == "professional":
        text += "\n\n" + r["version"] + " · " + r["jurisdiction"] + " · " + r["status"]
    return dict(
        text=text,
        spoken=r[lang],
        citations=[r],
        engine=selected.split("/")[-1] if choice else "Source lookup",
        language=lang,
        notice=LIMIT[lang],
    )
