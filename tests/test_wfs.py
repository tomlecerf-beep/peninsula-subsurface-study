import pytest

from peninsula_study.wfs import OVERLAY, coordinate, gml, pages, query


def test_pages(fixtures):
    root = fixtures / "wfs"
    hits = (root / "hits.xml").read_bytes()
    a, b, c, repeat = [
        (root / (k + ".geojson")).read_bytes()
        for k in (
            "page_1",
            "page_2",
            "page_3",
            "repeated_page",
        )
    ]

    def run(data, limit=4):
        queue = iter(data)
        params = []

        def get(p):
            params.append(p)
            return next(queue)

        rows = pages(get, {"srsName": "EPSG:7855"}, "id", limit)
        assert [p["startIndex"] for p in params[1:-1]] == [0, 2, 4]
        return rows

    assert len(run([hits, a, b, c, hits])) == 5
    empty = b'{"type":"FeatureCollection","features":[],"crs":{"properties":{"name":"EPSG:7855"}}}'
    for batch in [
        [hits, a, repeat],
        [hits, a, empty],
        [hits, a, b, c, hits.replace(b"5", b"6")],
        [hits.replace(b"5", b"unknown")],
        [hits, b"malformed"],
    ]:
        with pytest.raises(ValueError):
            run(batch)
    with pytest.raises(ValueError):
        run([hits, a], 1)
    assert next(gml((root / "sample.gml").read_bytes()))["geometry"]["coordinates"] == [
        145,
        -38.3,
    ]
    assert coordinate(145, -38, "EPSG:4326") == [145, -38]
    with pytest.raises(ValueError):
        coordinate(-38, 145, "EPSG:4326")


def test_filter():
    fields = {"id": "uid", "code": "code", "geometry": "geom"}
    layer = {
        "name": "x:overlay",
        "formats": ["application/json"],
        "geometry": "geom",
        "fields": [{"name": x} for x in fields.values()],
    }
    mapping = {"verified": True, "fields": fields, "crs": "EPSG:7855"}
    expr = query(OVERLAY, layer, mapping)["CQL_FILTER"]
    assert (
        expr.startswith("BBOX")
        and " AND code IN " in expr
        and (expr.count("EMO") == 7)
        and ("FO" not in expr)
    )
    for change in ({"formats": []}, {"geometry": None}, {"fields": []}):
        with pytest.raises(ValueError):
            query(OVERLAY, dict(layer, **change), mapping)


def test_gml_page(fixtures):
    from peninsula_study.wfs import page

    rows = page(
        (fixtures / "wfs/sample.gml").read_bytes(), "urn:ogc:def:crs:EPSG::4326"
    )
    assert len(rows) == 1 and rows[0]["geometry"]["coordinates"] == [145, -38.3]


def test_feature_ids_allow_tied_sites_but_reject_duplicate_rows(fixtures):
    import json

    data = json.loads((fixtures / "wfs/page_1.geojson").read_bytes())
    for i, f in enumerate(data["features"]):
        f["id"] = f"row.{i}"
        f["properties"]["siteid"] = 123

    def get(params):
        return (
            b'<FeatureCollection numberMatched="2"/>'
            if "resultType" in params
            else json.dumps(data).encode()
        )

    params = {"srsName": "EPSG:7855"}
    assert len(pages(get, params, "siteid", feature_ids=True)) == 2
    with pytest.raises(ValueError, match="duplicate ID"):
        pages(get, params, "siteid")
    data["features"][1]["id"] = "row.0"
    with pytest.raises(ValueError, match="duplicate ID"):
        pages(get, params, "siteid", feature_ids=True)
