from decimal import Decimal
from itertools import pairwise

from .config import CFG, validate
from .intervals import adjacent, delta


def candidates(groups, minimum=0.5):
    eligible = set()
    events = []
    for log in groups:
        for a, b in pairwise(log):
            thickness = [
                Decimal(str(r["to_m"])) - Decimal(str(r["from_m"])) for r in (a, b)
            ]
            if (
                not adjacent(a, b)
                or min(thickness) < Decimal(str(minimum))
                or "excluded"
                in (
                    a["direction"],
                    b["direction"],
                )
            ):
                continue
            vertical = a["depth_reference"] == "vertical_bgl"
            if vertical:
                eligible.add(a["bore_id"])
            if (a["direction"], b["direction"]) != ("upper", "lower"):
                continue
            if delta(a, b) and "rounding_adjusted" not in b["quality_flags"]:
                b["quality_flags"].append("rounding_adjusted")
            d = a["to_m"]
            events.append(
                validate(
                    "contact",
                    {
                        "bore_id": a["bore_id"],
                        "log_id": a["log_id"],
                        "upper_interval_id": a["source_record_id"],
                        "lower_interval_id": b["source_record_id"],
                        "contact_depth_m": d,
                        "upper_thickness_m": float(thickness[0]),
                        "lower_thickness_m": float(thickness[1]),
                        "depth_reference": a["depth_reference"],
                        "within_target_band": 4 <= d <= 10 if vertical else None,
                        "primary_eligible": vertical,
                        "exclusion_reasons": []
                        if vertical
                        else ["non_vertical_reference"],
                        "methodology_version": CFG["methodology_version"],
                        "rules_version": a["rules_version"],
                    },
                )
            )
    return (eligible, events)
