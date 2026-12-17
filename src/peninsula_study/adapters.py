from jsonschema import ValidationError

from .config import validate
from .errors import require


def mapped(records, fields):
    for row in records:
        yield {key: row[value] for key, value in fields.items()}


def intervals(records, collars, source, namespace, sha):
    valid = []
    invalid = []
    unmatched = 0
    for row in records:
        try:
            bore = row["bore"]
            if (
                bore not in collars
                or collars[bore]["identifier_namespace"] != namespace
            ):
                unmatched += 1
                continue
            require(row["units"] == "m", "units")
            valid.append(
                validate(
                    "interval",
                    {
                        "source_id": source,
                        "source_record_id": row["id"],
                        "bore_id": bore,
                        "identifier_namespace": namespace,
                        "log_id": row["log"],
                        "from_m": float(row["top"]),
                        "to_m": float(row["bottom"]),
                        "depth_reference": row["ref"],
                        "raw_description": row["text"],
                        "original_units": row["units"],
                        "source_sha256": sha,
                        "quality_flags": [],
                    },
                )
            )
        except (ValueError, TypeError, ValidationError):
            invalid.append(row)
    return (valid, invalid, unmatched)
