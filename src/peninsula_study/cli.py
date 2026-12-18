import argparse
import csv
import io
import json
import os
import platform
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from shutil import copytree

from .adapters import intervals, mapped
from .collars import reconcile
from .config import (
    BORES,
    CFG,
    CORE,
    GEO,
    LGA,
    LOCAL,
    OVERLAY,
    ROOT,
    RULES,
    SOURCES,
    digest,
    encode,
    load,
    run_path,
    validate,
)
from .errors import Invalid, require
from .licensing import approve
from .lithology import classify, unmapped
from .provenance import replay, snapshot
from .publication import FILES, promote
from .reporting import report
from .validation import LIMITS, TERRAIN, suppress


def utc():
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def hashes():
    names = {
        "config": "study_config",
        "policy": "source_policy",
        "mapping": "field_mappings",
        "manifest": "sources",
        "extensions": "source_extensions",
        "rules": "lithology_rules",
    }
    return dict(
        lock=digest((ROOT / "uv.lock").read_bytes()),
        **{k: digest((ROOT / f"data/{v}.json").read_bytes()) for k, v in names.items()},
    )


def trusted():
    env = os.environ
    return (
        env.get("GITHUB_ACTIONS") == "true"
        and bool(env.get("GITHUB_ACTOR"))
        and env.get("GITHUB_ACTOR") == env.get("GITHUB_REPOSITORY_OWNER")
        and env.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
        and (env.get("GITHUB_REF") == "refs/heads/" + env.get("DEFAULT_BRANCH", ""))
        and env.get("GITHUB_REPOSITORY", "").endswith("/peninsula-subsurface-study")
    )


def acquire(args, path, clock, transport=None, sleep=None):
    # Never copy server-controlled text, exception strings or private attempt logs
    # into a public workflow diagnostic.
    progress: dict = {
        "mode": args.mode,
        "operation": "preflight",
        "source_id": None,
        "attempts": [],
    }
    try:
        _acquire(args, path, clock, transport, sleep, progress)
    except Exception as exc:
        if not args.live or not trusted():
            raise
        safe_reasons = {
            "planning page breaks unchanged": "planning_boundaries_unchanged",
            "planning response changed": "planning_snapshot_changed",
            "BORESG supply review required": "supply_review_required",
            "invalid planning extent": "invalid_planning_extent",
            "invalid planning codes": "invalid_planning_codes",
            "BORES response limit": "bores_response_limit",
            "incomplete BORES response": "bores_response_incomplete",
            "invalid BORES identity": "bores_invalid_identity",
            "changed bore IDs": "bore_id_set_changed",
            "reordered bore IDs": "bore_id_order_changed",
            "changed bore rows": "bore_snapshot_changed",
            "duplicate ID": "invalid_or_repeated_row_key",
            "candidate schema changed": "schema_changed",
            "unverified CRS": "crs_mismatch",
            "incomplete or excessive page": "page_count_mismatch",
            "unexpected XML or service exception": "unexpected_xml",
            "retry limit": "retry_limit",
        }
        progress["reason"] = safe_reasons.get(str(exc), "other")
        report = validate("acquisition_failure", progress)
        (path / "reports/acquisition-failure.json").write_bytes(encode(report))
        if report["operation"] == "preflight":
            raise
        raise Invalid(
            f"Acquisition stopped at {report['source_id']} / {report['operation']}. See acquisition-failure.json."
        ) from None


