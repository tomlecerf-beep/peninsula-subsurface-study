import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from peninsula_study.publication import FILES, promote

ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize("mode", ["coverage", "full"])
def test_pipeline(mode, fixtures, tmp_path, offline_env):
    def run(folder, extra):
        for script in sorted((ROOT / "scripts").glob("0*.py")):
            subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "--run-id",
                    "synthetic",
                    "--work-dir",
                    str(folder),
                    "--offline",
                    "--mode",
                    mode,
                    *extra,
                ],
                env=offline_env,
                check=True,
            )
        return {k: (folder / "synthetic/bundle" / k).read_bytes() for k in FILES}

    original = run(tmp_path, ["--fixture-dir", str(fixtures)])
    assert original == run(
        tmp_path / "repeat", ["--replay-dir", str(tmp_path / "synthetic")]
    )
    expected = fixtures / "expected"
    assert original[FILES[0]] == (expected / (mode + "_summary.json")).read_bytes()
    if mode == "full":
        assert original[FILES[1]] == (expected / "audit_report.md").read_bytes()
        p = json.loads(original[FILES[2]])
        assert {
            k: p[k]
            for k in [
                "positional_sensitivity",
                "snapshot",
                "started",
                "ended",
            ]
        } | {
            "sources": [{"id": r["id"], "count": r["count"]} for r in p["sources"]]
        } == json.loads((expected / "provenance.json").read_bytes())
    dest = tmp_path / "new"

    def fail(src, target):
        if target.name == "audit_report.md":
            raise OSError("disk")
        os.replace(src, target)

    with pytest.raises(OSError):
        promote(dest, original, fail)
    assert not any((dest / k).exists() for k in FILES)
    prior = dest / FILES[0]
    prior.write_bytes(b"previous release")
    with pytest.raises(OSError):
        promote(dest, original, fail)
    assert prior.read_bytes() == b"previous release"
    for scenario in ("licence_failure", "incomplete_fetch"):
        from peninsula_study.cli import main

        with pytest.raises(ValueError):
            main(
                1,
                [
                    "--run-id",
                    scenario,
                    "--work-dir",
                    str(tmp_path),
                    "--fixture-dir",
                    str(fixtures),
                    "--scenario",
                    scenario,
                    "--mode",
                    "coverage",
                ],
            )
        assert not (tmp_path / scenario / "bundle").exists()


