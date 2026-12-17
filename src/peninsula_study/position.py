"""Aggregate evidence by recorded position and reviewed horizontal accuracy."""

from collections import Counter

from .errors import require
from .intervals import logs

BANDS = ("up_to_25m", "over_25_to_100m", "over_100_to_300m", "over_300m")


def band(radius):
    if radius is None:
        return "unknown"
    return BANDS[sum(radius > limit for limit in (25, 100, 300))]


def relation(point, radius, emo):
    """Exact closed-disc test, including holes and exterior tangencies."""
    if radius is None:
        return "unknown"
    if emo.covers(point):
        return "inside" if emo.boundary.distance(point) >= radius else "crossing"
    return "outside" if emo.distance(point) > radius else "crossing"


def sensitivity(emo, points, collars, rows, full, reviews):
    accuracy = reviews["locn_acc"] is not None
    lithology = reviews["litho_no"] is not None
    _, sets, _ = logs(rows, collars)
    accessible = {r["bore_id"] for r in rows}
    radii = {
        k: c["coordinate_accuracy_m"] if accuracy else None for k, c in collars.items()
    }

    def evidence(ids):
        counts = [
            collars[k]["lithology_count"]
            for k in ids
            if lithology and collars[k]["lithology_count"] is not None
        ]
        return {
            "collars": len(ids),
            "unique_locations": len({points[k].wkb for k in ids}),
            "known_lithology_count": len(counts),
            "positive_lithology_count": sum(c > 0 for c in counts) if counts else None,
            "accessible_intervals": len(ids & accessible) if full else None,
            "continuous_4_10m": len(ids & sets["continuous"]) if full else None,
            "classified_4_10m": len(ids & sets["classified"]) if full else None,
        }

    def groups(ids):
        result = {"all": evidence(ids)}
        for label in (*BANDS, "unknown"):
            result[label] = (
                evidence({k for k in ids if band(radii[k]) == label})
                if accuracy or label == "unknown"
                else None
            )
        return result

    states = Counter(relation(p, radii[k], emo) for k, p in points.items())
    return {
        "accuracy_verified": accuracy,
        "lithology_count_verified": lithology,
        "shire": groups(set(points)),
        "emo7": groups({k for k, p in points.items() if emo.covers(p)}),
        "boundary": {
            k: states[k] if accuracy or k == "unknown" else None
            for k in ("inside", "crossing", "outside", "unknown")
        },
    }


def check_position(data, summary, reviews):
    accuracy = data["accuracy_verified"]
    require(
        accuracy == (reviews["locn_acc"] is not None)
        and data["lithology_count_verified"] == (reviews["litho_no"] is not None),
        "unreviewed evidence",
    )
    full = summary["release_status"] == "full"
    total = summary["evidence"]["unique_collars"]
    inside = summary["emo7"]["collars_inside"]
    for group, n in ((data["shire"], total), (data["emo7"], inside)):
        require(
            group["all"]["collars"] == n and group["unknown"] is not None,
            "collar population",
        )
        require(
            all((group[k] is not None) == accuracy for k in BANDS), "unverified bands"
        )
        parts = [row for key, row in group.items() if key != "all" and row is not None]
        for row in [group["all"], *parts]:
            known = row["known_lithology_count"]
            positive = row["positive_lithology_count"]
            require(
                max(known, row["unique_locations"]) <= row["collars"]
                and (not known or data["lithology_count_verified"]),
                "invalid denominator",
            )
            require(positive <= known if known else positive is None, "positive count")
            a, b, c = (
                row["accessible_intervals"],
                row["continuous_4_10m"],
                row["classified_4_10m"],
            )
            require(
                c <= b <= a <= row["collars"] if full else a is b is c is None,
                "interval evidence",
            )
        for field, value in group["all"].items():
            if field != "unique_locations":
                require(
                    sum(row[field] or 0 for row in parts) == (value or 0),
                    "evidence totals",
                )
    boundary = data["boundary"]
    require(
        boundary["unknown"] == data["shire"]["unknown"]["collars"]
        and all(
            (boundary[k] is not None) == accuracy
            for k in ("inside", "crossing", "outside")
        ),
        "boundary availability",
    )
    require(
        sum(v or 0 for v in boundary.values()) == total
        and (boundary["inside"] or 0) <= inside
        and (boundary["outside"] or 0) <= total - inside,
        "boundary totals",
    )
