"""Second round, open countries only: does satellite plant health help the rainfall contract?"""

import json
from pathlib import Path

import numpy as np
import polars as pl

from mirage import green, harvests, rain
from mirage.design import SEASON, Lab, judge, rank, show

RESULT = Path("docs/results/design_green.json")
NUMBERS = [f"{measure}_{part}" for measure in green.MEASURES for part in ("whole", "late")]


class GreenLab(Lab):
    def __init__(self, rows, fnid, years, table, seasons: dict[tuple, dict[str, np.ndarray]]):
        super().__init__(rows, fnid, years, table)
        self.plants = {n: np.array([rank(seasons[key[:3]][n]) for key in self.keys]) for n in NUMBERS}
        wet = self.ranks["total"]
        self.index = {"total": self.index["total"]}
        for name, plants in self.plants.items():
            self.index[name] = plants
            self.index[f"{name}_mixed"] = (wet + plants) / 2
            self.index[f"{name}_either"] = np.minimum(wet, plants)

    def features(self) -> np.ndarray:
        plants = np.stack([self.plants[n] for n in NUMBERS], axis=-1)
        return np.concatenate([super().features(), plants], axis=-1)


def season_numbers(rows: pl.DataFrame, provinces: dict[str, dict[str, np.ndarray]]) -> dict[tuple, dict]:
    """Every season's six plant numbers by year, for regions whose province has satellite data."""
    out = {}
    for region, planting, harvest, country, big, small in (
        rows.select([*SEASON, "country", "admin_1", "admin_2"]).unique().iter_rows()
    ):
        known = provinces[country]
        province = green.province_for(country, big, small, set(known))
        if province is not None:
            out[region, planting, harvest] = {
                f"{measure}_{part}": green.season_green(known[province][i], planting, harvest, part)
                for i, measure in enumerate(green.MEASURES)
                for part in ("whole", "late")
            }
    return out


def with_plants(rows: pl.DataFrame, seasons: dict[tuple, dict]) -> pl.DataFrame:
    """Only the harvests whose season has satellite data."""
    keep = [
        (r, p, h) in seasons and not np.isnan(seasons[r, p, h]["health_whole"][y - green.FIRST])
        for r, p, h, y in rows.select([*SEASON, "harvest_year"]).iter_rows()
    ]
    return rows.filter(pl.Series(keep))


def main() -> None:
    rows = harvests.load(locked=False)
    seasons = season_numbers(rows, green.load(sorted(set(rows["country"]))))
    kept = with_plants(rows, seasons)
    print(f"{kept.height} of {rows.height} harvests have satellite data,", end=" ")
    print(f"and {kept['failed'].sum()} of {rows['failed'].sum()} failures")
    with np.load(rain.OUT) as saved:
        lab = GreenLab(kept, saved["fnid"], saved["years"], saved["rain"], seasons)
    simple = {name: lab.paid(index) for name, index in lab.index.items()}
    report, paid = judge(lab, simple, ("linear", "flexible"))
    RESULT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    show(report)


if __name__ == "__main__":
    main()
