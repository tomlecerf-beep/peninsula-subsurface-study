"""Owner-only WFS diagnostics. Nothing here grants approval for coverage."""

import re
from collections import Counter, defaultdict
from itertools import pairwise

from .config import BORES, CFG, CORE, GEO, LGA, LOCAL, OVERLAY, validate
from .errors import require
from .geometry import municipality, polygons, regions
from .wfs import sort_fields


def check_response(source, layer, mapping, features, *, allow_site_ties=False):
    """Enforce the observed integer-key and geometry contract on every fetch."""
    key = sort_fields(mapping["fields"])[0]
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
        all(type(i) is int for i in ids)
        and all(a <= b if allow_site_ties else a < b for a, b in pairwise(ids)),
        f"{source}: expected strictly increasing integer keys",
    )


def strict_bore_order(features, review, *, diagnostics=None):
    """Count invalid values separately from collisions and ordering failures."""
    counts = dict.fromkeys(["missing", "null", "non_string", "blank", "sentinel"], 0)
    keys = []
    for f in features:
        props = f["properties"]
        value = props.get("feature")
        if "feature" not in props:
            counts["missing"] += 1
        elif value is None:
            counts["null"] += 1
        elif not isinstance(value, str):
            counts["non_string"] += 1
        elif not value.strip():
            counts["blank"] += 1
        elif review and value in review["sentinels"]:
            counts["sentinel"] += 1
        else:
            keys.append((props["siteid"], value))
    duplicates = len(keys) - len(set(keys))
    descents = sum(a > b for a, b in pairwise(keys))
    if diagnostics is not None:
        sites = Counter(f["properties"]["siteid"] for f in features)
        diagnostics.update(
            feature_issues=counts,
            repeated_sites=sum(n > 1 for n in sites.values()),
            distinct_feature_values=len({v for _, v in keys}),
            duplicate_pair_excess=duplicates,
            descending_pairs=descents,
        )
    return bool(keys) and not (sum(counts.values()) or duplicates or descents)


def parish_candidate(features):
    """Profile raw candidate collisions only. No join or sentinel inference."""
    keys = []
    for f in features:
        props = f["properties"]
        parish, hole = props.get("parishno"), props.get("parishhole")
        if isinstance(parish, str) and parish.strip() and type(hole) is int:
            keys.append((props["siteid"], parish, hole))
    return {
        "unusable_rows": len(features) - len(keys),
        "duplicate_triple_excess": len(keys) - len(set(keys)),
    }


def report_checks(records, mappings, rejected_codes, strict, diagnostics):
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
        groups: dict[str, set] = defaultdict(set)
        for f in records[source]:
            groups[f["properties"]["bore"]].add(tuple(f["geometry"]["coordinates"]))
        return groups

    bores, geology = sites(BORES), sites(GEO)
    common = bores.keys() & geology.keys()
    bore_rows = [f["properties"] for f in records[BORES]]
    return validate(
        "mapping_verification",
        {
            "coverage_authorised": False,
            "identifier_diagnostics": diagnostics,
            "bores_siteid_feature_strict_order": strict[BORES],
            "boresg_siteid_feature_strict_order": strict[GEO],
            "bore_repeat_reads_match": True,
            "bores_complete_response_matches": True,
            "boresg_siteid_unique": bool(geology) and len(geology) == len(records[GEO]),
            "analysis_crs": CFG["analysis_crs"],
            "layers": [
                {
                    "source": k,
                    "sort_field": sort_fields(mappings[k]["fields"])[0],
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
            "candidate_types_checked": True,
            "bores_unique_sites": len(bores),
            "boresg_unique_sites": len(geology),
            "bores_extra_rows": len(bore_rows) - len(bores),
            "boresg_extra_rows": len(records[GEO]) - len(geology),
            "bores_ambiguous_positions": sum(len(v) > 1 for v in bores.values()),
            "raw_positive_litho_no_sites": len(
                {
                    r["bore"]
                    for r in bore_rows
                    if r["lithology_count"] is not None and r["lithology_count"] > 0
                }
            ),
            "raw_accuracy_100_or_300_sites": len(
                {r["bore"] for r in bore_rows if r["accuracy"] in (100, 300)}
            ),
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


def planning_report(records, mappings, rejected_codes):
    """Validate only Vicmap polygons. Never expose identifiers or geometries."""
    require(not rejected_codes, "invalid planning codes")
    require(len(records[OVERLAY]) > 1, "invalid planning extent")
    audit: set[str] = set()
    repairs: list[dict] = []
    lga, overlays, localities = [
        list(polygons(records[key], mappings[key]["crs"], audit, repairs))
        for key in (LGA, OVERLAY, LOCAL)
    ]
    shire, _, covered = municipality(lga)
    require(covered, "invalid planning extent")
    schemes = {
        row["scheme"]
        for row, shape in overlays
        if row["code"] == "EMO7" and shape.intersection(shire).area > 0
    }
    require(schemes == {"EMO"}, "invalid planning codes")
    _, _, areas = regions(lga, overlays, localities, scheme="EMO")
    return validate(
        "planning_verification",
        {
            "coverage_authorised": False,
            "analysis_crs": CFG["analysis_crs"],
            "sort_field": mappings[OVERLAY]["fields"]["id"],
            "ordered_reads_match": True,
            "page_breaks_changed": True,
            "scheme": mappings[OVERLAY]["scheme_value"],
            "overlay": "EMO7",
            "bbox_covers_municipality": covered,
            "planning_rows": len(overlays),
            "localities_intersecting_emo7": len(areas),
            "geometry_repairs": len(repairs),
        },
    )
