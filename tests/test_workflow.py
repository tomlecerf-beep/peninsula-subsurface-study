import re
from pathlib import Path

import yaml


def test_permissions():
    folder = Path(__file__).parents[1] / ".github/workflows"
    for p in folder.glob("*.yml"):
        raw = p.read_text()
        workflow = yaml.load(raw, Loader=yaml.BaseLoader)
        assert workflow["permissions"] == {"contents": "read"}
        assert all(
            re.fullmatch("[0-9a-f]{40}", v) for v in re.findall("uses: .*@(.*)", raw)
        )
        if p.name.startswith("run-"):
            assert list(workflow["on"]) == ["workflow_dispatch"]
            assert (
                "--draft" in raw
                and "pull-requests: write" in raw
                and ("gh pr merge" not in raw)
            )
        else:
            assert "--live" not in raw


def test_verification_artifact_is_isolated():
    path = Path(__file__).parents[1] / ".github/workflows/run-subsurface-study.yml"
    workflow = yaml.load(path.read_text(), Loader=yaml.BaseLoader)
    mode = workflow["on"]["workflow_dispatch"]["inputs"]["mode"]
    assert mode["default"] == "discover" and "verify" in mode["options"]
    jobs = workflow["jobs"]
    assert "github.actor == github.repository_owner" in jobs["acquire"]["if"]
    uploads = [
        step
        for step in jobs["acquire"]["steps"]
        if step.get("if") == "inputs.mode == 'verify'"
    ]
    assert (
        len(uploads) == 1
        and uploads[0]["with"]["path"]
        == "work/${{ env.RUN }}/reports/mapping-verification.json"
    )
    gate = "(inputs.mode == 'coverage' || inputs.mode == 'full')"
    assert jobs["publish"]["if"].startswith(gate + " && ")
    assert sum(step.get("if") == gate for step in jobs["acquire"]["steps"]) == 2


def test_only_sanitised_failure_is_uploaded():
    path = Path(__file__).parents[1] / ".github/workflows/run-subsurface-study.yml"
    workflow = yaml.load(path.read_text(), Loader=yaml.BaseLoader)
    steps = workflow["jobs"]["acquire"]["steps"]
    fetch = next(s for s in steps if s.get("id") == "fetch")
    assert "01_fetch.py" in fetch["run"] and not fetch.get("continue-on-error")
    failure = [s for s in steps if "failure()" in s.get("if", "")]
    assert len(failure) == 1
    assert failure[0]["if"] == "failure() && steps.fetch.outcome == 'failure'"
    assert (
        failure[0]["with"]["path"]
        == "work/${{ env.RUN }}/reports/acquisition-failure.json"
    )
    assert failure[0]["with"]["retention-days"] == "7"


def test_only_planning_report_can_leave_planning_check():
    path = Path(__file__).parents[1] / ".github/workflows/run-subsurface-study.yml"
    workflow = yaml.load(path.read_text(), Loader=yaml.BaseLoader)
    assert (
        "verify-planning"
        in workflow["on"]["workflow_dispatch"]["inputs"]["mode"]["options"]
    )
    uploads = [
        step
        for step in workflow["jobs"]["acquire"]["steps"]
        if step.get("if") == "inputs.mode == 'verify-planning'"
    ]
    assert len(uploads) == 1
    assert (
        uploads[0]["with"]["path"]
        == "work/${{ env.RUN }}/reports/planning-verification.json"
    )
    assert "verify-planning" not in workflow["jobs"]["publish"]["if"]
