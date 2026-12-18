import pytest

from peninsula_study import readiness
from peninsula_study.config import BORES, GEO, LGA, LOCAL, OVERLAY, load


def test_decisions_and_evidence():
    m = load("field_mappings")
    assert m[OVERLAY]["scheme_value"] == "EMO"
    assert "Erosion Management" in m[OVERLAY]["scheme_review"]["definition"]
    assert m[BORES]["verification_evidence"] == {
        "verification_run_id": 50194408610,
        "verification_zip_sha256": "250bb3e068de65418b2227179cc0491ac67a34c8fc05d3a477922318c80481db",
    }
    report = readiness.status()
    assert "blocked" in report and "BORESG" in report and "response identity" in report
    assert all(k in report for k in (BORES, GEO, OVERLAY))
    assert all(k not in report for k in (LGA, LOCAL))
    m[OVERLAY]["scheme_value"] = "OTHER"
    assert "review the planning scheme code" in readiness.blockers(m)
    del m[LOCAL]["fields"]["name"]
    assert "incomplete mapping for " + LOCAL in readiness.blockers(m)


@pytest.mark.parametrize(
    "field,wrong", [("verification_run_id", 1), ("verification_zip_sha256", "f" * 64)]
)
def test_mismatch_is_blocking(field, wrong):
    m = load("field_mappings")
    m[BORES]["complete_response_review"] = {
        **m[BORES]["verification_evidence"],
        field: wrong,
    }
    assert any("does not match" in reason for reason in readiness.blockers(m))


def test_status_after_checks(monkeypatch):
    monkeypatch.setattr(readiness, "blockers", lambda _: [])
    assert "Owner dispatch only" in readiness.status()


def test_bore_verification_cannot_approve_planning():
    m = load("field_mappings")
    assert m[OVERLAY]["fields"]["id"] == "pfi"
    m[OVERLAY]["pfi_verification"] = m[BORES]["verification_evidence"]
    assert any("PFI ordering" in issue for issue in readiness.blockers(m))
