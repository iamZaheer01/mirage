import geopandas as gpd
import numpy as np
import pytest
from shapely.geometry import Polygon, box

from mirage import rain as r


def exact_mean(shape, rain):
    """The second, separate calculation: cut every cell with the real border instead of counting pieces."""
    west, south, east, north = shape.bounds
    total = area = 0.0
    for row in range(int((r.NORTH - north) / r.CELL) - 1, int((r.NORTH - south) / r.CELL) + 2):
        for col in range(int((west - r.WEST) / r.CELL) - 1, int((east - r.WEST) / r.CELL) + 2):
            x, y = r.WEST + col * r.CELL, r.NORTH - row * r.CELL
            shared = shape.intersection(box(x, y - r.CELL, x + r.CELL, y)).area * np.cos(
                np.radians(y - r.CELL / 2)
            )
            total, area = total + shared * rain[row, col], area + shared
    return total / area


def fake_rain():
    return np.random.default_rng(3).gamma(2, 50, (r.ROWS, r.COLS)).astype("float32")


def test_one_whole_cell():
    rain = fake_rain()
    x, y = r.WEST + 700 * r.CELL, r.NORTH - 900 * r.CELL
    cells, weights = r.cell_weights(box(x + 1e-6, y - r.CELL + 1e-6, x + r.CELL - 1e-6, y - 1e-6))
    assert r.region_means(rain, [cells], [weights])[0] == pytest.approx(rain[900, 700])


def test_matches_exact_cutting_on_a_slanted_shape():
    rain = fake_rain()
    shape = Polygon([(30.01, -12.3), (31.37, -12.02), (31.1, -13.4), (30.3, -13.1)])
    assert r.region_means(rain, *[[v] for v in r.cell_weights(shape)])[0] == pytest.approx(
        exact_mean(shape, rain), rel=0.003
    )


def test_sea_cells_are_left_out():
    rain = np.full((r.ROWS, r.COLS), 100.0)
    cells, weights = r.cell_weights(box(30, -13, 31, -12))
    rain.ravel()[cells[:50]] = -9999
    assert r.region_means(rain, [cells], [weights])[0] == pytest.approx(100)
    rain.ravel()[cells] = -9999
    assert np.isnan(r.region_means(rain, [cells], [weights])[0])


@pytest.mark.skipif(not r.BOUNDARIES.exists(), reason="boundary file not downloaded")
def test_real_regions_match_exact_cutting():
    rain = fake_rain()
    shapes = gpd.read_file(r.BOUNDARIES).geometry
    small = shapes[shapes.area < 0.6].iloc[::70]
    assert len(small) >= 8
    for shape in small:
        got = r.region_means(rain, *[[v] for v in r.cell_weights(shape)])[0]
        assert got == pytest.approx(exact_mean(shape, rain), rel=0.02)
