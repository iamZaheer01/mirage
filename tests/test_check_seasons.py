import json
from pathlib import Path

import polars as pl

from mirage.check_seasons import months_long, shift


def season(planting, harvest):
    return pl.DataFrame({"planting_month": [planting], "harvest_month": [harvest]})


def test_season_length_counts_up_to_the_month_before_the_harvest():
    assert months_long(season(11, 5)).to_list() == [6]
    assert months_long(season(6, 11)).to_list() == [5]
    assert months_long(season(11, 11)).to_list() == [12]


def test_moving_a_season_wraps_around_the_year():
    assert shift(season(12, 1), 1, -1).rows() == [(1, 12)]
    assert shift(season(6, 11), 0, 0).rows() == [(6, 11)]


def test_written_range_is_the_real_one():
    found = json.loads(Path("docs/results/seasons.json").read_text(encoding="utf-8"))
    missed = [v["missed"] for v in found.values()]
    assert {v["failures"] for v in found.values()} == {5903}
    written = f"{min(missed):.0%} to {max(missed):.0%}"
    for page in ("README.md", "docs/FINAL.md", "web/index.html"):
        assert written in Path(page).read_text(encoding="utf-8"), page
