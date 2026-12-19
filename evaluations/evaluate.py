import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from ingestion.pipeline import build
from backend.app.legal import Library, verified


def main():
    questions = json.loads(
        Path(__file__).with_name("questions.json").read_text(encoding="utf8")
    )
    ranks = []
    times = []
    with TemporaryDirectory() as folder:
        path = Path(folder) / "benchmark.sqlite"
        build(path)
        lib = Library(path)
        for q, expected in questions:
            t = perf_counter()
            rows = lib.search(q, answer=True, limit=3)
            times.append(1000 * (perf_counter() - t))
            assert all(verified(r) for r in rows)
            keys = [r["id"] for r in rows]
            ranks.append(keys.index(expected) + 1 if expected in keys else 0)
            if not ranks[-1]:
                print("Missing", expected)
    n = len(ranks)
    print(
        json.dumps(
            dict(
                n=n,
                recall_at_1=ranks.count(1) / n,
                recall_at_3=sum(bool(r) for r in ranks) / n,
                mrr_at_3=sum(1 / r for r in ranks if r) / n,
                p50_ms=sorted(times)[int(0.5 * n)],
                p95_ms=sorted(times)[int(0.95 * n)],
            )
        )
    )


if __name__ == "__main__":
    main()
