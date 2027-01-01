"""Does the answer depend on the exact season months? Added after the final test, as a check only.

HarvestStat's planting and harvest months tell seasons apart; its authors say they are not the real
growing dates. So the rain season is moved by a month and the main contract is counted again.

python -m mirage.check_seasons
"""

import json

import numpy as np
import polars as pl

from mirage import harvests, rain
from mirage.study import RESULTS, add_payouts, luck, miss_rate

SHIFTS = {
    "as_published": (0, 0),
    "starts_a_month_later": (1, 0),
    "ends_a_month_earlier": (0, -1),
    "both": (1, -1),
}


def months_long(rows: pl.DataFrame) -> pl.Series:
    """Months of rain counted, from planting to the month before the harvest ends."""
    return rows.select((pl.col("harvest_month") - pl.col("planting_month") - 1) % 12 + 1).to_series()


def shift(rows: pl.DataFrame, start: int, end: int) -> pl.DataFrame:
    def moved(name: str, by: int) -> pl.Expr:
        return ((pl.col(name) - 1 + by) % 12 + 1).alias(name)

    return rows.with_columns(moved("planting_month", start), moved("harvest_month", end))


def main() -> None:
    with np.load(rain.OUT) as saved:
        fnid, years, table = saved["fnid"], saved["years"], saved["rain"]
    rows = pl.concat([harvests.load(locked=False), harvests.load(locked=True)])
    if months_long(rows).min() <= 2:
        raise ValueError("some seasons are too short to lose a month at both ends")
    out = {}
    for name, (start, end) in SHIFTS.items():
        paid = add_payouts(shift(rows, start, end), fnid, years, table)
        paid = paid.with_columns(record=pl.struct(harvests.RECORD).rank("dense"))
        out[name] = {"failures": int(paid["failed"].sum()), "missed": miss_rate(paid), "luck": luck(paid)}
        print(name, out[name])
    (RESULTS / "seasons.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