def _acquire(args, path, clock, transport, sleep, progress):
    from .discovery import capabilities, describe
    from .http import fetch
    from .verification import (
        check_response,
        parish_candidate,
        planning_report,
        report_checks,
        strict_bore_order,
    )
    from .wfs import bore_pages, complete_bores, pages, query

    fixture = args.fixture_dir
    mode = args.mode
    if args.replay_dir:
        original = replay(args.replay_dir)
        require(
            original["mode"] == mode
            and original["run"] == args.run_id
            and (original["hashes"] == hashes()),
            "changed inputs",
        )
        copytree(args.replay_dir / "raw", path / "raw", dirs_exist_ok=True)
        requests = original["requests"]
        queue = iter([r for r in requests if r["file"]])
        fixture = original["synthetic"]
    else:
        require(
            args.live and trusted() and (not fixture) or (not args.live and fixture),
            "offline fixture required",
        )
        requests = []
    synthetic = bool(fixture)
    if not synthetic and (not args.replay_dir):
        require(trusted() and args.live, "manual dispatch only")
    mappings = load("field_mappings")
    planning = mode == "verify-planning"
    checking = mode == "verify" or planning
    if mode == "verify" and not args.replay_dir and not synthetic:
        require(mappings[GEO]["supply_review"], "BORESG supply review required")
    require(not (checking and synthetic), "verification requires a WFS snapshot")
    if not synthetic and mode in ("coverage", "full"):
        from .readiness import blockers

        issues = blockers(mappings)
        require(not issues, " | ".join(issues))
        require(mode != "full", "interval source and joins not yet approved")
    if fixture and (not args.replay_dir) and (mode != "discover"):
        scenario = json.loads(
            (
                fixture
                / "scenarios"
                / (
                    (args.scenario or ("full" if mode == "full" else "coverage_only"))
                    + ".json"
                )
            ).read_bytes()
        )
        approve(scenario["extra_sources"], "analysis")
        require(
            scenario["synthetic"]
            and scenario["complete"]
            and (scenario["mode"] == mode),
            "incomplete acquisition",
        )

    def read(source, params, filename):
        if args.replay_dir:
            r = next(queue)
            require(r["source_id"] == source, "wrong replay order")
            return (path / r["file"]).read_bytes()
        if synthetic:
            raw = (fixture / filename).read_bytes()
            file = f"raw/{len(requests) + 1:07}.bin"
            (path / file).write_bytes(raw)
            requests.append(
                {
                    "source_id": source,
                    "start": clock(),
                    "end": clock(),
                    "status": 200,
                    "content_type": "application/octet-stream",
                    "bytes": len(raw),
                    "url": "fixture",
                    "filter": "synthetic",
                    "method": "GET",
                    "body": digest(b""),
                    "layer": source,
                    "crs": "",
                    "offset": 0,
                    "count": 0,
                    "file": file,
                    "validation": "received",
                    "sha256": digest(raw),
                }
            )
            return raw
        progress.update(source_id=source, operation=params["request"], attempts=[])
        try:
            return fetch(
                source,
                dict(service="WFS", version="2.0.0", **params),
                path,
                requests,
                clock,
                transport,
                attempts=progress["attempts"],
                **{"sleep": sleep} if sleep else {},
            )
        finally:
            (path / "attempts.json").write_bytes(encode(requests))

    documents: dict[str, bytes] = {}
    layers = []
    records = {}
    strict = {}
    diagnostics: dict[str, dict] = {}
    rejected_codes = 0
    xsds = ["overlays", "boresg_collars_only", "bores", "lga", "localities"]
    for source, xsd in zip(CORE, xsds):
        if planning and source not in (OVERLAY, LGA, LOCAL):
            continue
        approve([source], "discovery")
        endpoint = SOURCES[source]["base_url"]
        progress.update(source_id=source, operation="resolve_layer", attempts=[])
        if endpoint not in documents:
            documents[endpoint] = read(
                source, {"request": "GetCapabilities"}, "wfs/capabilities.xml"
            )
        info = capabilities(documents[endpoint], SOURCES[source]["layer_hint"])
        layer = describe(
            read(
                source,
                {"request": "DescribeFeatureType", "typeNames": info["name"]},
                f"wfs/describe_{xsd}.xsd",
            ),
            info,
            source,
        )
        if not synthetic and source in (BORES, GEO):
            observed = {f["name"]: f["type"].split(":")[-1] for f in layer["fields"]}
            expected = dict(mappings[source]["candidate_types"])
            if checking and source == BORES:
                expected.update(parishno="string", parishhole="int")
            require(
                expected.items() <= observed.items(),
                "candidate schema changed",
            )
        layers.append(layer)
        if mode != "discover":
            approve([source], "acquisition")
            if synthetic:
                name = {BORES: "collars", GEO: "geology", LGA: "shire"}.get(source, xsd)
                data = json.loads(read(source, {}, f"spatial/{name}.geojson"))
                require(data["crs"]["properties"]["name"] == "EPSG:7855", "fixture CRS")
                features = data["features"]
            else:
                mapping = mappings[source]
                if source == BORES:
                    additions = {
                        alias: name
                        for alias, name in [
                            ("accuracy", "locn_acc"),
                            ("lithology_count", "litho_no"),
                        ]
                        if checking or mapping["reviews"][name] is not None
                    }
                    mapping = dict(mapping, fields=dict(mapping["fields"], **additions))
                if checking and source == BORES:
                    mapping = dict(
                        mapping,
                        fields=dict(
                            mapping["fields"],
                            depth="depth",
                            accuracy="locn_acc",
                            parishno="parishno",
                            parishhole="parishhole",
                        ),
                    )
                if not checking and source in (BORES, GEO):
                    mapping = dict(
                        mapping,
                        fields={
                            k: v
                            for k, v in mapping["fields"].items()
                            if k != "tie_breaker"
                        },
                    )
                fields = mapping["fields"]

                def get(params, source=source):
                    return read(source, dict(request="GetFeature", **params), "")

                params = query(source, layer, mapping, checking=checking)
                bore_layer = source in (BORES, GEO)
                probe = (
                    diagnostics.setdefault(source, {})
                    if checking and bore_layer
                    else None
                )
                if source == BORES and not checking:
                    features = complete_bores(
                        get, params, mapping["complete_response_review"]
                    )
                elif bore_layer:
                    features = bore_pages(get, params, probe=probe)
                else:
                    first_breaks: list[int] = []
                    features = pages(get, params, fields["id"], boundaries=first_breaks)
                    if planning and source == OVERLAY:
                        second_breaks: list[int] = []
                        first_size = next(iter(first_breaks), len(features))
                        repeat = pages(
                            get,
                            params,
                            fields["id"],
                            size=max(1, first_size - 1),
                            boundaries=second_breaks,
                        )
                        require(
                            encode(features) == encode(repeat),
                            "planning response changed",
                        )
                        require(
                            first_breaks != second_breaks,
                            "planning page breaks unchanged",
                        )
                check_response(
                    source,
                    layer,
                    mapping,
                    features,
                    allow_site_ties=source == BORES or (source == GEO and checking),
                )
                if source == GEO and not checking:
                    require(features, "empty BORESG response")
                if checking and bore_layer:
                    strict[source] = strict_bore_order(
                        features, mapping["reviews"]["feature"], diagnostics=probe
                    )
                    if source == BORES:
                        complete_bores(
                            get,
                            params,
                            mapping["complete_response_review"],
                            reference=features,
                        )
                        diagnostics[source]["siteid_parishno_parishhole"] = (
                            parish_candidate(features)
                        )
                for f in features:
                    f["properties"] = next(
                        mapped(
                            [f["properties"]],
                            {
                                k: v
                                for k, v in fields.items()
                                if k
                                not in (
                                    "geometry",
                                    "tie_breaker",
                                    "parishno",
                                    "parishhole",
                                )
                            },
                        )
                    )
                if source in (BORES, GEO):
                    for feature in features:
                        feature["properties"]["id"] = str(feature["id"])
                        bore = feature["properties"]["bore"]
                        require(
                            type(bore) in (int, str) and str(bore).strip(),
                            "missing bore key",
                        )
                        review = mapping["reviews"]["siteid"]
                        require(
                            not review or bore not in review["sentinels"],
                            "sentinel site ID",
                        )
                        feature["properties"]["bore"] = str(bore)
            if source == OVERLAY:
                received = len(features)
                features = [
                    f
                    for f in features
                    if f["properties"]["code"] in CFG["allowed_overlay_codes"]
                ]
                rejected_codes = received - len(features)
            records[source] = features
            layer["count"] = len(features)
    if mode == "full":
        records["intervals"] = list(
            csv.DictReader(
                io.StringIO(
                    read(
                        GEO,
                        {},
                        "research/golden_intervals.csv",
                    ).decode()
                )
            )
        )
    progress.update(source_id=None, operation="validate_snapshot", attempts=[])
    if planning:
        checks = planning_report(records, mappings, rejected_codes)
        (path / "reports/planning-verification.json").write_bytes(encode(checks))
    elif checking:
        checks = report_checks(records, mappings, rejected_codes, strict, diagnostics)
        (path / "reports/mapping-verification.json").write_bytes(encode(checks))
    discovery = validate("discovery", {"layers": layers})
    (path / "discovery.json").write_bytes(encode(discovery))
    (path / "reports/discovery.md").write_text(
        "# Schema discovery\n\nNo production mappings inferred. Counts are unavailable without verified filters.\n\n```json\n"
        + encode(discovery).decode()
        + "```\n"
    )
    for r in requests:
        if r["file"]:
            r["validation"] = "accepted"
    meta = {
        "requests": requests,
        "run": args.run_id,
        "mode": mode,
        "synthetic": synthetic,
        "snapshot": snapshot(requests),
        "hashes": hashes(),
    }
    if args.replay_dir:
        require(next(queue, None) is None and meta == original, "replay mismatch")
    (path / "provenance.json").write_bytes(encode(meta))
    (path / "intermediate/data.json").write_bytes(encode(records))
    (path / "intermediate/data.sha256").write_text(digest(encode(records)))


