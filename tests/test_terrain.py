import math

import numpy as np
import pytest
from rasterio.io import MemoryFile
from rasterio.transform import from_origin
from shapely import Point, box, union_all

from peninsula_study import licensing, terrain
from peninsula_study.config import digest
from peninsula_study.terrain import SOURCE, compare_grid, compare_vicmap, slope_grid


def raster(z):
    with MemoryFile() as mem:
        with mem.open(
            driver="GTiff",
            height=z.shape[0],
            width=z.shape[1],
            count=1,
            dtype="float64",
            crs="EPSG:7855",
            transform=from_origin(0, 400, 10, 10),
            nodata=-9999,
        ) as ds:
            ds.write(z.astype(float), 1)
        return mem.read()


@pytest.mark.parametrize("width", [60, 100, 140])
def test_plane_and_threshold(width):
    n = width // 10
    y, x = np.indices((n, n), dtype=float)
    z = 10 + 3 * x + 4 * y
    missing = n * n // 5
    z.flat[:missing] = np.nan
    assert slope_grid(z, width)[0, 0] == pytest.approx(math.degrees(math.atan(0.5)))
    z.flat[missing] = np.nan
    assert np.isnan(slope_grid(z, width)[0, 0])


def test_dem_license_and_area(tmp_path, monkeypatch):
    emo = box(100, 100, 201, 210).difference(box(150, 140, 163, 155))
    sites = {
        "a": Point(130, 170),
        "b": Point(130, 170),
        "hole": Point(155, 150),
        "outside": Point(250, 240),
    }
    path = tmp_path / "synthetic.tif"
    with pytest.raises(ValueError, match="unapproved"):
        compare_vicmap(path, emo, sites)
    _, x = np.indices((40, 40))
    raw = raster(x * 2)
    path.write_bytes(raw)
    # Simulate a future reviewed registry in this test only, using a generated plane.
    policy = licensing.load("source_policy")
    policy[SOURCE].update(analysis_allowed=True, approved_licence="CC BY 4.0")
    monkeypatch.setattr(licensing, "load", lambda _: policy)
    monkeypatch.setattr(licensing, "CORE", [*licensing.CORE, SOURCE])
    monkeypatch.setitem(
        terrain.SOURCES,
        SOURCE,
        {
            "id": SOURCE,
            "license": "CC BY 4.0",
            "catalogue_url": "https://discover.data.vic.gov.au/synthetic",
            "version": "test",
            "vertical_units": "m",
            "vertical_datum": "AHD",
            "sha256": digest(raw),
        },
    )
    report = compare_vicmap(path, emo, sites)
    assert [r["window_m"] for r in report["windows"]] == [60, 100, 140]
    for row in report["windows"]:
        assert row["locations"]["valid"] == 1
        assert row["emo7_m2"]["valid"] == pytest.approx(emo.area)
        assert row["locations"]["mean_degrees"] == pytest.approx(
            math.degrees(math.atan(0.2))
        )
        assert row["emo7_m2"]["common_mean_degrees"] == pytest.approx(
            row["locations"]["mean_degrees"]
        )
        assert row["emo7_m2"]["bin_pct"] == [0, 0, 100, 0, 0, 0]
    path.write_bytes(raw + b"changed")
    with pytest.raises(ValueError, match="provenance"):
        compare_vicmap(path, emo, sites)


def test_grid_edges_and_window_sensitivity(monkeypatch):
    monkeypatch.setattr(terrain, "TILE", 10)
    emo = union_all([box(-5, 305, 95, 405), box(290, 90, 420, 199)])
    _, x = np.indices((40, 40))
    z = x.astype(float) ** 3 / 100
    with MemoryFile(raster(z)) as memory, memory.open() as ds:
        report = compare_grid(
            ds,
            emo,
            {
                "corner": Point(0, 400),
                "valid": Point(300, 150),
                "edge": Point(418, 150),
            },
        )
    windows = report["windows"]
    assert windows[0]["locations"]["valid"] == 1
    assert (
        0 < windows[2]["emo7_m2"]["valid"] < windows[0]["emo7_m2"]["valid"] < emo.area
    )
    assert (
        windows[0]["locations"]["mean_degrees"]
        != windows[2]["locations"]["mean_degrees"]
    )
    with MemoryFile(raster(np.full((40, 40), -9999))) as memory, memory.open() as ds:
        row = compare_grid(ds, box(100, 100, 200, 200), {})["windows"][0]
    assert row["locations"]["valid_pct"] is None and row["emo7_m2"]["bin_pct"] is None
