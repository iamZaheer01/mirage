import numpy as np
import polars as pl
import pytest
from test_study import YEARS, world

from mirage import design, study


def test_cap_stops_a_flood_from_hiding_a_dry_month():
    months = np.full((21, 3), 100.0)
    months[0] = [10, 500, 100]  # dry, then flooded: more rain in total than usual
    assert months[0].sum() > 300
    assert design.capped(months, 1.0)[0] == pytest.approx(210)


def test_peak_finds_the_normally_wettest_months():
    months = np.tile([10.0, 50, 90, 80, 20], (5, 1))
    assert design.peak(months, 2)[0].tolist() == [90, 80]
    assert design.peak(months, 9).shape == (5, 5)


def test_rank_runs_from_zero_to_one_and_keeps_gaps():
    got = design.rank(np.array([np.nan, 5.0, 1.0, 9.0, 5.0]))
    assert np.isnan(got[0]) and got[2] == 0 and got[3] == 1 and got[1] == got[4] == 0.5


def test_thirds_use_every_month_once():
    months = np.arange(14.0).reshape(2, 7)
    assert np.allclose(sum(design.thirds(months)), months.sum(1))


def test_total_rule_equals_the_main_contract():
    rows, fnid, table = world(0.5)
    lab = design.Lab(rows, fnid, YEARS, table)
    main = study.add_payouts(rows, fnid, YEARS, table).sort("record", "harvest_year")["main"].to_numpy()
    assert np.allclose(lab.paid(lab.index["total"]), main)


@pytest.mark.parametrize("kind", ["parts", "linear", "flexible"])
def test_learned_rule_never_sees_the_country_left_out(kind):
    rows, fnid, table = world(0.5)
    spoiled = rows.with_columns(loss=pl.when(pl.col("country") == "C2").then(-5.0).otherwise(pl.col("loss")))
    a = design.Lab(rows, fnid, YEARS, table).learned(kind, {"C2"})
    b = design.Lab(spoiled, fnid, YEARS, table).learned(kind, {"C2"})
    assert np.array_equal(a, b, equal_nan=True)


def test_a_real_improvement_would_be_found():
    """If harvests truly depended on the middle of the season, the search must notice."""
    rows, fnid, table = world(1.0)
    rain = table[:, :, 5:9]
    middle = np.array_split(np.arange(4), 3)[1]
    wet = np.argsort(np.argsort(rain[:, :, middle].sum(2), axis=1), axis=1) / (len(YEARS) - 1)
    place = {name: i for i, name in enumerate(fnid)}
    bad = [wet[place[f], y - YEARS[0]] < 0.12 for f, y in rows.select("fnid", "harvest_year").iter_rows()]
    rows = rows.with_columns(failed=pl.Series(bad), loss=pl.Series(np.where(bad, 0.6, 0.0)))
    lab = design.Lab(rows, fnid, YEARS, table)
    paid = {name: lab.paid(index) for name, index in lab.index.items()}
    assert design.choose(lab, paid, sorted(set(lab.country))) == "middle"
    low, _ = design.gain_range(lab, paid["total"], paid["middle"])
    assert low > 0.2
