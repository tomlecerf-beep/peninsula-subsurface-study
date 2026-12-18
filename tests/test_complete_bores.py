import json

import pytest

from peninsula_study.wfs import MAX_COMPLETE_BORES, complete_bores

PARAMS = {"srsName": "EPSG:7855", "CQL_FILTER": "synthetic extent"}


def record(i, site):
    return {
        "type": "Feature",
        "id": f"private.{i}",
        "properties": {"siteid": site},
        "geometry": {"type": "Point", "coordinates": [320000, 5780000]},
    }


def responder(*responses):
    queue = iter(responses)

    def get(params):
        assert params["sortBy"] == "siteid A"
        assert params["CQL_FILTER"] == "synthetic extent"
        item = next(queue)
        if "resultType" in params:
            return f'<FeatureCollection numberMatched="{item}"/>'.encode()
        assert params["startIndex"] == 0
        assert params["count"] <= MAX_COMPLETE_BORES
        return json.dumps(
            {
                "type": "FeatureCollection",
                "features": item,
                "crs": {"properties": {"name": "EPSG:7855"}},
            }
        ).encode()

    return get


def test_complete_identity_and_reconciliation():
    from peninsula_study.collars import reconcile

    rows = [record(i, i) for i in range(1500)]
    for i in reversed(range(124)):
        rows.insert(i, record(1500 + i, i))
    repeat = sorted(rows, key=lambda f: (f["properties"]["siteid"], f["id"]))
    result = complete_bores(
        responder(1624, rows, 1624, 1624, repeat, 1624), PARAMS, None
    )
    assert result == repeat and result != rows
    assert len({f["id"] for f in result}) == 1624
    for f in result:
        f["properties"] = {"id": f["id"], "bore": str(f["properties"]["siteid"])}
    kept, bad, duplicates, unmatched = reconcile(
        result, [], "test", "0" * 64, "EPSG:7855"
    )
    assert len(kept) == 1500 and duplicates == 124 and not bad and not unmatched


@pytest.mark.parametrize(
    "responses,message",
    [
        ([0], "response limit"),
        ([MAX_COMPLETE_BORES + 1], "response limit"),
        ([2, [record(1, 1)]], "incomplete BORES response"),
        ([1, [record(1, 1)], 2], "changed count"),
        ([1, [record(0, 1)], 1], "invalid BORES identity"),
        ([1, [record(1, True)], 1], "invalid BORES identity"),
        ([2, [record(1, 2), record(2, 1)], 2], "invalid BORES identity"),
        ([1, [record(1, 1)], 1, 1, [record(2, 1)], 1], "changed bore IDs"),
        ([1, [record(1, 1)], 1, 1, [record(1, 2)], 1], "changed bore rows"),
    ],
)
def test_complete_only_no_paging_fallback(responses, message):
    with pytest.raises(ValueError, match=message):
        complete_bores(responder(*responses), PARAMS, {"sentinels": ["private.0"]})


@pytest.mark.parametrize("field", ["numberReturned", "numberMatched", "totalFeatures"])
def test_count_metadata_must_agree(field):
    get = responder(1, [record(1, 1)])

    def inconsistent(params):
        raw = get(params)
        if "resultType" in params:
            return raw
        return json.dumps({**json.loads(raw), field: 2}).encode()

    with pytest.raises(ValueError, match="incomplete BORES response"):
        complete_bores(inconsistent, PARAMS, None)


def test_identity_review_requires_verification_evidence():
    from jsonschema import ValidationError

    from peninsula_study.config import BORES, load, validate

    mapping = load("field_mappings")
    assert mapping[BORES]["complete_response_review"] is None
    mapping[BORES]["complete_response_review"] = {
        "definition": "Synthetic row identifier",
        "unit": "identifier",
        "sentinels": [],
        "documentation": "https://example.vic.gov.au/synthetic",
        "reviewed_on": "2026-01-01",
    }
    with pytest.raises(ValidationError, match="not valid"):
        validate("field_mappings", mapping)
