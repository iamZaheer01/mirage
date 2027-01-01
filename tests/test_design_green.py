import numpy as np
import polars as pl
from test_study import YEARS, world

from mirage import design, design_green


def lab(plants_decide: bool, regions: int = 60):
    """A world whose crops follow plant health (or nothing at all), and never follow rain."""
    random = np.random.default_rng(4)
    rows, fnid, table = world(0.0, regions=regions)
    plants = {f: random.random(len(YEARS)) for f in fnid}
    decide = plants if plants_decide else {f: random.random(len(YEARS)) for f in fnid}
    bad = [decide[f][y - YEARS[0]] < 0.12 for f, y in rows.select("fnid", "harvest_year").iter_rows()]
    rows = rows.with_columns(failed=pl.Series(bad), loss=pl.Series(np.where(bad, 0.6, 0.0)))
    seasons = {
        (f, 6, 10): {
            n: plants[f] if n == "health_late" else random.random(len(YEARS)) for n in design_green.NUMBERS
        }
        for f in fnid
    }
    return design_green.GreenLab(rows, fnid, YEARS, table, seasons)


def score(the_lab):
    simple = {name: the_lab.paid(index) for name, index in the_lab.index.items()}
    return design.judge(the_lab, simple, ("linear",))[0]


def test_useful_satellite_data_would_be_found():
    report = score(lab(True))
    assert set(report["picked_for_each_country"].values()) == {"health_late"}
    assert report["rules"]["chosen_blind"]["missed"] < 0.05
    assert report["rules"]["chosen_blind"]["gain_range95"][0] > 0.5
    assert report["rules"]["learned_linear"]["missed"] < 0.45


def test_useless_satellite_data_is_not_called_a_success():
    low, high = score(lab(False, regions=150))["rules"]["chosen_blind"]["gain_range95"]
    assert low < 0 < high or high < 0


def test_harvests_without_satellite_data_are_dropped():
    rows, fnid, _ = world(0.5)
    values = np.ones(len(YEARS))
    values[5] = np.nan
    seasons = {(f, 6, 10): {"health_whole": values} for f in fnid[1:]}
    kept = design_green.with_plants(rows, seasons)
    assert fnid[0] not in set(kept["fnid"]) and YEARS[5] not in set(kept["harvest_year"])
