import hashlib
import json
import re
from functools import cache
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from .errors import require

ROOT = Path(__file__).resolve().parents[2]


def encode(value):
    return (
        json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            indent=2,
        )
        + "\n"
    ).encode()


def digest(content):
    return hashlib.sha256(content).hexdigest()


@cache
def validator(key):
    schema = json.loads((ROOT / f"schemas/{key}.schema.json").read_bytes())
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


def validate(key, value):
    encode(value)
    validator(key).validate(value)
    if key in ("interval", "classification"):
        require(value["from_m"] < value["to_m"], "invalid depth")
    return value


def load(key):
    return validate(key, json.loads((ROOT / f"data/{key}.json").read_bytes()))


def run_path(root, run):
    require(re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]{0,79}", run), "unsafe run")
    path = root / run
    require(not path.is_symlink(), "symlink")
    return path


CFG = load("study_config")
RULES = load("lithology_rules")
MANIFEST = load("sources")
SOURCES = {s["id"]: s for s in MANIFEST["sources"] + load("source_extensions")}
OVERLAY, GEO, BORES, LGA, LOCAL = CORE = list(load("field_mappings"))
if __name__ == "__main__":
    for f in (ROOT / "schemas").glob("*.schema.json"):
        Draft202012Validator.check_schema(json.loads(f.read_bytes()))
    for f in (ROOT / "data").glob("*.json"):
        load(f.stem)
    print("Validated all schemas and configuration files")