def prepare(path, meta, adapter=intervals):
    from .geometry import polygons, project, regions

    approve(CORE, "analysis")
    raw = (path / "intermediate/data.json").read_bytes()
    require(
        digest(raw) == (path / "intermediate/data.sha256").read_text(),
        "changed intermediate",
    )
    records = json.loads(raw)
    mappings = load("field_mappings")

    def crs(key):
        return "EPSG:7855" if meta["synthetic"] else mappings[key]["crs"]

    repairs: list[dict] = []
    audit: set[str] = set()
    try:
        bounds = regions(
            *(
                polygons(
                    records[k],
                    crs(k),
                    audit,
                    repairs,
                )
                for k in (LGA, OVERLAY, LOCAL)
            ),
            scheme=CFG["municipality"]
            if meta["synthetic"]
            else mappings[OVERLAY]["scheme_value"],
        )
    finally:
        (path / "quarantine/geometry.json").write_bytes(encode(repairs))
    namespace = (
        "synthetic" if meta["synthetic"] else mappings[BORES]["identifier_namespace"]
    )
    collars, bad, dup, miss = reconcile(
        records[BORES],
        records[GEO],
        namespace,
        source_hash(meta, BORES),
        crs(BORES),
        mappings[BORES]["reviews"],
    )
    (path / "quarantine/conflicts.json").write_bytes(encode(bad))
    pts = {k: project(r, crs(BORES), audit) for k, r in collars.items()}
    pts = {k: p for k, p in pts.items() if bounds[0].covers(p)}
    collars = {k: collars[k] for k in pts}
    full = meta["mode"] == "full"
    valid, invalid, unmatched = adapter(
        records.get("intervals", []),
        collars,
        GEO,
        namespace,
        source_hash(meta, GEO),
    )
    (path / "quarantine/intervals.json").write_bytes(encode(invalid))
    quality = {
        "duplicate_collar_records": dup,
        "conflicting_collar_records": len(bad),
        "unmatched_geology_records": miss,
        "invalid_geometry_records": len(repairs),
        "invalid_intervals": len(invalid) if full else None,
        "unmatched_interval_records": unmatched if full else None,
    }
    return (bounds, pts, collars, valid, quality, sorted(audit))


