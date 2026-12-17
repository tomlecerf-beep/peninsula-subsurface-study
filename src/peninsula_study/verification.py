"""Owner-only WFS diagnostics. Nothing here grants approval for coverage."""

import re
from collections import Counter
from itertools import pairwise

from .config import BORES, CFG, CORE, GEO, LGA, LOCAL, OVERLAY, validate
from .errors import require
from .geometry import municipality, polygons


def check_response(source, layer, mapping, features):
    """Enforce the observed integer-key and geometry contract on every fetch."""
    key = mapping["fields"]["id"]
    types = {f["name"]: f["type"].split(":")[-1] for f in layer["fields"]}
    require(types[key] == "int", f"{source}: unexpected sort key type")
    require(
        mapping["crs"] == CFG["analysis_crs"]
        and "urn:ogc:def:crs:EPSG::7855" in layer["crs"],
        f"{source}: projected CRS unavailable",
    )
    expected = {"Point"} if source in (BORES, GEO) else {"Polygon", "MultiPolygon"}
    require(
        all(f["geometry"]["type"] in expected for f in features),
        f"{source}: geometry mismatch",
    )
    ids = [f["properties"][key] for f in features]
    require(
        all(type(i) is int for i in ids) and all(a < b for a, b in pairwise(ids)),
        f"{source}: expected strictly increasing integer keys",
    )


def report_checks(records, mappings, rejected_codes):
    audit: set[str] = set()
    repairs: list[dict] = []

    def surfaces(source):
        return polygons(records[source], mappings[source]["crs"], audit, repairs)

    shire, _, covered = municipality(surfaces(LGA))
    schemes: Counter[str] = Counter()
    for row, area in surfaces(OVERLAY):
        if row["code"] == "EMO7" and area.intersection(shire).area > 0:
            code = row["scheme"]
            require(
                isinstance(code, str) and re.fullmatch("[A-Za-z0-9_-]{1,24}", code),
                "invalid planning code",
            )
            schemes[code] += 1
    localities = sum(area.intersection(shire).area > 0 for _, area in surfaces(LOCAL))

    def sites(source):
        return {
            f["properties"]["bore"]: f["geometry"]["coordinates"]
            for f in records[source]
        }

    bores, geology = sites(BORES), sites(GEO)
    common = bores.keys() & geology.keys()
    require(
        len(bores) == len(records[BORES]) and len(geology) == len(records[GEO]),
        "ambiguous site keys",
    )
    return validate(
        "mapping_verification",
        {
            "coverage_authorised": False,
            "analysis_crs": CFG["analysis_crs"],
            "layers": [
                {
                    "source": k,
                    "sort_field": mappings[k]["fields"]["id"],
                    "records": len(records[k]),
                    "order_observed": len(records[k]) > 1,
                }
                for k in sorted(CORE)
            ],
            "municipality": CFG["municipality"],
            "bbox_covers_municipality": covered,
            "localities_intersecting_shire": localities,
            "geometry_repairs": len(repairs),
            "unexpected_overlay_codes_discarded": rejected_codes,
            "emo7_schemes_in_shire": [
                {"code": key, "polygons": value}
                for key, value in sorted(schemes.items())
            ],
            "matched_site_keys": len(common),
            "unmatched_geology_keys": len(geology) - len(common),
            "position_disagreements": sum(bores[k] != geology[k] for k in common),
            "depth_values_present": sum(
                f["properties"]["depth"] is not None for f in records[BORES]
            ),
            "accuracy_values_present": sum(
                f["properties"]["accuracy"] is not None for f in records[BORES]
            ),
            "depth_and_accuracy_units_verified": False,
        },
    )
