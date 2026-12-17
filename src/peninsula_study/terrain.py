"""Optional 10 m terrain comparison. No live source or publication route."""

import hashlib
import math
from collections import defaultdict

import numpy as np
import shapely

from .config import SOURCES
from .errors import require
from .licensing import approve

SOURCE = "vicmap_dem_10m"
WINDOWS = (60, 100, 140)
EDGES = (0, 5, 10, 15, 20, 30, 90)
TILE = 256


def slope_grid(elevations, width):
    """Fit z = ax + by + c at grid vertices using rolling sufficient statistics.

    The caller supplies a half-window halo on every side, with NaN outside
    the DEM. Distances in the local tile frame are metres.
    """
    require(width in WINDOWS, "unsupported terrain window")
    side = width // 10
    z = np.asarray(elevations, dtype=float)
    y, x = np.indices(z.shape, dtype=float) * 10
    valid = np.isfinite(z)
    z = np.where(valid, z, 0.0)

    def sums(a):
        integral = np.pad(a, ((1, 0), (1, 0))).cumsum(0, dtype=float).cumsum(1)
        return (
            integral[side:, side:]
            - integral[side:, :-side]
            - integral[:-side, side:]
            + integral[:-side, :-side]
        )

    n = sums(valid)
    sx, sy, sz = sums(valid * x), sums(valid * y), sums(z)
    # Centre all products to eliminate the intercept. Multiplication by n
    # avoids divisions in windows without valid elevations.
    xx = n * sums(valid * x * x) - sx * sx
    yy = n * sums(valid * y * y) - sy * sy
    xy = n * sums(valid * x * y) - sx * sy
    xz = n * sums(x * z) - sx * sz
    yz = n * sums(y * z) - sy * sz
    det = xx * yy - xy * xy
    usable = (5 * n >= 4 * side * side) & (det > 0)
    gradient = np.full(n.shape, np.nan)
    np.divide(
        np.hypot(yy * xz - xy * yz, xx * yz - xy * xz), det, out=gradient, where=usable
    )
    return np.degrees(np.arctan(gradient))


def distribution(weights, weighted_sum, total):
    valid = float(sum(weights))
    return {
        "total": total,
        "valid": valid,
        "valid_pct": round(100 * valid / total, 6) if total else None,
        "mean_degrees": float(weighted_sum / valid) if valid else None,
        "bin_pct": [round(float(w) * 100 / valid, 6) for w in weights]
        if valid
        else None,
    }


