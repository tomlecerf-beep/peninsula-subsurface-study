from pyproj import Transformer
from shapely import make_valid, transform, union_all
from shapely.geometry import box, shape

from .config import CFG, MANIFEST
from .errors import require


def project(feature, crs, audit):
    require(crs, "missing CRS")
    op = Transformer.from_crs(
        crs, CFG["analysis_crs"], always_xy=True, allow_ballpark=False
    )
    g = transform(shape(feature["geometry"]), op.transform, interleaved=False)
    audit.add(
        f"{op.description} accuracy {op.accuracy} m"
        + (" (unknown)" if op.accuracy < 0 else "")
    )
    require(not g.is_empty, "empty geometry")
    return g


def polygons(features, crs, audit, repairs):
    for f in features:
        g = project(f, crs, audit)
        if not g.is_valid:
            repairs.append(f)
            g = make_valid(g)
        require(
            g.is_valid and g.geom_type in ("Polygon", "MultiPolygon") and (g.area > 0),
            "incomplete polygon",
        )
        yield (f["properties"], g)


def municipality(lga):
    shire = union_all(
        [g for r, g in lga if r["name"].casefold() == CFG["municipality"].casefold()]
    )
    require(shire.area > 0, "missing Shire")
    b = MANIFEST["study_bbox_epsg4326"]
    extent = transform(
        shire,
        Transformer.from_crs(7855, 4326, always_xy=True).transform,
        interleaved=False,
    )
    return (
        shire,
        extent.bounds,
        box(b["min_lon"], b["min_lat"], b["max_lon"], b["max_lat"]).covers(extent),
    )


def regions(lga, overlays, localities, *, scheme=CFG["municipality"]):
    shire, bounds, covered = municipality(lga)
    require(
        covered,
        f"expand bbox to {bounds}",
    )
    emo = union_all(
        [g for r, g in overlays if r["code"] == "EMO7" and r["scheme"] == scheme]
    ).intersection(shire)
    require(emo.area > 0, "missing EMO7")
    areas = {}
    for r, g in localities:
        part = g.intersection(emo)
        if part.area > 0:
            key = str(r["id"])
            require(key not in areas, "duplicate locality")
            areas[key] = (r["name"], part)
    require(areas, "missing localities")
    return (shire, emo, areas)


def assign(points, emo, areas):
    inside = {k for k, g in points.items() if emo.covers(g)}
    boundary = {k for k in inside if emo.boundary.covers(points[k])}
    assigned: dict[str, set] = {a: set() for a in areas}
    for k in inside:
        matches = [a for a, (_, g) in areas.items() if g.covers(points[k])]
        if len(matches) == 1:
            assigned[matches[0]].add(k)
    return (inside, boundary, assigned)
