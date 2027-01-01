"""Download NOAA STAR vegetation health, weekly province averages over cropland, one file at a time."""

import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

URL = (
    "https://www.star.nesdis.noaa.gov/smcd/emb/vci/VH/get_TS_admin.php"
    "?country={country}&provinceID={province}&year1=1981&year2=2024&type=Mean"
)
OUT = Path("data/raw/green")
OPEN = "AGO BFA ETH KEN MDG MLI MOZ NGA SOM SSD TZA ZMB".split()
LOCKED = "BEN TCD GHA LSO MWI MRT NER SEN ZAF SDN TGO ZWE".split()


def get(country: str, province: int) -> str:
    wait = 4
    for _ in range(6):
        try:
            request = urllib.request.Request(
                URL.format(country=country, province=province), headers={"User-Agent": "research-script"}
            )
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read().decode("latin-1")  # the site's accented names are not UTF-8
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
            time.sleep(wait)
            wait *= 2
    raise SystemExit(f"could not download {country} {province}")


def province_name(text: str) -> str | None:
    found = re.search(r"Province=\s*\d+:\s*(.*?),\s*from", re.sub(r"<[^>]*>", "", text))
    return found.group(1).strip() if found else None


def main(countries: list[str]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for country in countries:
        names, empty = [], 0
        for province in range(1, 100):
            target = OUT / f"{country}_{province:02d}.csv"
            text = target.read_text(encoding="utf-8") if target.exists() else get(country, province)
            name = province_name(text)
            if not name or text.count("\n") < 500:
                empty += 1  # numbers can skip, so stop only after three empty ones in a row
                if empty == 3:
                    break
                continue
            empty = 0
            target.write_text(text, encoding="utf-8")
            names.append(f"{province}:{name}")
        print(country, len(names), "|".join(names), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] or OPEN + LOCKED)
