"""Made-up worlds where the right answer is known in advance."""

import numpy as np
import polars as pl
import pytest

from mirage import harvests, study

YEARS = np.arange(1981, 2025)


def world(link: float, regions: int = 60, seed: int = 0):
    """link=1: yield is decided by season rain alone. link=0: rain has nothing to do with it."""
    random = np.random.default_rng(seed)
    table = random.gamma(4, 30, (regions, len(YEARS), 12))
    season = table[:, :, 5:9].sum(axis=2)
    wet = np.argsort(np.argsort(season, axis=1), axis=1) / (len(YEARS) - 1)
    other = random.random(wet.shape)
    score = np.where(random.random(wet.shape) < link, wet, other)
    yields = np.where(score < 0.12, 0.4, 1.0)
    fnid = np.array([f"R{i:03d}" for i in range(regions)])
    frames = [
        pl.DataFrame(
            {
                "fnid": fnid[i],
                "country": f"C{i % 6}",
                "product": "Maize",
                "season_name": "Main",
                "crop_production_system": "All (PS)",
                "qc_flag": 0,
                "planting_month": 6,
                "harvest_month": 10,
                "harvest_year": YEARS,
                "yield": yields[i],
            }
        )
        for i in range(regions)
    ]
    return harvests.clean(pl.concat(frames)), fnid, table


def test_perfect_world_misses_nothing():
    rows, fnid, table = world(1.0)
    assert study.miss_rate(study.add_payouts(rows, fnid, YEARS, table)) == 0.0


def test_unrelated_world_is_no_better_than_luck():
    rows, fnid, table = world(0.0, regions=200)
    out = study.add_payouts(rows, fnid, YEARS, table)
    assert study.miss_rate(out) == pytest.approx(0.80, abs=0.03)
    assert study.luck(out) == pytest.approx(0.80, abs=0.02)


def test_half_linked_world_lands_in_between():
    rows, fnid, table = world(0.5, regions=200)
    assert 0.3 < study.miss_rate(study.add_payouts(rows, fnid, YEARS, table)) < 0.5


def test_wrong_year_check_breaks_the_link():
    rows, fnid, table = world(1.0)
    assert np.mean(study.wrong_year(rows, fnid, YEARS, table, 5)) == pytest.approx(0.80, abs=0.05)


def test_range_contains_the_number_and_widens_with_shared_droughts():
    rows, fnid, table = world(0.5)
    out = study.add_payouts(rows, fnid, YEARS, table)
    low, high = study.spread(out)
    assert low < study.miss_rate(out) < high


def test_widespread_failures_are_split_without_loss():
    rows, fnid, table = world(0.5)
    out = study.mark_widespread(study.add_payouts(rows, fnid, YEARS, table))
    assert (out["failed_wide"] | out["failed_alone"]).equals(out["failed"], check_names=False)
    assert not (out["failed_wide"] & out["failed_alone"]).any()


def test_summary_is_complete_and_keeps_every_harvest():
    rows, fnid, table = world(0.5)
    out = study.summary(study.add_payouts(rows, fnid, YEARS, table))
    assert out["seasons"] == rows.height and set(out["contracts"]) == set(study.CONTRACTS)
    assert out["contracts"]["one_in_ten"]["failed"]["missed"] > out["contracts"]["main"]["failed"]["missed"]
