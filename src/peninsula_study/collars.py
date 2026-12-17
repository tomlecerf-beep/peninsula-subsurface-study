from collections import defaultdict

from .config import BORES, validate


def reconcile(features, indicators, namespace, sha, crs):
    groups = defaultdict(list)
    for f in features:
        r = f["properties"]
        groups[r["bore"]].append(
            validate(
                "collar",
                {
                    "source_id": BORES,
                    "source_record_id": str(r["id"]),
                    "bore_id": r["bore"],
                    "identifier_namespace": namespace,
                    "geometry": f["geometry"],
                    "source_crs": crs,
                    "recorded_depth_m": r.get("depth"),
                    "depth_reference": r.get("ref", "unknown"),
                    "inclination_deg": r.get("inclination"),
                    "geology_indicator": None,
                    "coordinate_accuracy_m": r.get("accuracy"),
                    "source_sha256": sha,
                    "quality_flags": [],
                },
            )
        )
    valid = {}
    conflicts = []
    duplicates = 0
    for key, rows in groups.items():
        if any(
            dict(r, source_record_id="") != dict(rows[0], source_record_id="")
            for r in rows[1:]
        ):
            conflicts.extend(rows)
        else:
            valid[key] = min(rows, key=lambda r: r["source_record_id"])
            duplicates += len(rows) - 1
    unmatched = 0
    for f in indicators:
        key = f["properties"]["bore"]
        if key in valid:
            valid[key]["geology_indicator"] = True
        else:
            unmatched += 1
    return (valid, conflicts, duplicates, unmatched)
