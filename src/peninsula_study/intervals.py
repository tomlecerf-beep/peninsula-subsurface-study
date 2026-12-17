import itertools
from collections import defaultdict
from decimal import Decimal

from .config import CFG


def delta(a, b):
    return Decimal(str(b["from_m"])) - Decimal(str(a["to_m"]))


def adjacent(a, b):
    gap = delta(a, b)
    return gap == 0 or (
        0 < gap <= Decimal(str(CFG["depth_tolerance_m"]))
        and "verified_rounding" in b["quality_flags"]
    )


def logs(rows, collars):
    groups = defaultdict(list)
    sets: dict[str, set] = {
        k: set()
        for k in ["interval", "continuous", "classified", "gap", "overlap", "unknown"]
    }
    seen = set()
    duplicate = 0
    for r in rows:
        key = tuple(
            r[k]
            for k in [
                "bore_id",
                "log_id",
                "from_m",
                "to_m",
                "raw_description",
                "depth_reference",
            ]
        )
        if key in seen:
            duplicate += 1
            continue
        seen.add(key)
        groups[key[:2]].append(r)
    valid = []
    for (bore, _), log in sorted(groups.items()):
        log.sort(key=lambda x: (x["from_m"], x["to_m"]))
        pairs = list(itertools.pairwise(log))
        end = collars[bore]["recorded_depth_m"]
        if (
            log[0]["from_m"]
            or any((delta(a, b) > 0 for a, b in pairs))
            or (end and end > log[-1]["to_m"])
        ):
            sets["gap"].add(bore)
        if any((delta(a, b) < 0 for a, b in pairs)):
            sets["overlap"].add(bore)
            continue
        refs = {r["depth_reference"] for r in log}
        if "unknown" in refs:
            sets["unknown"].add(bore)
        if len(refs) > 1:
            continue
        valid.append(log)
        sets["interval"].add(bore)
        band = [r for r in log if r["to_m"] > 4 and r["from_m"] < 10]
        if (
            refs == {"vertical_bgl"}
            and band
            and (band[0]["from_m"] <= 4)
            and (band[-1]["to_m"] >= 10)
            and all((delta(a, b) == 0 for a, b in itertools.pairwise(band)))
        ):
            sets["continuous"].add(bore)
            if all(r["permeability_class"] != "unknown" for r in band):
                sets["classified"].add(bore)
    return (valid, sets, duplicate)
