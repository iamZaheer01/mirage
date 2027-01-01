"""Download the CHIRPS v3.0 monthly rainfall maps for Africa (public domain), one file at a time.

The server answers "429 Too Many Requests" when asked for several files at once, so this is
deliberately sequential and waits longer after every refusal. Safe to stop and run again.

    python -m mirage.fetch_rain 1981 2024
"""

import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/monthly/africa/tifs"
OUT = Path("data/raw/rain")
TIFF_MAGIC = (b"II*\x00", b"MM\x00*")


def fetch(year: int, month: int) -> str:
    name = f"chirps-v3.0.{year}.{month:02d}.tif"
    target = OUT / name
    if target.exists():
        return "kept"
    wait = 5
    for _ in range(8):
        try:
            request = urllib.request.Request(f"{BASE}/{name}", headers={"User-Agent": "research-script"})
            with urllib.request.urlopen(request, timeout=60) as response:
                expected = response.headers.get("Content-Length")
                body = response.read()
            if body[:4] in TIFF_MAGIC and (expected is None or len(body) == int(expected)):
                part = target.with_suffix(".part")
                part.write_bytes(body)
                part.replace(target)
                return "downloaded"
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return "missing on server"
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
            pass
        time.sleep(wait)
        wait = min(wait * 2, 120)
    return "FAILED"


def main(first: int, last: int) -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    failed = 0
    for year in range(last, first - 1, -1):
        results = [fetch(year, month) for month in range(1, 13)]
        failed += sum(r not in ("kept", "downloaded") for r in results)
        print(year, {r: results.count(r) for r in sorted(set(results))}, flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]), int(sys.argv[2])))
