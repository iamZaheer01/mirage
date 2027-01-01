import json

import numpy as np
import pytest
from test_study import YEARS, world

from mirage import design_green, final, green


def test_second_run_is_refused(tmp_path, monkeypatch):
    done = tmp_path / "locked.json"
    done.write_text(json.dumps({}))
    monkeypatch.setattr(final, "RESULT", done)
    monkeypatch.setattr("sys.argv", ["final", "--locked"])
    monkeypatch.setattr(final, "run", lambda locked: pytest.fail("must not run"))
    with pytest.raises(SystemExit):
        final.main()


def test_country_wide_failures_compare_both_rules(monkeypatch):
    """Crops fail country-wide in three years that plants see and rain does not."""
    rows, fnid, table = world(0.0)
    hit = np.isin(rows["harvest_year"].to_numpy(), [1990, 2000, 2010])
    rows = rows.with_columns(failed=hit, loss=np.where(hit, 0.6, 0.0))
    plants = np.random.default_rng(1).random(len(YEARS)) + 1
    plants[[1990 - 1981, 2000 - 1981, 2010 - 1981]] = 0
    seasons = {(f, 6, 10): dict.fromkeys(design_green.NUMBERS, plants) for f in fnid}
    monkeypatch.setattr(final, "season_numbers", lambda rows, provinces: seasons)
    out = final.plants_against_rain(rows, fnid, YEARS, table, {})
    assert out["country_wide_failures"] == hit.sum() and out["wide_missed_plants"] == 0
    assert out["wide_missed_rain"] > 0.6 and out["success"] and len(out["events"]) == 18


def test_names_for_regions_split_after_the_map_was_drawn():
    assert green.province_for("Ghana", "Savannah", "none", {"northern", "volta"}) == "northern"
    assert green.province_for("Sudan", "North Kordofan", "none", {"northern", "kordofan"}) == "kordofan"
