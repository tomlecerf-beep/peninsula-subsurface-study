import json

import pytest

from peninsula_study.cli import main, trusted
from peninsula_study.config import BORES, CORE, load
from peninsula_study.verification import check_response
from peninsula_study.wfs import page, query


def test_candidates_do_not_approve_coverage():
    mappings = load("field_mappings")
    for source in CORE:
        candidate = mappings[source]
        assert not candidate["verified"] and not candidate["unique_sort_verified"]
        assert candidate["identifier_namespace"] is None
        with pytest.raises(ValueError, match="unverified"):
            query(source, {}, candidate)


@pytest.mark.parametrize("ids", [[2, 1], [1, 1], [None], [True], ["1"]])
def test_bad_sort_keys(ids):
    mapping = load("field_mappings")[BORES]
    layer = {
        "fields": [{"name": "siteid", "type": "xsd:int"}],
        "crs": ["urn:ogc:def:crs:EPSG::7855"],
    }
    rows = [{"properties": {"siteid": v}, "geometry": {"type": "Point"}} for v in ids]
    with pytest.raises(ValueError, match="increasing"):
        check_response(BORES, layer, mapping, rows)


def test_mismatched_crs(fixtures):
    raw = (fixtures / "wfs/sample.gml").read_bytes()
    with pytest.raises(ValueError, match="GML CRS"):
        page(raw, "EPSG:7855")
    raw = json.loads((fixtures / "wfs/page_1.geojson").read_bytes())
    raw["crs"]["properties"]["name"] = "urn:ogc:def:crs:EPSG::7854"
    with pytest.raises(ValueError, match="unverified CRS"):
        page(json.dumps(raw).encode(), "EPSG:7855")


def test_verification_cannot_be_triggered_by_non_owner(monkeypatch, tmp_path):
    for k, v in {
        "GITHUB_ACTOR": "other",
        "GITHUB_REPOSITORY_OWNER": "owner",
        "GITHUB_ACTIONS": "true",
        "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_REF": "refs/heads/main",
        "DEFAULT_BRANCH": "main",
        "GITHUB_REPOSITORY": "owner/peninsula-subsurface-study",
    }.items():
        monkeypatch.setenv(k, v)
    assert not trusted()
    with pytest.raises(ValueError, match="offline fixture required"):
        main(
            1,
            [
                "--work-dir",
                str(tmp_path),
                "--run-id",
                "denied",
                "--live",
                "--mode",
                "verify",
            ],
        )


@pytest.mark.parametrize("suffix", ["a", "0", None, False, " ", "unknown"])
def test_reject_unproven_row_order(suffix):
    from peninsula_study.verification import strict_bore_order

    rows = [{"properties": {"siteid": 1, "feature": v}} for v in ["a", suffix]]
    assert not strict_bore_order(rows, {"sentinels": ["unknown"]})


def test_split_ties_and_repeat_reads():
    from peninsula_study.verification import strict_bore_order
    from peninsula_study.wfs import bore_pages

    # Synthetic regression at the scale of run 5. Split tied pairs across pages.
    rows = [
        {
            "type": "Feature",
            "id": f"row.{i}.{suffix}",
            "properties": {"siteid": i, "feature": suffix},
            "geometry": {"type": "Point", "coordinates": [320000, 5780000]},
        }
        for i in range(1500)
        for suffix in ("ab" if i < 124 else "a")
    ]
    offsets = []

    def get(p):
        if "resultType" in p:
            return b'<FeatureCollection numberMatched="1624"/>'
        start = p["startIndex"]
        offsets.append(start)
        return json.dumps(
            {
                "type": "FeatureCollection",
                "features": rows[start : start + 31],
                "crs": {"properties": {"name": "EPSG:7855"}},
            }
        ).encode()

    params = {"srsName": "EPSG:7855"}
    result = bore_pages(get, params)
    assert offsets == list(range(0, 1624, 31)) * 2
    assert strict_bore_order(result, None)
    assert len({r["properties"]["siteid"] for r in result}) == 1500
    offsets.clear()

    def drift(p):
        if offsets and p.get("startIndex") == 0:
            rows[0]["geometry"]["coordinates"][0] += 1
        return get(p)

    with pytest.raises(ValueError, match="changed bore rows"):
        bore_pages(drift, params)
    rows[31]["id"] = rows[30]["id"]
    with pytest.raises(ValueError, match="duplicate ID"):
        bore_pages(get, params)
