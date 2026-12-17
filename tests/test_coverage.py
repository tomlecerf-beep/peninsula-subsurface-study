from peninsula_study.coverage import pct, spatial


def test_percent():
    assert pct(0, 0) is None and pct(1, 3) == 33.33


def test_grid():
    from shapely import Point, box

    points = {"a": Point(250, 250), "b": Point(250, 250)}
    s = spatial(box(0, 0, 500, 500), points, set(points))
    assert s["occupied_grid_cells"] == 1 and s["intersecting_grid_cells"] == 4
    assert s["emo7_area_within_500m_pct"] == 100
    assert s == spatial(box(0, 0, 500, 500), {"a": points["a"]}, {"a"})
