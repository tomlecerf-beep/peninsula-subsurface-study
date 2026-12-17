import json

import pytest
from shapely import Point, box

from peninsula_study.geometry import assign, polygons, project, regions


def test_boundaries(fixtures):
    repair = []
    invalid = json.loads((fixtures / "spatial/invalid_geometry.geojson").read_bytes())
    assert next(polygons(invalid["features"], "EPSG:7855", set(), repair))[1].is_valid
    assert len(repair) == 1
    with pytest.raises(ValueError):
        project({}, None, set())
    for polygons_ in ([], [({"name": "Mornington Peninsula"}, box(0, 0, 1, 1))]):
        with pytest.raises(ValueError):
            regions(polygons_, [], [])
    emo = box(0, 0, 10, 10).difference(box(2, 2, 4, 4))
    ins, boundary, assigned = assign(
        {"a": Point(0, 0), "b": Point(5, 1), "c": Point(3, 3)},
        emo,
        {"w": ("W", box(0, 0, 5, 10)), "e": ("E", box(5, 0, 10, 10))},
    )
    assert (
        ins == {"a", "b"}
        and boundary == {"a"}
        and (assigned == {"w": {"a"}, "e": set()})
    )
