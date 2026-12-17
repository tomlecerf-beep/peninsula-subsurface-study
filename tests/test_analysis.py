from test_contacts import golden

from peninsula_study.analysis import depths, metrics


def test_metrics():
    groups, _, _ = golden()
    result, _, small = metrics(groups)
    assert small and result["median_contact_depth_m"] == 6
    assert [r["candidate_contacts"] for r in result["sensitivity"]] == [6, 5, 5]
    large = [[dict(r, bore_id=str(i)) for r in groups[0]] for i in range(6)]
    result, events, small = metrics(large)
    assert not small and len(events) == 6 and (result["bores_with_contacts_4_10m"] == 6)
    assert metrics(large[::-1])[:1] == metrics(large)[:1]
    assert depths({})["status"] == "unavailable"
    values = {
        i: {
            "depth_reference": "vertical_bgl",
            "recorded_depth_m": v,
        }
        for i, v in enumerate([None, 2, 3, 4, 10])
    }
    assert depths(values)["shallow_pct"] == 25


def test_zero_and_unsuppressed(fixtures):
    import json

    from peninsula_study.validation import suppress

    groups, _, _ = golden()
    for n in (0, 5):
        s = json.loads((fixtures / "expected/full_summary.json").read_bytes())
        logs = [[dict(r, bore_id=str(i)) for r in groups[0]] for i in range(n)]
        result, _, small = metrics(logs)
        s["contacts"] = result
        for i, r in enumerate(s["localities"]):
            r.update(
                contact_status="available", bores_with_contacts_4_10m=n if i == 0 else 0
            )
        assert suppress(s, small)["contacts"]["candidate_contacts"] == n
