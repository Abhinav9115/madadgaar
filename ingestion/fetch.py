"""Explicit online command. Run in an isolated container with ONLY the public volume."""

import argparse
import json
import time
import urllib.robotparser
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit
import httpx
from ingestion.pipeline import starter, digest

AGENT = "MadadgaarPublicImport/0.1"


def fetch(folder):
    folder.mkdir(parents=True, exist_ok=True)
    policy = {}
    failures = []
    seen = set()
    with httpx.Client(
        timeout=25,
        trust_env=False,
        follow_redirects=False,
        headers={"User-Agent": AGENT},
    ) as client:
        for row in starter():
            url = row["url"].split("#")[0]
            if url in seen:
                continue
            seen.add(url)
            key = digest(url.encode())[:18]
            receipt = folder / (key + ".json")
            path = folder / (key + ".pdf")
            if (
                path.exists()
                and receipt.exists()
                and json.loads(receipt.read_text())["document_hash"]
                == digest(path.read_bytes())
            ):
                print(key, "cached")
                continue
            host = urlsplit(url).netloc
            try:
                if host not in policy:
                    robots = client.get("https://" + host + "/robots.txt")
                    robots.raise_for_status()
                    rp = urllib.robotparser.RobotFileParser()
                    rp.parse(robots.text.splitlines())
                    policy[host] = rp
                rp = policy[host]
                if not rp.can_fetch(AGENT, url):
                    raise ValueError("Manual access required")
                for attempt in range(3):
                    time.sleep(
                        max(
                            3,
                            rp.crawl_delay(AGENT) or rp.crawl_delay("*") or 0,
                            2**attempt,
                        )
                    )
                    try:
                        with client.stream("GET", url) as r:
                            if r.status_code in (502, 503, 504):
                                continue
                            r.raise_for_status()
                            data = bytearray()
                            for block in r.iter_bytes(65536):
                                data.extend(block)
                                if len(data) > 100 * 1024**2:
                                    raise ValueError
                            if not data.startswith(b"%PDF-"):
                                raise ValueError
                        path.write_bytes(data)
                        receipt.write_text(
                            json.dumps(
                                dict(
                                    url=url,
                                    title=row["title"],
                                    kind=row["kind"],
                                    jurisdiction="India",
                                    document_hash=digest(data),
                                    version=digest(data)[:16],
                                    retrieved=date.today().isoformat(),
                                )
                            )
                        )
                        print(key, "downloaded")
                        break
                    except httpx.TransportError:
                        continue
                else:
                    raise TimeoutError
            except Exception as e:
                failures.append(dict(url=url, reason=type(e).__name__))
    (folder / "failed.json").write_text(json.dumps(failures, indent=2))
    print(
        len(failures), "unavailable. Review terms and use manual imports if permitted."
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--allow-public-download", action="store_true", required=True)
    fetch(Path("data/raw"))
