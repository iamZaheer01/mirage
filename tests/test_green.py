import numpy as np

from mirage import green


def page(rows):
    body = "\n".join(f"{y}, {w}, 0.3,290.1, {v}, {t}, {h}," for y, w, v, t, h in rows)
    return (
        f"Mean data for ZMB  Province= 7: Bié North,  from 1981 to 2024, weekly<br>\n<tt><pre>{body}\n</pre>"
    )


def test_names_meet_without_accents():
    assert green.plain("Bié") == green.plain("BIE ") == "bie"
    assert green.province_name(page([])) == "Bié North"


def test_weeks_go_to_the_right_month_and_gaps_are_left_out():
    table = green.monthly(
        page([(2000, 1, 10, 20, 15), (2000, 2, 30, 40, 35), (2000, 52, 50, 60, 55), (2001, 1, -1, -1, -1)])
    )
    y = 2000 - green.FIRST
    assert table[:, y, 0].tolist() == [20, 30, 25]
    assert table[:, y, 11].tolist() == [50, 60, 55]
    assert np.isnan(table[:, y + 1, 0]).all()


def test_every_month_has_weeks():
    table = green.monthly(page([(2000, w, 1, 1, 1) for w in range(1, 53)]))
    assert not np.isnan(table[:, 2000 - green.FIRST]).any()


def test_season_average_crosses_new_year_and_keeps_gaps():
    table = np.zeros((3, 12))
    table[0, 10:], table[1, :2] = 10, 30
    assert green.season_green(table, 11, 3, "whole")[1] == 20
    assert green.season_green(table, 11, 3, "late")[1] == 30
    table[1, 0] = np.nan
    assert np.isnan(green.season_green(table, 11, 3, "whole")[[0, 1]]).all()


def test_smaller_area_wins_then_larger_then_the_table():
    known = {"bale", "northern", "eastern", "riftvalley"}
    assert green.province_for("Burkina Faso", "Boucle du Mouhoun", "Bale", known) == "bale"
    assert green.province_for("Zambia", "Northern", "Kasama", known) == "northern"
    assert green.province_for("Zambia", "Muchinga", "Chama", known) == "eastern"
    assert green.province_for("Zambia", "Muchinga", "Mpika", known) == "northern"
    assert green.province_for("Kenya", "Uasin Gishu", "none", known) == "riftvalley"
    assert green.province_for("South Sudan", "Warrap", "none", set()) is None


def test_all_47_kenyan_counties_are_placed_once():
    assert len(green.OTHER_NAMES["Kenya"]) == 47
