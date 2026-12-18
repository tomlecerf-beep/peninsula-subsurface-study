import json

import pytest

from peninsula_study.cli import main, trusted
from peninsula_study.config import BORES, CORE, LGA, LOCAL, load
from peninsula_study.verification import check_response
from peninsula_study.wfs import page, query


def test_candidates_do_not_approve_coverage():
    mappings = load("field_mappings")
    for source in CORE:
        candidate = mappings[source]
        approved = source in (LGA, LOCAL)
        assert (
            candidate["verified"] is approved
            and candidate["unique_sort_verified"] is approved
        )
        assert candidate["identifier_namespace"] is None
        if approved:
            assert candidate["polygon_review"]["unit"] == "identifier"
            continue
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


def test_identifier_diagnostics_are_aggregate_and_count_nonadjacent_collisions():
    from peninsula_study.verification import parish_candidate, strict_bore_order

    rows = [
        {
            "properties": {
                "siteid": 5,
                "feature": v,
                "parishno": "secret",
                "parishhole": i,
            }
        }
        for i, v in enumerate(["b", "a", "b", None, True, " ", "S", "missing"])
    ]
    del rows[-1]["properties"]["feature"]
    rows[1]["properties"]["parishhole"] = 0
    rows[2]["properties"]["parishno"] = " "
    rows[3]["properties"]["parishhole"] = False
    d = {}
    assert not strict_bore_order(rows, {"sentinels": ["S"]}, diagnostics=d)
    assert d == {
        "feature_issues": {
            "missing": 1,
            "null": 1,
            "non_string": 1,
            "blank": 1,
            "sentinel": 1,
        },
        "distinct_feature_values": 2,
        "duplicate_pair_excess": 1,
        "descending_pairs": 1,
        "repeated_sites": 1,
    }
    assert parish_candidate(rows) == {"unusable_rows": 2, "duplicate_triple_excess": 1}
    assert not strict_bore_order([], None)


@pytest.mark.parametrize(
    "drift,reason",
    [
        (["b", "a"], "reordered bore IDs"),
        (["a", "c"], "changed bore IDs"),
        (["a", "a"], "duplicate ID"),
        (["a", None], "duplicate ID"),
    ],
)
def test_changed_paging_identity(drift, reason):
    from peninsula_study.wfs import bore_pages

    sizes = []

    def get(p):
        if "resultType" in p:
            return b'<FeatureCollection numberMatched="2"/>'
        start = p["startIndex"]
        ids = drift if sizes else ["a", "b"]
        sizes.append(p["count"])
        return json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "id": key,
                        "properties": {"siteid": 1},
                        "geometry": {"type": "Point", "coordinates": [320000, 5780000]},
                    }
                    for key in ids[start : start + p["count"]]
                ],
                "crs": {"properties": {"name": "EPSG:7855"}},
            }
        ).encode()

    with pytest.raises(ValueError, match=reason):
        bore_pages(get, {"srsName": "EPSG:7855"}, probe={})
    assert sizes == [500, 1, 1]


def test_probe_aims_at_tied_site_in_later_page():
    from peninsula_study.wfs import probe_size

    rows = [{"properties": {"siteid": i}} for i in range(1000)]
    rows[974] = rows[973]
    assert probe_size(rows, 500) == 487
    assert probe_size([], 0) == 1
    assert probe_size(rows[:1], 1) == 1
