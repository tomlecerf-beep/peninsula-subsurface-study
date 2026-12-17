import json
import os
import re
import tempfile

from .config import CORE, SOURCES, digest, encode, validate
from .errors import require
from .licensing import approve
from .provenance import snapshot
from .reporting import report
from .validation import check

FILES = (
    "outputs/peninsula_borehole_summary.json",
    "outputs/audit_report.md",
    "provenance.json",
)


def verify(bundle):
    require(set(bundle) == set(FILES), "unexpected files")
    data, audit, raw = [bundle[k] for k in FILES]
    s = check(json.loads(data))
    p = validate("provenance", json.loads(raw))
    from .config import BORES, load
    from .position import check_position

    check_position(
        p["positional_sensitivity"], s, load("field_mappings")[BORES]["reviews"]
    )
    require(
        encode(s) == data and encode(p) == raw and (audit == report(s, p)),
        "noncanonical bundle",
    )
    require(
        p["hashes"]["summary"] == digest(data)
        and p["hashes"]["report"] == digest(audit)
        and (p["snapshot"] == s["source_snapshot_sha256"] == snapshot(p["requests"])),
        "digest mismatch",
    )
    require(sorted(r["id"] for r in p["sources"]) == sorted(CORE), "source list")
    require(
        re.fullmatch("[a-f0-9]{40}", p["git_sha"])
        and p["validation"] == "passed"
        and (
            p["exclusions"]
            == ["Conflicting IDs", "Overlapping logs", "Unverified vertical depths"]
        ),
        "metadata",
    )
    require(
        all(
            re.fullmatch(
                "[0-9][a-zA-Z0-9.+_-]{0,60}",
                v,
            )
            for v in p["versions"].values()
        ),
        "unexpected version",
    )
    require(
        all(
            re.fullmatch(
                "[a-zA-Z0-9_ ,.:()/+~-]{1,500}",
                v,
            )
            for v in p["transformation"]
        ),
        "unexpected transformation",
    )
    for src in p["sources"]:
        require(
            src["licence"] == "CC BY 4.0"
            and src["declared_date"] == SOURCES[src["id"]].get("data_last_updated")
            and (src["discovered_date"] is None),
            "unexpected source facts",
        )
    for src in s["sources"]:
        attempts = [r for r in p["requests"] if r["source_id"] == src["id"]]
        require(
            attempts
            and snapshot(attempts) == src["snapshot_sha256"]
            and (max(r["end"] for r in attempts) == src["retrieved_at_utc"]),
            "source snapshot",
        )
    for k in ("manifest", "rules", "config"):
        require(s[k + "_sha256"] == p["hashes"][k], "input mismatch")
    approve([r["source_id"] for r in p["requests"]], "publication")
    for r in p["requests"]:
        require(
            r["method"] == "GET"
            and r["validation"] in ("accepted", "failed")
            and re.fullmatch(
                "[a-zA-Z0-9.+/-]{0,100}",
                r["content_type"],
            )
            and (r["crs"] in ("", "EPSG:7855", "EPSG:4326")),
            "request metadata",
        )
        require(
            re.fullmatch(
                "(?:fixture|https://opendata\\.maps\\.vic\\.gov\\.au/geoserver/wfs\\?request=(?:GetCapabilities|DescribeFeatureType|GetFeature))",
                r["url"],
            )
            and (not r["file"] or re.fullmatch("raw/\\d{7}\\.bin", r["file"]))
            and re.fullmatch("[\\w.:-]+", r["layer"]),
            "unsafe request",
        )
    require(
        not re.search(
            b"(?i)(?:secret|bearer |password|api[_-]?key|gh[pousr]_|github_pat_|\\bB\\d{3}\\b|raw_description|bore_id|coordinates|address)",
            data + raw,
        ),
        "private text",
    )


def promote(root, bundle, replace=os.replace):
    verify(bundle)
    root.mkdir(parents=True, exist_ok=True)
    require(
        not root.is_symlink() and (not (root / "outputs").is_symlink()),
        "unsafe destination",
    )
    with tempfile.TemporaryDirectory(dir=root) as temp:
        backups = {}
        try:
            for i, k in enumerate(FILES):
                path = root / k
                require(not path.is_symlink(), "unsafe target")
                path.parent.mkdir(exist_ok=True)
                backups[path] = path.read_bytes() if path.exists() else None
                stage = root / temp / str(i)
                stage.write_bytes(bundle[k])
                replace(stage, path)
        except Exception:
            for path, old in backups.items():
                if old is None and (not path.exists()):
                    continue
                if old is None:
                    path.unlink(missing_ok=True)
                else:
                    path.write_bytes(old)
            raise


def accept(folder, root):
    paths = list(folder.rglob("*"))
    require(
        not folder.is_symlink()
        and all(
            not f.is_symlink() and (f.is_file() or f == folder / "outputs")
            for f in paths
        ),
        "unsafe artefact",
    )
    bundle = {
        f.relative_to(folder).as_posix(): f.read_bytes() for f in paths if f.is_file()
    }
    from .cli import hashes, trusted

    require(trusted(), "manual owner workflow only")
    p = json.loads(bundle[FILES[2]])
    s = json.loads(bundle[FILES[0]])
    require(
        s["run_id"] == os.environ["RUN"] and p["git_sha"] == os.environ["GITHUB_SHA"],
        "workflow identity",
    )
    require(
        s["release_status"]
        == {
            "coverage": "coverage_only",
            "full": "full",
        }[os.environ["MODE"]],
        "workflow mode",
    )
    require(
        all((p["hashes"][key] == value for key, value in hashes().items())),
        "untrusted inputs",
    )
    require(all(r["url"] != "fixture" for r in p["requests"]), "synthetic")
    promote(root, bundle)
