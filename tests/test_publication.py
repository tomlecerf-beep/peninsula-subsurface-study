import json

from jsonschema import ValidationError

from peninsula_study.validation import check


def test_reject(fixtures):
    s = json.loads((fixtures / "expected/full_summary.json").read_bytes())
    for target, key, value in [
        (s, "bore_id", "001"),
        (s["contacts"], "candidate_contacts", 4),
        (s["region"], "area_km2", float("nan")),
        (s["emo7"], "collars_inside", 100),
        (s["sources"][0], "id", "elvis_dem_lidar"),
    ]:
        old = target.get(key)
        target[key] = value
        try:
            check(s)
        except (ValidationError, ValueError):
            if key == "bore_id":
                del target[key]
            else:
                target[key] = old
            continue
        raise AssertionError(key)
