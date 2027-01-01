"""Real harvests: clean the HarvestStat Africa file and mark the seasons when a crop failed."""

from pathlib import Path

import numpy as np
import polars as pl

FILE = Path("data/raw/harvest/hvstat_africa_data_v1.2.csv")
CROPS = ("Maize", "Sorghum", "Millet")
FIRST, LAST = 1982, 2024
MIN_SEASONS = 15
WINDOW, MIN_NEIGHBOURS = 5, 5
FAILURE, SEVERE = 0.30, 0.50

# These crops drink from rivers, dams or leftover floodwater, not from the season's rain.
NOT_RAIN_SYSTEMS = (
    "irrigated",
    "surface water",
    "parastatal recessional",
    "dam irrigation",
    "Plaine/Bas-fond irrigated (PS)",
)
NOT_RAIN_SEASONS = ("Cold-off", "Gu-off", "Deyr-off", "Walo", "Decrue controlee", "Bas-fond")

RECORD = ["fnid", "product", "season_name", "crop_production_system"]


def normal_yield(years: np.ndarray, yields: np.ndarray) -> np.ndarray:
    """Middle value of the other seasons within five years either side; NaN when fewer than five exist."""
    out = np.full(len(years), np.nan)
    for i, year in enumerate(years):
        near = (np.abs(years - year) <= WINDOW) & (years != year)
        if near.sum() >= MIN_NEIGHBOURS:
            out[i] = np.median(yields[near])
    return out


def split_countries(countries: list[str]) -> tuple[list[str], list[str]]:
    """Every second country, in alphabetical order, is locked until the final test."""
    ordered = sorted(set(countries))
    return ordered[0::2], ordered[1::2]


def _drop_double_counted(rows: pl.DataFrame) -> pl.DataFrame:
    """Keep one copy where the file holds a harvest both on its own and inside a larger total."""
    place = ["fnid", "product"]
    parts = (
        rows.filter(pl.col("country") == "Kenya", pl.col("season_name") != "Annual").select(place).unique()
    )
    kenya_total = (pl.col("country") == "Kenya") & (pl.col("season_name") == "Annual")
    rows = rows.join(parts.with_columns(has_parts=True), on=place, how="left")
    rows = rows.filter(~(kenya_total & pl.col("has_parts").fill_null(False))).drop("has_parts")

    zimbabwe = pl.col("country") == "Zimbabwe"
    whole = (
        rows.filter(zimbabwe, pl.col("crop_production_system") == "All (PS)")
        .select(place)
        .unique()
        .with_columns(has_whole=True)
    )
    rows = rows.join(whole, on=place, how="left")
    part = zimbabwe & (pl.col("crop_production_system") != "All (PS)")
    return rows.filter(~(part & pl.col("has_whole").fill_null(False))).drop("has_whole")


def clean(raw: pl.DataFrame) -> pl.DataFrame:
    """Rain-fed staple harvests from records with enough seasons, each judged against its own normal."""
    rows = raw.filter(
        pl.col("product").is_in(CROPS),
        pl.col("yield").is_not_null(),
        pl.col("qc_flag") == 0,
        pl.col("harvest_year").is_between(FIRST, LAST),
        ~pl.col("crop_production_system").is_in(NOT_RAIN_SYSTEMS),
        ~pl.col("season_name").is_in(NOT_RAIN_SEASONS),
    )
    rows = rows.filter(pl.len().over(RECORD) >= MIN_SEASONS)
    rows = _drop_double_counted(rows).sort([*RECORD, "harvest_year"])
    judged = []
    for record, group in enumerate(rows.partition_by(RECORD, maintain_order=True)):
        years, yields = group["harvest_year"].to_numpy(), group["yield"].to_numpy()
        judged.append(
            group.with_columns(record=pl.lit(record), normal=pl.Series(normal_yield(years, yields)))
        )
    out = pl.concat(judged).filter(pl.col("normal").is_not_nan(), pl.col("normal") > 0)
    loss = 1 - pl.col("yield") / pl.col("normal")
    # Rounded so that a loss of exactly 30% is not lost to floating-point dust.
    return out.with_columns(loss=loss.round(9)).with_columns(
        failed=pl.col("loss") >= FAILURE, severe=pl.col("loss") >= SEVERE
    )


def load(locked: bool = False) -> pl.DataFrame:
    """Open countries by default. The locked ones are only for the single final test."""
    rows = clean(pl.read_csv(FILE, infer_schema_length=100_000))
    open_countries, locked_countries = split_countries(rows["country"].to_list())
    return rows.filter(pl.col("country").is_in(locked_countries if locked else open_countries))
