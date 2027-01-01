"""Write the two files the map site reads: region shapes, and every harvest with its rain and payout.

python -m mirage.export_site
"""

import json
from calendar import month_name
from pathlib import Path

import geopandas as gpd
import numpy as np
import polars as pl
import rasterio
import shapely
from rasterio.features import shapes

from mirage import harvests, rain
from mirage.insure import payout, season_rain
from mirage.study import SEASON, add_payouts, luck, miss_rate

OUT = Path("web/data")
CONTRACTS = {"ten": (0.10, 0.025), "five": (0.20, 0.05), "three": (1 / 3, 1 / 12)}
EQUAL_AREA = "+proj=laea +lat_0=0 +lon_0=18 +units=m"
KILOMETRES = 1000.0
LEFT, TOP, WIDTH, HEIGHT = -3950, 2750, 7750, 6700  # km from the map centre; the far north has no data
SMOOTH = 3500  # metres
FARMS = {"mechanized_rainfed": "mechanised farms", "traditional_rainfed": "traditional farms"}
SHORT_NAMES = {"Tanzania, United Republic of": "Tanzania"}
# Runs along the Mediterranean and the Red Sea, so only Africa is kept.
AFRICA = shapely.Polygon(
    [(-20, -40), (55, -40), (55, 12.5), (51.5, 12.4), (43.6, 12.0), (43.2, 12.6), (42.3, 14.2), (40.5, 16.5),
     (38, 20.5), (35.6, 25), (34, 27.7), (32.6, 29.9), (32.3, 31.4), (32.3, 33), (15, 33.5), (11.6, 35),
     (11.4, 37.7), (5, 38), (-5.5, 35.95), (-20, 36)]
)  # fmt: skip


def every_harvest() -> pl.DataFrame:
    """Both halves of the study, now that the final test has been run."""
    return pl.concat([harvests.load(locked=False), harvests.load(locked=True)])


def path(shape) -> str:
    """An SVG path in whole kilometres from the top left corner, each point as a step from the last."""
    parts = []
    for ring_owner in getattr(shape, "geoms", [shape]):
        for ring in [ring_owner.exterior, *ring_owner.interiors]:
            x, y = np.asarray(ring.coords)[:-1].T / KILOMETRES
            points = np.stack([x - LEFT, TOP - y], axis=1).round().astype(int)
            steps = np.diff(points, axis=0)
            steps = steps[steps.any(axis=1)]
            if len(steps) < 2:
                continue  # smaller than a kilometre
            parts.append("M{},{}l".format(*points[0]) + " ".join(f"{a},{b}" for a, b in steps) + "z")
    return "".join(parts)


def land() -> shapely.Geometry:
    """Africa's outline, taken from the rainfall maps, which cover land only."""
    with rasterio.open(sorted(rain.MAPS.glob("*.tif"))[0]) as source:
        dry = (source.read(1) >= 0).astype("uint8")
        pieces = [shapely.geometry.shape(s) for s, v in shapes(dry, transform=source.transform) if v == 1]
    kept = gpd.GeoSeries([p.intersection(AFRICA) for p in pieces if p.area > 0.05], crs=4326)
    whole = kept[~kept.is_empty].to_crs(EQUAL_AREA).union_all()
    return whole.buffer(4000).buffer(-4000).simplify(5000)


def write_map(fnids: list[str]) -> dict[str, int]:
    """Region shapes, simplified together so that neighbours still share their borders."""
    places = gpd.read_file(rain.BOUNDARIES).to_crs(EQUAL_AREA)
    places["admin_2"] = places["admin_2"].fillna("none")
    places["geometry"] = places.geometry.make_valid().buffer(0)
    regions = places[places["fnid"].isin(fnids)].sort_values(["country", "admin_1", "admin_2"])
    regions = regions.reset_index(drop=True)
    smooth = shapely.coverage_simplify(regions.geometry.to_numpy(), SMOOTH)
    names = [SHORT_NAMES.get(c, c) for c in regions["country"]]
    countries = sorted(set(names))
    out, boxes = [], {c: [] for c in countries}
    for fnid, country, big, small, shape in zip(
        regions["fnid"], names, regions["admin_1"], regions["admin_2"], smooth, strict=True
    ):
        part = {
            "id": fnid,
            "c": countries.index(country),
            "n": big if small == "none" else small,
            "d": path(shape),
        }
        if small != "none" and small != big:
            part["in"] = big
        out.append(part)
        boxes[country].append(shape.bounds)
    extent = []
    for country in countries:
        box = np.array(boxes[country]) / KILOMETRES
        west, south, east, north = box[:, 0].min(), box[:, 1].min(), box[:, 2].max(), box[:, 3].max()
        extent.append([round(float(v)) for v in (west - LEFT, TOP - north, east - west, north - south)])
    joined = places.dissolve("country").geometry.buffer(1500).buffer(-1500)  # close hairline gaps
    borders = shapely.coverage_simplify(joined.to_numpy(), SMOOTH)
    data = {
        "size": [WIDTH, HEIGHT],
        "land": path(land()),
        "borders": "".join(path(b) for b in borders),
        "countries": [{"n": c, "box": b} for c, b in zip(countries, extent, strict=True)],
        "regions": out,
    }
    save("map.json", data)
    return {fnid: i for i, fnid in enumerate(regions["fnid"])}


