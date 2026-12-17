import csv
import re
import unicodedata

from .config import ROOT, RULES, digest, validate
from .errors import require


def compile_rules(config):
    validate("lithology_rules", config)
    rules = sorted(config["rules"], key=lambda r: r["priority"])
    for key in ("priority", "id"):
        require(
            len({r[key] for r in rules}) == len(rules) > 0, "duplicate or missing rule"
        )
    for r in rules:
        direction = {
            "permeable": "upper",
            "low_permeability": "lower",
        }.get(r["class"], "excluded")
        require(
            direction == r["direction"]
            and (r["confidence"] == "none") == (r["class"] == "unknown"),
            "invalid combination",
        )
        re.compile(r["pattern"])
    return (re.compile(config["uncertainty_pattern"]), rules)


def classify(rows, config=RULES):
    uncertainty, rules = compile_rules(config)
    sha = (
        digest((ROOT / "data/lithology_rules.json").read_bytes())
        if config is RULES
        else digest(str(config).encode())
    )
    for row in rows:
        text = " ".join(
            unicodedata.normalize(
                "NFKC",
                row["raw_description"] or "",
            )
            .casefold()
            .split()
        )
        rule = config["fallback"]
        reason = rule["reason"]
        if not text:
            reason = "missing_description"
        elif uncertainty.search(text):
            reason = "uncertain_description"
        else:
            matches = [r for r in rules if re.fullmatch(r["pattern"], text)]
            if (
                len(
                    {
                        (
                            r["class"],
                            r["direction"],
                            r["material"],
                            r["confidence"],
                        )
                        for r in matches
                    }
                )
                > 1
            ):
                reason = "conflicting_rules"
            elif matches:
                rule = matches[0]
                reason = rule["reason"]
        yield validate(
            "classification",
            dict(
                row,
                normalised_description=text,
                material=rule["material"],
                permeability_class=rule["class"],
                confidence=rule["confidence"],
                rule_id=rule.get("id"),
                rules_version=config["rules_version"],
                direction=rule["direction"],
                reason=reason,
                rule_config_sha256=sha,
            ),
        )


def unmapped(rows, path):
    keys = [
        "source_id",
        "bore_id",
        "log_id",
        "from_m",
        "to_m",
        "raw_description",
        "normalised_description",
        "reason",
        "rule_id",
        "rules_version",
    ]
    with path.open("w", encoding="utf8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(keys)
        for row in rows:
            if row["permeability_class"] == "unknown":
                writer.writerow(
                    [
                        "'" + v
                        if isinstance(v, str)
                        and v.lstrip().startswith(("=", "+", "-", "@"))
                        else v
                        for v in (row[k] for k in keys)
                    ]
                )