def source_hash(meta, key):
    return snapshot([r for r in meta["requests"] if r["source_id"] == key])


def summary_for(meta, result):
    req = meta["requests"]
    end = req[-1]["end"]
    h = meta["hashes"]
    sources = [
        dict(
            {
                k: SOURCES[key][k]
                for k in (
                    "name",
                    "id",
                    "custodian",
                    "catalogue_url",
                    "license",
                )
            },
            retrieved_at_utc=max(r["end"] for r in req if r["source_id"] == key),
            snapshot_sha256=source_hash(meta, key),
        )
        for key in sorted(CORE)
    ]
    summary, _events, small = result
    summary.update(
        schema_version="1.0.0",
        study_id=CFG["study_id"],
        run_id=meta["run"],
        generated_at_utc=end,
        release_status="full" if meta["mode"] == "full" else "coverage_only",
        methodology_version=CFG["methodology_version"],
        rules_version=RULES["rules_version"],
        manifest_sha256=h["manifest"],
        config_sha256=h["config"],
        rules_sha256=h["rules"],
        source_snapshot_sha256=meta["snapshot"],
        sources=sources,
        limitations=LIMITS,
        terrain_bias={"status": "unavailable", "reason": TERRAIN},
        interpretation={
            "classification_basis": "lithology_proxy",
            "hydraulic_testing_performed": False,
            "site_specific_conclusions": False,
            "causal_inference": False,
            "government_endorsement": False,
        },
    )
    return suppress(summary, small)