def whole(values: np.ndarray) -> list[int | None]:
    return [None if np.isnan(v) else int(v) for v in values]


def percent_paid(paid: np.ndarray) -> list[int | None]:
    """Whole per cent of the cover, never rounding a small payment down to nothing."""
    return whole(np.where(paid > 0, np.maximum(np.round(paid * 100), 1), paid))


def line(season: np.ndarray, paid: np.ndarray) -> float:
    """Where paying years stop and unpaid years begin, halfway between the two."""
    return round(float((season[paid > 0].max() + season[paid == 0].min()) / 2), 1)


def write_harvests(rows: pl.DataFrame, place: dict[str, int]) -> None:
    with np.load(rain.OUT) as saved:
        at, table = {f: i for i, f in enumerate(saved["fnid"])}, saved["rain"]
        years = saved["years"]
    seasons, number = [], {}
    for fnid, planting, harvest in rows.select(SEASON).unique().sort(SEASON).iter_rows():
        total = season_rain(table[at[fnid]], planting, harvest)
        known = ~np.isnan(total)
        rank = np.full(len(total), np.nan)
        rank[known] = [(total[known] < v).sum() + 1 for v in total[known]]
        entry = {
            "from": month_name[planting],
            "to": month_name[(harvest - 2) % 12 + 1],
            "ends": month_name[harvest],
        }
        entry |= {"mm": whole(np.round(total)), "rank": whole(rank), "years": int(known.sum())}
        for name, (start, full) in CONTRACTS.items():
            paid = payout(total, start, full)
            entry[name] = percent_paid(paid)
            entry[name + "_line"] = line(total[known], paid[known])
        number[fnid, planting, harvest] = len(seasons)
        seasons.append(entry)
    records = []
    for group in rows.partition_by(harvests.RECORD, maintain_order=True):
        first = group.row(0, named=True)
        # A season's months can shift between years in the source, so each harvest names its own season.
        own = [number[key] for key in group.select(SEASON).iter_rows()]
        farm = FARMS.get(first["crop_production_system"])
        records.append(
            {
                "r": place[first["fnid"]],
                "crop": first["product"],
                "season": first["season_name"],
                **({"farm": farm} if farm else {}),
                "s": own[0] if len(set(own)) == 1 else own,
                "y": group["harvest_year"].to_list(),
                "kg": [round(v * 1000) for v in group["yield"]],
                "normal": [round(v * 1000) for v in group["normal"]],
                "loss": [int(v * 100 + 1e-7) for v in group["loss"]],
                "failed": [int(v) for v in group["failed"]],
            }
        )
    save("harvests.json", {"years": [int(years[0]), int(years[-1])], "seasons": seasons, "records": records})


def write_findings(rows: pl.DataFrame) -> None:
    with np.load(rain.OUT) as saved:
        paid = add_payouts(rows, saved["fnid"], saved["years"], saved["rain"])
    first_half = set(harvests.split_countries(rows["country"].to_list())[0])
    countries = []
    for (country,), part in paid.partition_by("country", as_dict=True).items():
        part = part.with_columns(record=pl.struct(harvests.RECORD).rank("dense"))
        failures = int(part["failed"].sum())
        countries.append(
            {
                "n": SHORT_NAMES.get(country, country),
                "failures": failures,
                "unpaid": int(part.filter(pl.col("failed"), pl.col("main") == 0).height),
                "missed": round(miss_rate(part), 4),
                "luck": round(luck(part), 4),
                "unseen": country not in first_half,
            }
        )
    save("findings.json", sorted(countries, key=lambda c: c["missed"]))


def save(name: str, data) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    (OUT / name).write_text(text + "\n", encoding="utf-8")
    print(f"{name}: {len(text) / 1e6:.2f} MB")


def main() -> None:
    rows = every_harvest()
    place = write_map(rows["fnid"].unique().to_list())
    write_harvests(rows, place)
    write_findings(rows)


if __name__ == "__main__":
    main()