@pytest.mark.parametrize(
    "mode, bad_id",
    [
        ("verify", False),
        ("coverage", False),
        ("coverage", True),
        ("verify-planning", False),
        ("verify-planning", True),
    ],
)
def test_dispatch_with_mocked_victorian_wfs(
    tmp_path, fixtures, monkeypatch, mode, bad_id
):
    """Exercise the acquisition and isolated publisher against synthetic WFS replies."""
    import argparse

    import httpx

    from peninsula_study import cli
    from peninsula_study.config import CORE, SOURCES, load, validate
    from peninsula_study.publication import accept

    for key, val in {
        "GITHUB_ACTIONS": "true",
        "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_REF": "refs/heads/main",
        "DEFAULT_BRANCH": "main",
        "GITHUB_REPOSITORY": "fixture/peninsula-subsurface-study",
        "GITHUB_ACTOR": "fixture",
        "GITHUB_REPOSITORY_OWNER": "fixture",
        "RUN": "dryrun",
        "MODE": "coverage",
        "GITHUB_SHA": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
    }.items():
        monkeypatch.setenv(key, val)
    args = argparse.Namespace(
        live=True, fixture_dir=None, replay_dir=None, run_id="dryrun", mode="coverage"
    )
    path = tmp_path / args.run_id
    for folder in ["raw", "intermediate", "quarantine", "reports"]:
        (path / folder).mkdir(parents=True)
    with pytest.raises(ValueError, match="review all"):
        cli.acquire(
            args,
            path,
            cli.utc,
            transport=httpx.MockTransport(
                lambda _: pytest.fail("unverified acquisition")
            ),
        )
    mapping = load("field_mappings")
    args.mode = mode
    names = {
        SOURCES[source]["layer_hint"]: spatial
        for source, spatial in zip(
            CORE, ["overlays", "geology", "collars", "shire", "localities"]
        )
    }
    if mode == "coverage":
        for candidate in mapping.values():
            candidate.update(
                verified=True,
                unique_sort_verified=True,
                identifier_namespace="synthetic",
            )
        for key in CORE[1:3]:
            mapping[key]["reviews"]["siteid"] = {
                "definition": "Synthetic site identifier",
                "unit": "identifier",
                "sentinels": [-1],
                "documentation": "https://example.vic.gov.au/fixture",
                "reviewed_on": "2026-01-01",
            }
        mapping[CORE[2]]["complete_response_review"] = dict(
            mapping[CORE[2]]["reviews"]["siteid"],
            definition="Synthetic WFS identity",
            verification_run_id=1,
            verification_zip_sha256="0" * 64,
        )
        mapping[CORE[2]]["verification_evidence"] = {
            "verification_run_id": 1,
            "verification_zip_sha256": "0" * 64,
        }
        mapping[CORE[0]]["polygon_review"] = mapping[CORE[1]]["reviews"]["siteid"]
        mapping[CORE[0]]["pfi_verification"] = {
            "verification_run_id": 2,
            "verification_zip_sha256": "1" * 64,
        }
        mapping[CORE[0]]["scheme_review"] = dict(
            mapping[CORE[1]]["reviews"]["siteid"], definition="Synthetic scheme"
        )
    if mode in ("verify", "coverage"):
        mapping[CORE[1]]["supply_review"] = {
            "permits_acquisition_and_aggregate_publication": True,
            "documentation": "https://example.vic.gov.au/fixture",
            "decision": "Synthetic fixture only, no real records.",
            "reviewed_on": "2026-01-01",
        }
    validate("field_mappings", mapping)
    monkeypatch.setattr(
        cli, "load", lambda key: mapping if key == "field_mappings" else load(key)
    )
    calls = []

    def handle(request):
        params = request.url.params
        calls.append(params)
        if len(calls) == 1:
            return httpx.Response(503)
        if params["request"] == "GetCapabilities":
            return httpx.Response(
                200,
                content=(fixtures / "wfs/capabilities.xml")
                .read_bytes()
                .replace(b"EPSG:7855", b"urn:ogc:def:crs:EPSG::7855"),
            )
        xsd = params["typeNames"].split(":")[-1]
        spatial = names[xsd]
        if mode == "verify-planning":
            assert spatial in {"overlays", "shire", "localities"}
        if params["request"] == "DescribeFeatureType":
            return httpx.Response(
                200, content=(fixtures / f"wfs/verification/{xsd}.xsd").read_bytes()
            )
        data = json.loads((fixtures / f"spatial/{spatial}.geojson").read_bytes())
        if spatial == "overlays":
            if mode == "verify-planning":
                data["features"] = [
                    f for f in data["features"] if f["properties"]["code"] == "EMO7"
                ]
            # Include an allowed context overlay that must not count towards EMO7.
            data["features"].append(
                dict(data["features"][0], properties={"code": "EMO1"})
            )
        if spatial == "localities":
            extra = json.loads((fixtures / "spatial/shire.geojson").read_bytes())[
                "features"
            ][0]
            extra["properties"]["id"] = "outside"
            for pair in extra["geometry"]["coordinates"][0]:
                pair[0] += 5000
            data["features"].append(extra)
        data["crs"]["properties"]["name"] = "urn:ogc:def:crs:EPSG::7855"
        for i, f in enumerate(data["features"], 1):
            old = f["properties"]
            if spatial in ("collars", "geology"):
                props = {"siteid": i}
                if mode == "verify":
                    props["feature"] = "a"
                    assert params["sortBy"] in ("siteid A,feature A", "siteid A")
                else:
                    assert params["sortBy"] == "siteid A"
                if spatial == "collars" and mode == "verify":
                    props.update(
                        depth=old["depth"],
                        locn_acc=None,
                        litho_no=1,
                        parishno="private-test",
                        parishhole=1,
                    )
                if spatial == "geology" and i == 1:
                    f["geometry"]["coordinates"][0] += 1
                if spatial == "geology" and i == 8:
                    props["siteid"] = 99999
            elif spatial == "overlays":
                assert params["sortBy"] == "pfi A"
                props = {"pfi": i, "zone_code": old["code"], "scheme_code": "EMO"}
                if bad_id and mode == "verify-planning" and params.get("count") == "2":
                    props["pfi"] += 100
                assert (
                    "zone_code IN ('EMO1','EMO2','EMO3','EMO4','EMO5','EMO6','EMO7')"
                    in params["CQL_FILTER"]
                )
            elif spatial == "shire":
                props = {"ufi": i, "lga_name": "MORNINGTON PENINSULA"}
                assert params["CQL_FILTER"] == "lga_name ILIKE 'Mornington Peninsula'"
            else:
                props = {"ufi": i, "locality_name": old["name"]}
            f["id"] = f"synthetic.{i}"
            f["properties"] = props
            assert set(params["propertyName"].split(",")) == set(props) | {"geom"}
        if spatial == "collars":
            last = data["features"][-1]
            data["features"].append(
                dict(
                    last,
                    id=last["id"] if bad_id else "synthetic.extra",
                )
            )
        if params.get("resultType") == "hits":
            return httpx.Response(
                200,
                content=f'<FeatureCollection numberMatched="{len(data["features"])}"/>'.encode(),
            )
        start = int(params["startIndex"])
        data["features"] = data["features"][start : start + int(params["count"])]
        return httpx.Response(200, json=data)

    def acquire_mock():
        cli.acquire(
            args,
            path,
            cli.utc,
            transport=httpx.MockTransport(handle),
            sleep=lambda _: None,
        )

    if mode == "verify-planning":
        if bad_id:
            with pytest.raises(ValueError, match="Acquisition stopped"):
                acquire_mock()
            assert (
                json.loads((path / "reports/acquisition-failure.json").read_bytes())[
                    "reason"
                ]
                == "planning_snapshot_changed"
            )
            assert not (path / "reports/planning-verification.json").exists()
            return
        acquire_mock()
        check = json.loads((path / "reports/planning-verification.json").read_bytes())
        assert (
            check["planning_rows"] == 3 and check["localities_intersecting_emo7"] == 3
        )
        assert (
            check["page_breaks_changed"]
            and check["sort_field"] == "pfi"
            and check["ordered_reads_match"]
        )
        assert not check["coverage_authorised"] and "synthetic." not in json.dumps(
            check
        )
        assert not (path / "reports/mapping-verification.json").exists()
        assert not (path / "bundle").exists()
        return
    if mode == "coverage" and bad_id:
        for owner, field, reason in [
            (mapping[CORE[0]], "scheme_review", "planning scheme"),
            (mapping[CORE[0]], "polygon_review", "polygon identity"),
            (mapping[CORE[0]], "pfi_verification", "PFI ordering"),
            (mapping[CORE[1]], "supply_review", "supply conditions"),
            (mapping[CORE[2]]["reviews"], "siteid", "unverified join"),
            (mapping[CORE[2]], "complete_response_review", "review BORES"),
        ]:
            saved = owner[field]
            owner[field] = None
            with pytest.raises(ValueError, match=reason):
                acquire_mock()
            owner[field] = saved
        assert not calls
        with pytest.raises(ValueError, match="Acquisition stopped"):
            acquire_mock()
        failure = json.loads((path / "reports/acquisition-failure.json").read_bytes())
        assert failure["reason"] == "invalid_or_repeated_row_key"
        assert not (path / "intermediate/data.json").exists()
        return
    acquire_mock()
    assert len(calls) == (33 if mode == "verify" else 28)
    assert (
        sum(p["request"] == "GetCapabilities" for p in calls) == 2
    )  # one 503, one success
    if mode == "verify":
        report = json.loads((path / "reports/mapping-verification.json").read_bytes())
        assert not report["coverage_authorised"] and report["bbox_covers_municipality"]
        assert (
            report["matched_site_keys"] == 7 and report["unmatched_geology_keys"] == 1
        )
        assert report["bore_repeat_reads_match"]
        assert (
            report["bores_complete_response_matches"] and report["boresg_siteid_unique"]
        )
        d = report["identifier_diagnostics"][CORE[2]]
        assert d["unique_wfs_ids"] == 13
        assert d["page_breaks_changed"] and d["breaks_within_site"] == 1
        assert d["repeated_sites"] == d["duplicate_pair_excess"] == 1
        assert d["descending_pairs"] == 0
        assert d["siteid_parishno_parishhole"] == {
            "unusable_rows": 0,
            "duplicate_triple_excess": 1,
        }
        assert "private-test" not in json.dumps(report)
        assert not report["bores_siteid_feature_strict_order"]
        assert report["boresg_siteid_feature_strict_order"]
        assert "synthetic.extra" not in json.dumps(report)
        assert report["position_disagreements"] == 1
        assert (
            report["bores_unique_sites"] == report["raw_positive_litho_no_sites"] == 12
        )
        assert report["bores_extra_rows"] == 1 and report["candidate_types_checked"]
        assert (
            report["depth_values_present"] == 13
            and report["accuracy_values_present"] == 0
        )
        assert report["unexpected_overlay_codes_discarded"] == 1
        assert report["emo7_schemes_in_shire"] == [{"code": "EMO", "polygons": 2}]
        assert all(
            layer["order_observed"]
            for layer in report["layers"]
            if layer["records"] > 1
        )
        assert "99999" not in json.dumps(report)
        assert not (path / "bundle").exists()
        with pytest.raises(ValueError, match="stage mismatch"):
            cli.main(
                2,
                ["--mode", "verify", "--work-dir", str(tmp_path), "--run-id", "dryrun"],
            )
        return
    collars = json.loads((path / "intermediate/data.json").read_bytes())[CORE[2]]
    assert collars[-1]["properties"] == {"id": "synthetic.extra", "bore": "12"}
    for stage in [2, 3, 4]:
        cli.main(
            stage,
            ["--mode", "coverage", "--work-dir", str(tmp_path), "--run-id", "dryrun"],
        )
    bundle = path / "bundle"
    output = tmp_path / "publication"
    accept(bundle, output)
    summary = json.loads((output / FILES[0]).read_bytes())
    assert summary["depths"]["status"] == "unavailable"
    assert summary["evidence"]["unique_collars"] == 12
    assert len(summary["localities"]) == 3
    assert json.loads((output / FILES[2]).read_bytes())["requests"][0]["status"] == 503
    (bundle / "unexpected").symlink_to(bundle / FILES[0])
    with pytest.raises(ValueError, match="unsafe"):
        accept(bundle, output)


def test_discovery_only(fixtures, tmp_path):
    from peninsula_study.cli import main

    main(
        1,
        [
            "--fixture-dir",
            str(fixtures),
            "--run-id",
            "schema",
            "--work-dir",
            str(tmp_path),
        ],
    )
    path = tmp_path / "schema"
    layers = json.loads((path / "discovery.json").read_bytes())["layers"]
    assert len(layers) == 5 and all(r["count"] is None for r in layers)
    assert not (path / "bundle").exists()
