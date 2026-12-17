import pytest
from shapely import Point, box

from peninsula_study.collars import reconcile
from peninsula_study.config import BORES, load, validate
from peninsula_study.position import band, check_position, relation, sensitivity


def test_distance_classes():
    assert [band(r) for r in (0, 25, 25.1, 100, 101, 300, 301, None)] == [
        "up_to_25m",
        "up_to_25m",
        "over_25_to_100m",
        "over_25_to_100m",
        "over_100_to_300m",
        "over_100_to_300m",
        "over_300m",
        "unknown",
    ]
    emo = box(0, 0, 100, 100).difference(box(40, 40, 60, 60))
    assert relation(Point(20, 50), 20, emo) == "inside"
    assert relation(Point(20, 50), 21, emo) == "crossing"
    assert relation(Point(50, 50), 9, emo) == "outside"
    assert relation(Point(50, 50), 10, emo) == "crossing"
    assert relation(Point(0, 25), 0, emo) == "inside"
    assert relation(Point(0, 25), None, emo) == "unknown"


def test_sentinel_and_evidence():
    config = load("field_mappings")
    reviews = config[BORES]["reviews"]
    review = {
        "definition": "Synthetic accuracy metadata",
        "unit": "metres",
        "sentinels": [999],
        "documentation": "https://example.vic.gov.au/synthetic",
        "reviewed_on": "2026-01-01",
    }
    reviews.update(
        locn_acc=review,
        litho_no=dict(review, unit="count", definition="Synthetic count of entries"),
    )
    validate("field_mappings", config)
    features = [
        {
            "properties": {
                "id": str(i),
                "bore": str(i),
                "accuracy": r,
                "lithology_count": c,
            },
            "geometry": {"type": "Point", "coordinates": [x, 500]},
        }
        for i, (r, c, x) in enumerate(
            [
                (25, 1, 500),
                (100, 0, 500),
                (300, 2, 100),
                (301, 3, -500),
                (999, 999, 1),
                (None, None, 0),
            ]
        )
    ]
    collars, _, _, _ = reconcile(
        features, [], "synthetic", "a" * 64, "EPSG:7855", reviews
    )
    points = {k: Point(v["geometry"]["coordinates"]) for k, v in collars.items()}
    emo = box(0, 0, 1000, 1000)
    data = sensitivity(emo, points, collars, [], False, reviews)
    assert data["boundary"] == {"inside": 2, "crossing": 1, "outside": 1, "unknown": 2}
    assert data["shire"]["all"] == {
        "collars": 6,
        "unique_locations": 5,
        "known_lithology_count": 4,
        "positive_lithology_count": 3,
        "accessible_intervals": None,
        "continuous_4_10m": None,
        "classified_4_10m": None,
    }
    assert data["emo7"]["all"]["positive_lithology_count"] == 2
    assert data["shire"]["unknown"]["positive_lithology_count"] is None
    assert data["shire"]["over_25_to_100m"]["positive_lithology_count"] == 0
    summary = {
        "release_status": "coverage_only",
        "evidence": {"unique_collars": 6},
        "emo7": {"collars_inside": 5},
    }
    check_position(data, summary, reviews)
    with pytest.raises(ValueError, match="unreviewed"):
        check_position(data, summary, load("field_mappings")[BORES]["reviews"])
    data["boundary"]["outside"] = 10
    with pytest.raises(ValueError, match="boundary totals"):
        check_position(data, summary, reviews)
