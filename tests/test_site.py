import json
import re
from pathlib import Path

import pytest

SITE, RESULTS = Path("web"), Path("docs/results")
CONTRACT = {"five": "main", "ten": "one_in_ten"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def site():
    return read(SITE / "data/harvests.json")


def published():
    return [read(RESULTS / "open.json"), read(RESULTS / "locked.json")["question_1"]]


def count(site, contract):
    """Count failures and unpaid failures the way the page does."""
    first, failed, unpaid = site["years"][0], 0, 0
    for record in site["records"]:
        for i, year in enumerate(record["y"]):
            season = record["s"] if isinstance(record["s"], int) else record["s"][i]
            paid = site["seasons"][season][contract][year - first]
            if record["failed"][i]:
                failed += 1
                unpaid += paid == 0
    return failed, unpaid


@pytest.mark.parametrize("contract", CONTRACT)
def test_page_data_gives_the_published_totals(site, contract):
    parts = [half["contracts"][CONTRACT[contract]]["failed"] for half in published()]
    wanted = sum(p["failures"] for p in parts), sum(round(p["missed"] * p["failures"]) for p in parts)
    assert count(site, contract) == wanted


def test_every_harvest_is_there_and_has_rain(site):
    assert sum(len(r["y"]) for r in site["records"]) == sum(half["seasons"] for half in published())
    assert len(site["records"]) == sum(half["records"] for half in published())


def test_country_table_matches_the_tests():
    shown = {c["n"]: c for c in read(SITE / "data/findings.json")}
    for half in published():
        for country in half["by_country"]:
            row = shown[country["country"].split(",")[0]]
            assert row["failures"] == country["failures"]
            assert row["missed"] == pytest.approx(country["missed"], abs=1e-4)
            assert row["luck"] == pytest.approx(country["luck"], abs=1e-4)


def test_loss_shown_agrees_with_failure(site):
    for record in site["records"]:
        assert all(
            (loss >= 30) == bool(bad) for loss, bad in zip(record["loss"], record["failed"], strict=True)
        )


def test_trigger_line_splits_paid_from_unpaid_years(site):
    for season in site["seasons"]:
        for name in ("ten", "five", "three"):
            for mm, paid in zip(season["mm"], season[name], strict=True):
                if mm is not None and abs(mm - season[name + "_line"]) > 1:
                    assert (mm < season[name + "_line"]) == (paid > 0)


def test_regions_and_records_point_at_each_other(site):
    shapes = read(SITE / "data/map.json")
    used = {r["r"] for r in site["records"]}
    assert used == set(range(len(shapes["regions"])))
    drawable = re.compile(r"(M-?\d+,-?\d+l-?\d+,-?\d+( -?\d+,-?\d+)+z)+")
    assert all(
        drawable.fullmatch(d)
        for d in [shapes["land"], shapes["borders"], *(r["d"] for r in shapes["regions"])]
    )


def test_numbers_written_in_the_page_are_the_real_ones():
    page = re.sub(r"<[^>]+>", "", (SITE / "index.html").read_text(encoding="utf-8"))
    main = [half["contracts"]["main"]["failed"] for half in published()]
    failures, missed = sum(m["failures"] for m in main), sum(round(m["missed"] * m["failures"]) for m in main)
    luck = sum(m["luck"] * m["failures"] for m in main) / failures
    assert f"nothing in {missed:,} of {failures:,} crop failures" in page
    assert f"would have missed {luck:.0%}" in page
    assert (
        f"missed {main[0]['missed']:.0%} of failures in the first half, and {main[1]['missed']:.0%}" in page
    )
    assert f"{sum(half['seasons'] for half in published()):,} harvests" in page
    unseen = read(RESULTS / "locked.json")["question_2"]
    assert f"{unseen['wide_missed_rain']:.0%}{unseen['wide_missed_plants']:.0%}" in page


def test_every_site_file_gets_a_new_address_with_each_release():
    """The publishing step swaps v=dev for the release, so browsers never mix old and new files."""
    page, script, style = (
        (SITE / f).read_text(encoding="utf-8") for f in ("index.html", "app.js", "app.css")
    )
    assert 'href="app.css?v=dev"' in page and 'src="app.js?v=dev"' in page
    assert 'from "./model.js?v=dev"' in script and ".json?v=dev`" in script
    assert all("?v=dev" in line for line in style.splitlines() if line.startswith("@import"))
