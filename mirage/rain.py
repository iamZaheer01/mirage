"""Real rainfall: average each monthly CHIRPS map over every region, weighting cells by shared area."""

from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import rasterize
from rasterio.transform import from_origin

MAPS = Path("data/raw/rain")
BOUNDARIES = Path("data/raw/harvest/hvstat_africa_boundary_v1.2.gpkg")
OUT = Path("data/region_rain.npz")
WEST, NORTH, CELL = -20.0, 40.0, 0.05
ROWS, COLS = 1600, 1500
FINE = 10  # each rainfall cell is cut into 10 x 10 pieces to see how much of it lies in the region
FIRST, LAST = 1981, 2024


def cell_weights(shape, fine: int = FINE) -> tuple[np.ndarray, np.ndarray]:
    """Flat cell numbers that a region touches, and the area it shares with each of them."""
    west, south, east, north = shape.bounds
    c0, c1 = int((west - WEST) // CELL), int((east - WEST) // CELL) + 1
    r0, r1 = int((NORTH - north) // CELL), int((NORTH - south) // CELL) + 1
    c0, r0, c1, r1 = max(c0, 0), max(r0, 0), min(c1, COLS), min(r1, ROWS)
    step = CELL / fine
    grid = rasterize(
        [(shape, 1)],
        out_shape=((r1 - r0) * fine, (c1 - c0) * fine),
        transform=from_origin(WEST + c0 * CELL, NORTH - r0 * CELL, step, step),
        dtype="uint8",
    )
    share = grid.reshape(r1 - r0, fine, c1 - c0, fine).mean(axis=(1, 3))
    rows, cols = np.nonzero(share)
    latitude = NORTH - (rows + r0 + 0.5) * CELL
    return (rows + r0) * COLS + cols + c0, share[rows, cols] * np.cos(np.radians(latitude))


def region_means(rain: np.ndarray, cells: list[np.ndarray], weights: list[np.ndarray]) -> np.ndarray:
    """Area-weighted mean per region, leaving out sea and missing cells (stored as -9999)."""
    owner = np.repeat(np.arange(len(cells)), [len(c) for c in cells])
    value, weight = rain.ravel()[np.concatenate(cells)].astype(float), np.concatenate(weights)
    good = value >= 0
    known = np.bincount(owner[good], weight[good], len(cells))
    total = np.bincount(owner[good], weight[good] * value[good], len(cells))
    enough = known > 0.5 * np.bincount(owner, weight, len(cells))
    return np.divide(total, known, out=np.full(len(cells), np.nan), where=enough)


def one_year(year: int, cells: list[np.ndarray], weights: list[np.ndarray]) -> np.ndarray:
    """Regions by twelve months."""
    out = np.full((len(cells), 12), np.nan)
    for month in range(12):
        with rasterio.open(MAPS / f"chirps-v3.0.{year}.{month + 1:02d}.tif") as source:
            if source.shape != (ROWS, COLS) or abs(source.transform.c - WEST) > 1e-6:
                raise ValueError(f"unexpected map layout in {source.name}")
            out[:, month] = region_means(source.read(1), cells, weights)
    return out


def build(first: int = FIRST, last: int = LAST, out: Path = OUT) -> None:
    regions = gpd.read_file(BOUNDARIES)
    pairs = [cell_weights(shape) for shape in regions.geometry]
    cells, weights = [p[0] for p in pairs], [p[1] for p in pairs]
    years = np.arange(first, last + 1)
    with ProcessPoolExecutor(5) as pool:
        yearly = list(pool.map(one_year, years.tolist(), repeat(cells), repeat(weights)))
    table = np.stack(yearly, axis=1)
    np.savez_compressed(out, fnid=regions["fnid"].to_numpy(str), years=years, rain=table)
    print(f"{len(regions)} regions, {table.size:,} region-months, {np.isnan(table).sum()} missing")


if __name__ == "__main__":
    build()
