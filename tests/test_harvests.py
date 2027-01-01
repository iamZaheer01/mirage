import numpy as np
import polars as pl

from mirage import harvests as h


def rows(**kw):
    n = kw.pop("n", 20)
    base = dict(
        fnid="A",
        country="Mali",
        product="Maize",
        season_name="Main",
        crop_production_system="All (PS)",
        qc_flag=0,
    )
    base.update(kw)
    years = list(range(1990, 1990 + n))
    return pl.DataFrame({**{k: [v] * n for k, v in base.items()}, "harvest_year": years, "yield": [1.0] * n})


def test_normal_ignores_the_season_itself_and_far_years():
    years = np.arange(2000, 2021)
    yields = np.where(years < 2010, 1.0, 9.0)
    yields[3] = 0.0
    normal = h.normal_yield(years, yields)
    assert normal[3] == 1.0  # a disaster does not lower its own bar
    assert normal[20] == 9.0  # 2020 is not compared with the 2000s


def test_normal_needs_five_neighbours():
    years = np.array([2000, 2001, 2002, 2003, 2004, 2005, 2020])
    normal = h.normal_yield(years, np.ones(7))
    assert normal[0] == 1.0 and np.isnan(normal[6])


def test_failure_line_is_exactly_thirty_percent():
    raw = rows()
    for value, expected in ((0.70, True), (0.701, False)):
        changed = raw.with_columns(
            pl.when(pl.col("harvest_year") == 2000).then(value).otherwise("yield").alias("yield")
        )
        out = h.clean(changed).filter(pl.col("harvest_year") == 2000)
        assert out["failed"].item() is expected


def test_drops_irrigated_offseason_flagged_short_and_out_of_range():
    keep = rows()
    bad = [
        rows(fnid="B", crop_production_system="irrigated"),
        rows(fnid="C", season_name="Gu-off"),
        rows(fnid="D", qc_flag=2),
        rows(fnid="E", n=14),
        rows(fnid="F", product="Rice"),
    ]
    assert set(h.clean(pl.concat([keep, *bad]))["fnid"]) == {"A"}


def test_kenya_total_used_only_without_its_parts():
    raw = pl.concat(
        [
            rows(country="Kenya", season_name="Annual"),
            rows(country="Kenya", season_name="Long"),
            rows(country="Kenya", fnid="K2", season_name="Annual"),
        ]
    )
    got = set(h.clean(raw).select("fnid", "season_name").iter_rows())
    assert got == {("A", "Long"), ("K2", "Annual")}


def test_zimbabwe_communal_dropped_when_all_exists():
    raw = pl.concat(
        [
            rows(country="Zimbabwe"),
            rows(country="Zimbabwe", crop_production_system="Communal (PS)"),
            rows(country="Zimbabwe", fnid="Z2", crop_production_system="Communal (PS)"),
        ]
    )
    got = set(h.clean(raw).select("fnid", "crop_production_system").iter_rows())
    assert got == {("A", "All (PS)"), ("Z2", "Communal (PS)")}


def test_split_has_no_overlap():
    a, b = h.split_countries(["D", "A", "C", "B", "A"])
    assert (a, b) == (["A", "C"], ["B", "D"])
