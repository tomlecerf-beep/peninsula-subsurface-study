from test_contacts import golden

from peninsula_study.contacts import candidates
from peninsula_study.intervals import adjacent, logs


def test_tolerance():
    a, b = golden()[0][0]
    for top, expected in [(6, True), (6.01, True), (6.011, False), (5.999, False)]:
        assert (
            adjacent(
                a,
                dict(b, from_m=top, quality_flags=["verified_rounding"]),
            )
            == expected
        )
    assert not adjacent(a, dict(b, from_m=6.001))
    for length in [0.499, 0.5]:
        assert bool(candidates([[dict(a, from_m=6 - length), b]])[1]) == (length == 0.5)
    for ref in ("downhole", "unknown"):
        rows = [dict(r, depth_reference=ref) for r in (b, a, a)]
        groups, sets, n = logs(rows, {"B001": {"recorded_depth_m": 12}})
        assert n == 1 and (not sets["continuous"]) and (not candidates(groups)[0])
        assert candidates(groups)[1][0]["within_target_band"] is None


def test_multiple_contacts_and_competing_logs():
    a, b = golden()[0][0]
    rows = [
        dict(
            r,
            from_m=2 * i,
            to_m=2 * i + 2,
            source_record_id=str(i),
        )
        for i, r in enumerate([a, b, a, b])
    ]
    collars = {"B001": {"recorded_depth_m": 8}}
    eligible, events = candidates(logs(rows, collars)[0])
    assert len(eligible) == 1 and len(events) == 2
    split = [a, dict(b, log_id="other")]
    assert not candidates(logs(split, collars)[0])[1]


def test_rounding_and_inconsistent_reference():
    a, b = golden()[0][0]
    lower = dict(b, from_m=6.01, quality_flags=["verified_rounding"])
    _, events = candidates([[a, lower]])
    assert events[0]["contact_depth_m"] == 6
    assert "rounding_adjusted" in lower["quality_flags"]
    groups, sets, _ = logs(
        [a, dict(b, depth_reference="downhole")], {"B001": {"recorded_depth_m": 12}}
    )
    assert not groups and not sets["continuous"]
