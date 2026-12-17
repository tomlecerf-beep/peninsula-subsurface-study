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


def test_dispatch_with_mocked_victorian_wfs(tmp_path, fixtures, monkeypatch):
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
    names = {}
    for source, fields, xsd, spatial in zip(
        CORE,
        ["code scheme", "bore", "bore depth", "name", "name"],
        ["overlays", "boresg_collars_only", "bores", "lga", "localities"],
        ["overlays", "geology", "collars", "shire", "localities"],
    ):
        mapping[source].update(
            verified=True,
            unique_sort_verified=True,
            identifier_namespace="synthetic",
            crs="EPSG:7855",
            fields={"id": "id", "geometry": "geom", **{f: f for f in fields.split()}},
        )
        names[SOURCES[source]["layer_hint"]] = (xsd, spatial)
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
                200, content=(fixtures / "wfs/capabilities.xml").read_bytes()
            )
        xsd, spatial = names[params["typeNames"].split(":")[-1]]
        if params["request"] == "DescribeFeatureType":
            return httpx.Response(
                200, content=(fixtures / f"wfs/describe_{xsd}.xsd").read_bytes()
            )
        data = json.loads((fixtures / f"spatial/{spatial}.geojson").read_bytes())
        if spatial == "overlays":
            assert " AND code IN " in params["CQL_FILTER"]
        if spatial == "localities":
            extra = json.loads((fixtures / "spatial/shire.geojson").read_bytes())[
                "features"
            ][0]
            extra["properties"]["id"] = "outside"
            for pair in extra["geometry"]["coordinates"][0]:
                pair[0] += 5000
            data["features"].append(extra)
        if params.get("resultType") == "hits":
            return httpx.Response(
                200,
                content=f'<FeatureCollection numberMatched="{len(data["features"])}"/>'.encode(),
            )
        return httpx.Response(200, json=data)

    cli.acquire(
        args, path, cli.utc, transport=httpx.MockTransport(handle), sleep=lambda _: None
    )
    assert len(calls) == 26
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
