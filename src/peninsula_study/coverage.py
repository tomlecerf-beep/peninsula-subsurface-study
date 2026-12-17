from math import floor

from .config import CFG


def pct(n, d):
    return round(100 * n / d, 2) if d else None


def spatial(emo, points, inside):
    from shapely import box, union_all

    size = CFG["grid_size_m"]
    x, y, u, v = [floor(a / size) for a in emo.bounds]
    cells = {
        (i, j)
        for i in range(x, u + 1)
        for j in range(y, v + 1)
        if emo.intersection(
            box(i * size, j * size, (i + 1) * size, (j + 1) * size)
        ).area
        > 0
    }
    occupied = set()
    for key in inside:
        g = points[key]
        i, j = (floor(g.x / size), floor(g.y / size))
        choices = [
            (a, b)
            for a in (i, i - 1)
            for b in (j, j - 1)
            if (a, b) in cells
            and box(
                a * size,
                b * size,
                (a + 1) * size,
                (b + 1) * size,
            ).covers(g)
        ]
        occupied.add(choices[0])
    result = {
        "grid_size_m": size,
        "intersecting_grid_cells": len(cells),
        "occupied_grid_cells": len(occupied),
        "occupied_grid_pct": pct(len(occupied), len(cells)),
    }
    for d in CFG["proximity_distances_m"]:
        buffers = union_all([p.buffer(d, quad_segs=64) for p in points.values()])
        result[f"emo7_area_within_{d}m_pct"] = pct(
            emo.intersection(buffers).area, emo.area
        )
    return result
