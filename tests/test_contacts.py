import csv
from pathlib import Path
from statistics import median

from peninsula_study.adapters import intervals
from peninsula_study.contacts import candidates
from peninsula_study.intervals import logs
from peninsula_study.lithology import classify


def golden():
    with (Path(__file__).parent / "fixtures/research/golden_intervals.csv").open() as f:
        rows = list(csv.DictReader(f))
    collars = {
        r["bore"]: {
            "identifier_namespace": "synthetic",
            "recorded_depth_m": float(r["bottom"]),
        }
        for r in rows
    }
    valid, invalid, unmatched = intervals(
        rows, collars, "synthetic", "synthetic", "0" * 64
    )
    assert not invalid and (not unmatched) and (len(collars) == 12)
    assert sum(c["recorded_depth_m"] < 3 for c in collars.values()) == 1
    return logs(classify(valid), collars)


def test_golden():
    groups, sets, dup = golden()
    assert not dup and sets["overlap"] == {"B012"} and (sets["gap"] == {"B004"})
    for m in [0.25, 0.5, 1]:
        _, events = candidates(groups, m)
        depths = sorted(e["contact_depth_m"] for e in events)
        assert depths == ([0.3] if m == 0.25 else []) + [3, 4, 6, 7, 10]
        assert sum(e["within_target_band"] for e in events) == 4
        if m == 0.5:
            assert median(depths) == 6
