"""Check 2: do famous droughts look dry in the rainfall? Uses rainfall only, never a harvest."""

import numpy as np
import polars as pl

from mirage import harvests, rain
from mirage.insure import season_rain

FAMOUS = {
    "Sahel 1984": (1984, 6, 11, ["Burkina Faso", "Chad", "Mali", "Niger", "Senegal"]),
    "Southern Africa 1992": (1992, 11, 5, ["Malawi", "Mozambique", "South Africa", "Zambia", "Zimbabwe"]),
    "Southern Africa 2016": (2016, 11, 5, ["Malawi", "Mozambique", "South Africa", "Zambia", "Zimbabwe"]),
}


def main() -> None:
    with np.load(rain.OUT) as saved:
        fnid, years, table = saved["fnid"], saved["years"], saved["rain"]
    where = pl.read_csv(harvests.FILE, columns=["fnid", "country"]).unique()
    country = dict(where.iter_rows())
    for name, (year, planting, harvest, places) in FAMOUS.items():
        for place in places:
            ranks = []
            for i, region in enumerate(fnid):
                if country.get(region) == place:
                    season = season_rain(table[i], planting, harvest)
                    season = season[~np.isnan(season)] if year != years[0] else season
                    at = year - (years[-1] - len(season) + 1)
                    ranks.append((season < season[at]).sum() + 1)
            print(f"{name:22s}{place:14s} middle region: driest no. {np.median(ranks):4.0f} of {len(season)}")


if __name__ == "__main__":
    main()
