"""The final test, written down in docs/PLAN.md before any locked result was seen.

python -m mirage.final            rehearsal on the open countries
python -m mirage.final --locked   the real one, which refuses to run twice
"""

import argparse
import json
from pathlib import Path

import numpy as np
import polars as pl

from mirage import green, harvests, rain, study
from mirage.design import gain_range
from mirage.design_green import GreenLab, season_numbers, with_plants
from mirage.insure import payout

RESULT = Path("docs/results/locked.json")
PLANT_START, PLANT_FULL = 0.17, 0.0425
MORE_OFTEN = 0.02


class Group:
    """Just the harvests of one kind of failure, in the shape `gain_range` expects."""

    def __init__(self, lab: GreenLab, chosen: np.ndarray):
        self.country, self.year, self.failed = lab.country, lab.year, chosen


def plants_against_rain(rows: pl.DataFrame, fnid, years, table, provinces) -> dict:
    """Question 2: country-wide failures, plant health against rain on the same harvests."""
    seasons = season_numbers(rows, provinces)
    kept = with_plants(study.mark_widespread(rows), seasons)
    lab = GreenLab(kept, fnid, years, table, seasons)
    wet = lab.paid(lab.index["total"])
    table_of_payouts = np.array([payout(v, PLANT_START, PLANT_FULL) for v in lab.index["health_late"]])
    plants = table_of_payouts[lab.row_key, lab.row_year]
    wide = kept["failed_wide"].to_numpy()
    out = {
        "harvests": kept.height,
        "all_failures": int(lab.failed.sum()),
        "country_wide_failures": int(wide.sum()),
    }
    out["rain_pays"], out["plants_pay"] = float((wet > 0).mean()), float((plants > 0).mean())
    out["all_missed_rain"] = float((wet[lab.failed] == 0).mean())
    out["all_missed_plants"] = float((plants[lab.failed] == 0).mean())
    if wide.any():
        out["wide_missed_rain"] = float((wet[wide] == 0).mean())
        out["wide_missed_plants"] = float((plants[wide] == 0).mean())
        out["wide_gain_range95"] = gain_range(Group(lab, wide), wet, plants)
        events = kept.filter(pl.col("failed_wide")).select("country", "harvest_year")
        events = events.with_columns(rain=pl.Series(wet[wide] == 0), plants=pl.Series(plants[wide] == 0))
        out["events"] = (
            events.group_by("country", "harvest_year")
            .agg(failures=pl.len(), missed_rain=pl.col("rain").sum(), missed_plants=pl.col("plants").sum())
            .sort("country", "harvest_year")
            .to_dicts()
        )
        fair = out["plants_pay"] - out["rain_pays"] <= MORE_OFTEN
        better = out["wide_missed_plants"] < out["wide_missed_rain"] and out["wide_gain_range95"][0] > 0
        out["success"] = bool(fair and better)
    return out


def run(locked: bool) -> dict:
    with np.load(rain.OUT) as saved:
        fnid, years, table = saved["fnid"], saved["years"], saved["rain"]
    rows = harvests.load(locked=locked)
    provinces = green.load(sorted(set(rows["country"])))
    paid = study.add_payouts(rows, fnid, years, table)
    first = study.summary(paid)
    first["harvests_without_rain"] = rows.height - paid.height
    first["check_wrong_year"] = study.wrong_year(rows, fnid, years, table)
    return {"question_1": first, "question_2": plants_against_rain(rows, fnid, years, table, provinces)}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--locked", action="store_true")
    locked = parser.parse_args().locked
    if locked and RESULT.exists():
        raise SystemExit("The locked countries have already been tested once.")
    out = run(locked)
    if locked:
        RESULT.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
