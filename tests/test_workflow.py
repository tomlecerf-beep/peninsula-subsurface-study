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
