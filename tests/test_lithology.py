import json
import re
from copy import deepcopy

from peninsula_study.lithology import RULES, classify, compile_rules, unmapped


def example(raw):
    return {
        "bore_id": "01",
        "source_id": "fixture",
        "source_record_id": "x",
        "source_sha256": "a" * 64,
        "from_m": 0,
        "to_m": 10,
        "log_id": "a",
        "identifier_namespace": "test",
        "quality_flags": [],
        "depth_reference": "vertical_bgl",
        "original_units": "m",
        "raw_description": raw,
    }


def test_rules(fixtures):
    cases = json.loads((fixtures / "research/lithology_cases.json").read_bytes())
    for expected, values in cases.items():
        for row in classify(map(example, values)):
            assert row["permeability_class"] == expected
    rules = deepcopy(RULES)
    rules["rules"][1]["pattern"] = "sand"
    assert next(classify([example("  SaNd  ")], rules))["reason"] == "conflicting_rules"
    for key, value in [("pattern", "("), ("id", "P001"), ("priority", 100)]:
        bad = deepcopy(RULES)
        bad["rules"][1][key] = value
        try:
            compile_rules(bad)
        except (ValueError, re.error):
            continue
        raise AssertionError(key)


def test_csv(tmp_path):
    dest = tmp_path / "unknown.csv"
    rows = list(classify([example("=FORMULA"), example(None)]))
    unmapped(rows, dest)
    assert "'=FORMULA" in dest.read_text() and rows[0]["raw_description"] == "=FORMULA"
