import numpy as np
import pytest

from mirage.insure import payout, season_months, season_rain


def test_season_inside_one_year():
    assert season_months(6, 10) == [(0, 6), (0, 7), (0, 8), (0, 9)]


def test_season_crossing_new_year():
    assert season_months(11, 3) == [(1, 11), (1, 12), (0, 1), (0, 2)]


def test_full_year_season():
    months = season_months(1, 12)
    assert months == [(0, m) for m in range(1, 12)]


def test_rain_uses_the_year_before_for_planting_months():
    rain = np.zeros((3, 12))
    rain[0, 10], rain[1, 0], rain[1, 10] = 5, 2, 100  # Nov year 0, Jan year 1, Nov year 1
    total = season_rain(rain, 11, 3)
    assert np.isnan(total[0]) and total[1] == 7 and total[2] == 100


def test_driest_three_months_in_a_row():
    rain = np.tile([0, 0, 0, 0, 9, 1, 2, 3, 9, 0, 0, 0], (1, 1)).astype(float)
    assert season_rain(rain, 5, 10, "driest3")[0] == 6


def test_pays_about_one_year_in_five_and_never_when_wet():
    rain = np.random.default_rng(0).gamma(5, 100, 2000)
    paid = payout(rain)
    assert np.mean(paid > 0) == pytest.approx(0.20, abs=0.005)
    assert np.mean(paid == 1) == pytest.approx(0.05, abs=0.005)
    assert paid[np.argmax(rain)] == 0 and paid[np.argmin(rain)] == 1


def test_drier_never_pays_less():
    rain = np.random.default_rng(1).gamma(5, 100, 60)
    paid = payout(rain)[np.argsort(rain)]
    assert np.all(np.diff(paid) <= 1e-9)


def test_missing_years_stay_missing():
    rain = np.array([np.nan, *np.arange(1.0, 30)])
    assert np.isnan(payout(rain)[0]) and not np.isnan(payout(rain)[1:]).any()
