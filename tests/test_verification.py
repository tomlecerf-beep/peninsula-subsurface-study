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