def compare_grid(dataset, emo, points):
    """Compare distinct recorded positions inside EMO7 to clipped EMO7 area."""
    from rasterio.windows import Window

    t = dataset.transform
    require(
        dataset.driver == "GTiff"
        and dataset.count == 1
        and dataset.scales == (1.0,)
        and dataset.offsets == (0.0,)
        and dataset.crs.to_epsg() == 7855
        and (t.a, t.b, t.d, t.e) == (10, 0, 0, -10),
        "require one north-up 10 m EPSG:7855 GeoTIFF",
    )
    require(emo.is_valid and emo.area > 0, "invalid EMO7")
    locations = {(p.x, p.y) for p in points.values() if emo.covers(p)}
    sites: dict[tuple[int, int], list] = defaultdict(list)
    for x, y in locations:
        r = math.floor((t.f - y) / 10 + 0.5)
        c = math.floor((x - t.c) / 10 + 0.5)
        sites[r // TILE, c // TILE].append((r % TILE, c % TILE))
    # Integral-image fits use the same tile origin for all three widths.
    weights = np.zeros((3, 2, len(EDGES) - 1))
    weighted = np.zeros((3, 2))
    shared = np.zeros(2)
    common_sum = np.zeros((3, 2))
    shapely.prepare(emo)
    west, south, east, north = emo.bounds
    for top in range(
        max(0, math.floor(((t.f - north) / 10 + 0.5) / TILE)) * TILE,
        min(dataset.height + 1, math.ceil((t.f - south) / 10 + 1)),
        TILE,
    ):
        for left in range(
            max(0, math.floor(((west - t.c) / 10 + 0.5) / TILE)) * TILE,
            min(dataset.width + 1, math.ceil((east - t.c) / 10 + 1)),
            TILE,
        ):
            h, w = (
                min(TILE, dataset.height + 1 - top),
                min(TILE, dataset.width + 1 - left),
            )
            x = t.c + 10 * left - 5
            y = t.f - 10 * top + 5
            tile = shapely.box(x, y - h * 10, x + w * 10, y)
            if not emo.intersects(tile):
                continue
            area = np.full((h, w), 100.0)
            if not emo.covers(tile):
                yy, xx = np.indices((h, w))
                x0 = x + 10 * xx
                y0 = y - 10 * yy
                cells = shapely.box(x0, y0 - 10, x0 + 10, y0)
                area[~shapely.intersects(emo, cells)] = 0
                partial = (area > 0) & ~shapely.covers(emo, cells)
                area[partial] = shapely.area(shapely.intersection(cells[partial], emo))
            counts = np.zeros((h, w))
            for row, col in sites[top // TILE, left // TILE]:
                if row < h and col < w:
                    counts[row, col] += 1
            halo = dataset.read(
                1,
                window=Window(left - 7, top - 7, w + 13, h + 13),
                boundless=True,
                masked=True,
                out_dtype="float64",
            ).filled(np.nan)
            slopes = []
            for width in WINDOWS:
                pad = (140 - width) // 20
                slopes.append(
                    slope_grid(
                        halo[
                            pad : pad + h + width // 10 - 1,
                            pad : pad + w + width // 10 - 1,
                        ],
                        width,
                    )
                )
            common = np.all(np.isfinite(slopes), axis=0)
            for j, population in enumerate((counts, area)):
                shared[j] += population[common].sum()
                for i, angles in enumerate(slopes):
                    mask = np.isfinite(angles) & (population > 0)
                    weights[i, j] += np.histogram(
                        angles[mask], bins=EDGES, weights=population[mask]
                    )[0]
                    weighted[i, j] += np.sum(angles[mask] * population[mask])
                    common_sum[i, j] += np.sum(angles[common] * population[common])
    result = []
    for i, width in enumerate(WINDOWS):
        row = {"window_m": width}
        for j, (key, total) in enumerate(
            (("locations", len(locations)), ("emo7_m2", emo.area))
        ):
            row[key] = distribution(weights[i, j], weighted[i, j], total)
            row[key]["common_support"] = float(shared[j])
            row[key]["common_mean_degrees"] = (
                float(common_sum[i, j] / shared[j]) if shared[j] else None
            )
        mean = row["locations"]["mean_degrees"]
        baseline = row["emo7_m2"]["mean_degrees"]
        row["location_minus_area_degrees"] = (
            mean - baseline if mean is not None and baseline is not None else None
        )
        result.append(row)
    return {"slope_edges_degrees": list(EDGES), "windows": result}


def compare_vicmap(path, emo, points):
    """Refuse unapproved sources before touching the local raster."""
    approve([SOURCE], "analysis")
    metadata = SOURCES[SOURCE]
    import rasterio

    require(path.is_file() and not path.is_symlink(), "expected local DEM")
    with path.open("rb") as stream:
        sha = hashlib.file_digest(stream, "sha256").hexdigest()

    require(
        metadata["id"] == SOURCE
        and metadata["license"] == "CC BY 4.0"
        and metadata["catalogue_url"].startswith("https://discover.data.vic.gov.au/")
        and metadata["version"]
        and metadata["vertical_units"] == "m"
        and metadata["vertical_datum"] == "AHD"
        and sha == metadata["sha256"],
        "unverified DEM provenance",
    )
    with (
        rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_PAM_ENABLED="NO"),
        rasterio.open(path, driver="GTiff") as dataset,
    ):
        output = compare_grid(dataset, emo, points)
    output["source_sha256"] = sha
    return output
