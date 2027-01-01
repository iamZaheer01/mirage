"""The test: when a crop really failed, did the rainfall insurance pay?

python -m mirage.study    open countries only; the locked ones are in mirage.final
"""

import json
from pathlib import Path

import numpy as np
import polars as pl

from mirage import harvests, rain
from mirage.insure import payout, season_rain

CONTRACTS = {
    "main": ("total", 0.20, 0.05),
    "driest3": ("driest3", 0.20, 0.05),
    "one_in_ten": ("total", 0.10, 0.025),
}
SEASON = ["fnid", "planting_month", "harvest_month"]
RESULTS = Path("docs/results")


def add_payouts(rows: pl.DataFrame, fnid: np.ndarray, years: np.ndarray, table: np.ndarray) -> pl.DataFrame:
    """Attach each contract's payout for every harvest, from that region's own rainfall history."""
    place = {name: i for i, name in enumerate(fnid)}
    parts = []
    for region, planting, harvest in rows.select(SEASON).unique().sort(SEASON).iter_rows():
        if region not in place:
            continue
        columns = {}
        for name, (shape, start, full) in CONTRACTS.items():
            columns[name] = payout(season_rain(table[place[region]], planting, harvest, shape), start, full)
        parts.append(
            pl.DataFrame({"harvest_year": years, **columns}).with_columns(
                fnid=pl.lit(region), planting_month=pl.lit(planting), harvest_month=pl.lit(harvest)
            )
        )
    paid = pl.concat(parts).with_columns(
        pl.col("harvest_year", "planting_month", "harvest_month").cast(pl.Int64)
    )
    joined = rows.join(paid, on=[*SEASON, "harvest_year"], how="inner")
    return joined.filter(pl.col("main").is_not_nan())


def miss_rate(rows: pl.DataFrame, contract: str = "main", event: str = "failed") -> float:
    """Share of crop failures where the contract paid nothing."""
    return float((rows.filter(pl.col(event))[contract] == 0).mean())


def luck(rows: pl.DataFrame, contract: str = "main", event: str = "failed") -> float:
    """Miss rate of a contract that pays just as often in each record, but in random years."""
    rate = rows.with_columns(quiet=(pl.col(contract) == 0).mean().over("record"))
    return float(rate.filter(pl.col(event))["quiet"].mean())


def spread(
    rows: pl.DataFrame, contract: str = "main", event: str = "failed", draws: int = 2000
) -> list[float]:
    """95% range for the miss rate, redrawing whole country-years because neighbours share a drought."""
    groups = (
        rows.filter(pl.col(event))
        .group_by("country", "harvest_year")
        .agg(n=pl.len(), missed=(pl.col(contract) == 0).sum())
        .sort("country", "harvest_year")
    )
    n, missed = groups["n"].to_numpy(), groups["missed"].to_numpy()
    pick = np.random.default_rng(7).integers(0, len(n), (draws, len(n)))
    return [float(v) for v in np.quantile(missed[pick].sum(1) / n[pick].sum(1), [0.025, 0.975])]


def mark_widespread(rows: pl.DataFrame) -> pl.DataFrame:
    """Failures in years when at least half of a country's records (five or more) failed together."""
    place = ["country", "harvest_year"]
    wide = (pl.len().over(place) >= 5) & (pl.col("failed").mean().over(place) >= 0.5)
    return rows.with_columns(failed_wide=pl.col("failed") & wide, failed_alone=pl.col("failed") & ~wide)


def summary(rows: pl.DataFrame) -> dict:
    rows = mark_widespread(rows)
    good = rows.filter(pl.col("loss") <= 0)
    out = {
        "countries": rows["country"].n_unique(),
        "records": rows["record"].n_unique(),
        "seasons": rows.height,
        "first_harvest": rows["harvest_year"].min(),
        "last_harvest": rows["harvest_year"].max(),
        "contracts": {},
    }
    for name in CONTRACTS:
        result = {"paid_in_good_seasons": float((good[name] > 0).mean())}
        for event in ("failed", "severe", "failed_wide", "failed_alone"):
            hit = rows.filter(pl.col(event))
            if hit.height == 0:
                continue
            result[event] = {
                "failures": hit.height,
                "country_years": hit.select("country", "harvest_year").n_unique(),
                "missed": miss_rate(rows, name, event),
                "range95": spread(rows, name, event),
                "luck": luck(rows, name, event),
                "average_payment": float(hit[name].mean()),
            }
        out["contracts"][name] = result
    by_country = []
    for (country,), group in rows.partition_by("country", as_dict=True).items():
        if group["failed"].sum() >= 10:
            by_country.append(
                {
                    "country": country,
                    "failures": int(group["failed"].sum()),
                    "missed": miss_rate(group),
                    "luck": luck(group),
                }
            )
    out["by_country"] = sorted(by_country, key=lambda c: c["missed"])
    out["countries_equal"] = {
        "missed": float(np.mean([c["missed"] for c in by_country])),
        "luck": float(np.mean([c["luck"] for c in by_country])),
    }
    return out


def wrong_year(harvest: pl.DataFrame, fnid, years, table, tries: int = 10) -> list[float]:
    """Check 1: give every region the rain of random other years. The miss rate must fall back to luck."""
    random = np.random.default_rng(11)
    return [
        miss_rate(add_payouts(harvest, fnid, years, table[:, random.permutation(len(years))]))
        for _ in range(tries)
    ]


def main() -> None:
    with np.load(rain.OUT) as saved:
        fnid, years, table = saved["fnid"], saved["years"], saved["rain"]
    harvest = harvests.load(locked=False)
    rows = add_payouts(harvest, fnid, years, table)
    out = summary(rows)
    out["harvests_without_rain"] = harvest.height - rows.height
    out["check_wrong_year"] = wrong_year(harvest, fnid, years, table)
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "open.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
