import json

from peninsula_study.reporting import report
from peninsula_study.validation import check


def test_report(fixtures):
    root = fixtures / "expected"
    for name in ["coverage", "full"]:
        s = check(json.loads((root / (name + "_summary.json")).read_bytes()))
    audit = report(s, json.loads((root / "provenance.json").read_bytes()))
    assert audit == (root / "audit_report.md").read_bytes()
    assert b"B001" not in audit and b"suppressed" in audit
