import json
from collections import Counter
from statistics import median

import pandas as pd

from .config import CFG, ROOT, RULES
from .contacts import candidates
from .coverage import pct, spatial
from .errors import require
from .intervals import logs


def unavailable(key):
    props = json.loads(
        (ROOT / "schemas/peninsula_borehole_summary.schema.json").read_bytes()
    )["properties"][key]["properties"]
    return {
        k: "unavailable"
        if k == "status"
        else []
        if k == "sensitivity"
        else dict.fromkeys(field["properties"])
        if "properties" in field
        else None
        for k, field in props.items()
    }


def depths(collars):
    values = [
        r["recorded_depth_m"]
        for r in collars.values()
        if r["recorded_depth_m"] is not None and r["depth_reference"] == "vertical_bgl"
    ]
    if not values:
        return unavailable("depths")
    n = len(values)
    shallow = sum(d < 3 for d in values)
    return {
        "status": "available" if n == len(collars) else "partial",
        "known_depth_bores": n,
        "unknown_depth_bores": len(collars) - n,
        "below_3m": shallow,
        "from_3_to_below_4m": sum(3 <= d < 4 for d in values),
        "from_4_to_below_10m": sum(4 <= d < 10 for d in values),
        "at_least_10m": sum(d >= 10 for d in values),
        "shallow_pct": pct(shallow, n),
        "median_recorded_depth_m": median(values),
    }


def metrics(groups):
    sensitivity = []
    private = []
    small = False
    result = {}
    for m in CFG["sensitivity_thickness_m"]:
        eligible, events = candidates(groups, m)
        keep = [e for e in events if e["primary_eligible"]]
        ds = [e["contact_depth_m"] for e in keep]
        ids = {e["bore_id"] for e in keep}
        band = {e["bore_id"] for e in keep if e["within_target_band"]}
        small |= any(
            0 < len(s) < 5
            for s in (
                ids,
                band,
                ids - band,
                {e["bore_id"] for e in keep if e["contact_depth_m"] < 4},
                {e["bore_id"] for e in keep if e["contact_depth_m"] > 10},
            )
        )
        counts = {
            "candidate_contacts": len(ds),
            "bores_with_contacts": len(ids),
            "contacts_4_10m": sum(4 <= d <= 10 for d in ds),
        }
        sensitivity.append(dict(minimum_thickness_m=m, **counts))
        if m == CFG["minimum_interval_thickness_m"]:
            private = events
            quantiles = (
                pd.Series(ds, dtype=float).quantile([0.25, 0.5, 0.75]).tolist()
                if ds
                else [None] * 3
            )
            result = dict(
                status="available",
                eligible_bores=len(eligible),
                **counts,
                bores_with_contacts_4_10m=len(band),
                median_contact_depth_m=quantiles[1],
                q25_contact_depth_m=quantiles[0],
                q75_contact_depth_m=quantiles[2],
                depth_distribution={
                    "below_4m": sum(d < 4 for d in ds),
                    "from_4_through_10m": counts["contacts_4_10m"],
                    "above_10m": sum(d > 10 for d in ds),
                },
                sensitivity=sensitivity,
            )
    return (result, private, small)


def analyse(full, regions, points, collars, rows, quality):
    from .geometry import assign

    shire, emo, areas = regions
    inside, boundary, assigned = assign(points, emo, areas)
    return aggregate(
        full,
        collars,
        rows,
        quality,
        shire.area / 1000000.0,
        emo.area / 1000000.0,
        {k: (name, g.area / 1000000.0) for k, (name, g) in areas.items()},
        inside,
        boundary,
        assigned,
        len({g.wkb for g in points.values()}),
        spatial(emo, points, inside),
    )


def aggregate(
    full,
    collars,
    rows,
    quality,
    shire_km2,
    a,
    areas,
    inside,
    boundary,
    assigned,
    locations,
    coverage,
):
    points = collars
    indicators = {k for k in points if collars[k]["geology_indicator"]}
    groups, sets, duplicates = logs(rows, collars)
    valid = [r for g in groups for r in g]
    require(not full or valid, "no valid intervals")

    def count(keys, name):
        return len(keys & sets[name]) if full else None

    def group(keys, area):
        n = count(keys, "interval")
        return {
            "collars_per_km2": len(keys) / area,
            "bores_with_intervals": n,
            "interval_bores_per_km2": n / area if full else None,
            "continuous_band_bores": count(keys, "continuous"),
            "classified_band_bores": count(keys, "classified"),
        }

    n = len(points)
    evidence = {
        "unique_collars": n,
        "unique_collar_locations": locations,
        "geological_record_indicators": len(indicators),
        "bores_with_intervals": count(points.keys(), "interval"),
        "bores_with_continuous_4_10m": count(points.keys(), "continuous"),
        "bores_with_classified_4_10m": count(points.keys(), "classified"),
    }
    stats = group(inside, a)
    emo7 = dict(
        **stats,
        collars_inside=len(inside),
        collars_outside=n - len(inside),
        collars_on_boundary=len(boundary),
        inside_pct=pct(len(inside), n),
        continuous_band_pct=pct(stats["continuous_band_bores"], len(inside))
        if full
        else None,
        classified_band_pct=pct(stats["classified_band_bores"], len(inside))
        if full
        else None,
        unassigned_locality_collars=len(inside) - sum(map(len, assigned.values())),
    )
    classes = unavailable("classifications")
    contacts = unavailable("contacts")
    events: list[dict] = []
    small = False
    if full:
        freq = Counter(r["permeability_class"] for r in valid)
        total = len(valid)
        unknown = freq["unknown"]
        classes = {
            "status": "available",
            "valid_intervals": total,
            "classified_intervals": total - unknown,
            "unknown_intervals": unknown,
            "classified_pct": pct(total - unknown, total),
            "unknown_pct": pct(unknown, total),
            "by_class": {k: freq[k] for k in RULES["classes"]},
        }
        contacts, events, small = metrics(groups)
    band = {e["bore_id"] for e in events if e["within_target_band"]}
    localities = []
    for key, (name, area) in sorted(areas.items()):
        ids = assigned[key]
        localities.append(
            dict(
                locality_id=key,
                name=name,
                emo7_area_km2=area,
                collars=len(ids),
                geological_record_indicators=len(ids & indicators),
                **group(ids, area),
                contact_status=contacts["status"],
                bores_with_contacts_4_10m=len(ids & band) if full else None,
            )
        )
    quality.update(
        missing_description_intervals=sum(not r["normalised_description"] for r in rows)
        if full
        else None,
        duplicate_intervals=duplicates if full else None,
        bores_with_interval_gaps=len(sets["gap"]) if full else None,
        bores_with_interval_overlaps=len(sets["overlap"]) if full else None,
        bores_with_unknown_depth_reference=len(sets["unknown"]) if full else None,
    )
    return (
        {
            "region": {
                "name": "Mornington Peninsula Shire",
                "analysis_crs": "EPSG:7855",
                "area_km2": shire_km2,
                "emo7_area_km2": a,
            },
            "evidence": evidence,
            "emo7": emo7,
            "depths": depths(collars),
            "classifications": classes,
            "contacts": contacts,
            "spatial_coverage": coverage,
            "quality": quality,
            "localities": localities,
        },
        events,
        small,
    )
