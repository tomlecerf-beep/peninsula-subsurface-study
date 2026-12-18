import argparse
import json

import httpx
import pytest
from jsonschema import ValidationError

from peninsula_study.cli import acquire
from peninsula_study.config import BORES, CORE, validate
from peninsula_study.errors import Invalid
from peninsula_study.http import fetch


def now():
    return "2026-01-01T00:00:00Z"


@pytest.fixture
def dispatch(monkeypatch, tmp_path):
    for name, value in {
        "GITHUB_ACTOR": "owner",
        "GITHUB_REPOSITORY_OWNER": "owner",
        "GITHUB_REPOSITORY": "owner/peninsula-subsurface-study",
        "GITHUB_REF": "refs/heads/main",
        "DEFAULT_BRANCH": "main",
        "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_ACTIONS": "true",
    }.items():
        monkeypatch.setenv(name, value)
    for folder in ("reports", "raw", "intermediate"):
        (tmp_path / folder).mkdir()
    return argparse.Namespace(
        mode="discover",
        run_id="synthetic",
        live=True,
        fixture_dir=None,
        replay_dir=None,
    )


@pytest.mark.parametrize("operation", ["GetCapabilities", "DescribeFeatureType"])
def test_failure_artifact(dispatch, tmp_path, fixtures, operation):
    waits = []
    failures = []

    def reply(request):
        if request.url.params["request"] != operation:
            return httpx.Response(
                200, content=(fixtures / "wfs/capabilities.xml").read_bytes()
            )
        failures.append(request.extensions["timeout"])
        match len(failures):
            case 1:
                raise httpx.ConnectTimeout("private-token")
            case 2:
                return httpx.Response(
                    429,
                    headers={
                        "Retry-After": "Thu, 01 Jan 2026 00:00:15 GMT",
                        "Content-Type": "private-token",
                    },
                    content=b"private-token",
                )
            case 3:
                raise httpx.ReadTimeout("private-token")
            case _:
                return httpx.Response(503, content=b"private-token")

    with pytest.raises(Invalid, match=operation) as failure:
        acquire(dispatch, tmp_path, now, httpx.MockTransport(reply), waits.append)
    raw = (tmp_path / "reports/acquisition-failure.json").read_text()
    assert all(
        x not in raw + str(failure.value)
        for x in ["private-token", "https://", "raw/", "?request="]
    )
    report = validate("acquisition_failure", json.loads(raw))
    assert report["source_id"] == CORE[0] and report["operation"] == operation
    assert [(r["outcome"], r["status"]) for r in report["attempts"]] == [
        ("connect_timeout", None),
        ("http_error", 429),
        ("read_timeout", None),
        ("http_error", 503),
    ]
    assert [t["read"] for t in failures] == [90, 120, 150, 180]
    assert [t["connect"] for t in failures] == [15, 20, 25, 30]
    assert waits[-4:] == [1, 2, 15, 8]
    assert not (tmp_path / "discovery.json").exists()
    assert not (tmp_path / "bundle").exists()
    with pytest.raises(ValidationError):
        validate("acquisition_failure", dict(report, raw="private-token"))


def test_http_200_invalid_payload(dispatch, tmp_path):
    def reply(request):
        return httpx.Response(
            200, content=b"<ExceptionReport>private-token</ExceptionReport>"
        )

    with pytest.raises(Invalid, match="GetCapabilities"):
        acquire(dispatch, tmp_path, now, httpx.MockTransport(reply), lambda _: None)
    raw = (tmp_path / "reports/acquisition-failure.json").read_text()
    assert "private-token" not in raw
    assert json.loads(raw)["attempts"][0]["outcome"] == "received"


def test_network_recovery_and_malformed_retry_after(tmp_path):
    (tmp_path / "raw").mkdir()
    calls = []
    waits = []

    def reply(request):
        if len(calls) == 1:
            raise httpx.RemoteProtocolError("reset")
        if len(calls) == 2:
            return httpx.Response(502, headers={"Retry-After": "not a date"})
        return httpx.Response(200, content=b"recovered")

    attempts = []
    result = fetch(
        BORES,
        {"request": "GetCapabilities"},
        tmp_path,
        calls,
        now,
        httpx.MockTransport(reply),
        waits.append,
        attempts=attempts,
    )
    assert result == b"recovered" and waits == [1, 2, 4]
    assert attempts[0]["outcome"] == "network_error"
    assert len(list((tmp_path / "raw").iterdir())) == 1


def test_long_server_delay_stops_instead_of_retrying_early(tmp_path):
    calls = []
    with pytest.raises(Invalid, match="wait budget"):
        fetch(
            BORES,
            {"request": "GetCapabilities"},
            tmp_path,
            calls,
            now,
            httpx.MockTransport(
                lambda _: httpx.Response(429, headers={"Retry-After": "600"})
            ),
            lambda _: None,
        )
    assert len(calls) == 1


def test_supply_hold_precedes_any_request(dispatch, tmp_path):
    dispatch.mode = "verify"
    with pytest.raises(Invalid, match="supply review required"):
        acquire(
            dispatch,
            tmp_path,
            now,
            httpx.MockTransport(lambda _: pytest.fail("unexpected call")),
        )
    assert (
        json.loads((tmp_path / "reports/acquisition-failure.json").read_bytes())[
            "reason"
        ]
        == "supply_review_required"
    )