def bundle(meta, result, audit, counts, position):
    import geopandas
    import pyogrio
    import pyproj
    import shapely

    public = summary_for(meta, result)
    req = meta["requests"]
    start = req[0]["start"]
    end = req[-1]["end"]
    h = meta["hashes"]
    versions = {
        "python": platform.python_version(),
        "proj": pyproj.proj_version_str,
        "gdal": pyogrio.__gdal_version_string__,
        "geos": shapely.geos_version_string,
        "geopandas": geopandas.__version__,
    }
    git = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    provenance = {
        "positional_sensitivity": position,
        "git_sha": git,
        "started": start,
        "ended": end,
        "versions": versions,
        "requests": req,
        "sources": [
            {
                "id": k,
                "count": counts[k],
                "declared_date": SOURCES[k].get("data_last_updated"),
                "discovered_date": None,
                "licence": "CC BY 4.0",
            }
            for k in sorted(CORE)
        ],
        "transformation": audit,
        "validation": "passed",
        "exclusions": [
            "Conflicting IDs",
            "Overlapping logs",
            "Unverified vertical depths",
        ],
        "snapshot": meta["snapshot"],
    }
    data = encode(public)
    md = report(public, provenance)
    provenance["hashes"] = dict(h, summary=digest(data), report=digest(md))
    return dict(zip(FILES, [data, md, encode(provenance)]))


def main(stage, argv=None, clock=utc):
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--mode",
        choices=["discover", "verify", "verify-planning", "coverage", "full"],
        default="discover",
    )
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--work-dir", type=Path, default=ROOT / "work")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--offline", action="store_true")
    group.add_argument("--live", action="store_true")
    parser.add_argument("--fixture-dir", type=Path)
    parser.add_argument("--replay-dir", type=Path)
    parser.add_argument(
        "--scenario",
        choices=["coverage_only", "full", "incomplete_fetch", "licence_failure"],
    )
    args = parser.parse_args(argv)
    path = run_path(args.work_dir, args.run_id)
    if stage == 1:
        path.mkdir(parents=True)
        for folder in ["raw", "intermediate", "quarantine", "reports"]:
            (path / folder).mkdir()
        acquire(
            args, path, (lambda: "2000-01-01T00:00:00Z") if args.fixture_dir else clock
        )
        return
    meta = replay(path)
    require(
        meta["run"] == args.run_id
        and meta["mode"] == args.mode in ("coverage", "full")
        and (meta["hashes"] == hashes()),
        "stage mismatch",
    )
    inter = path / "intermediate"
    bounds, pts, collars, valid, quality, audit = prepare(path, meta)
    rows = list(classify(valid))
    if stage == 2:
        unmapped(rows, path / "unmapped_lithology.csv")
        (inter / "classified.json").write_bytes(encode(rows))
        return
    from .analysis import analyse

    require(
        (inter / "classified.json").read_bytes() == encode(rows),
        "changed classification",
    )
    result = analyse(args.mode == "full", bounds, pts, collars, rows, quality)
    from .position import sensitivity

    position = sensitivity(
        bounds[1],
        pts,
        collars,
        rows,
        args.mode == "full",
        load("field_mappings")[BORES]["reviews"],
    )
    position_path = path / "reports/positional-sensitivity.json"
    if stage == 3:
        position_path.write_bytes(encode(position))
        (inter / "analysis.json").write_bytes(encode(result))
        return
    require(
        (inter / "analysis.json").read_bytes() == encode(result), "changed analysis"
    )
    counts = {
        k: len(v) for k, v in json.loads((inter / "data.json").read_bytes()).items()
    }
    require(position_path.read_bytes() == encode(position), "changed sensitivity")
    promote(path / "bundle", bundle(meta, result, audit, counts, position))
