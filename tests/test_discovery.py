import pytest

from peninsula_study.discovery import capabilities, describe, xml


def test_layers(fixtures):
    root = fixtures / "wfs"
    raw = (root / "capabilities.xml").read_bytes()
    info = capabilities(raw.replace(b"test0:", b"other:"), "BORES")
    assert info["name"] == "other:bores"
    assert capabilities(raw, "boresg")["name"] == "test1:boresg"
    for key in ("ambiguous", "missing"):
        with pytest.raises(ValueError):
            capabilities((root / f"capabilities_{key}.xml").read_bytes(), "bores")
    for key in ("bores", "intervals", "boresg_collars_only"):
        d = describe((root / f"describe_{key}.xsd").read_bytes(), info, key)
        assert bool(d["geometry"]) == (key != "intervals")
    with pytest.raises(ValueError):
        xml((root / "exception.xml").read_bytes(), "FeatureCollection")
    with pytest.raises(ValueError):
        xml(b"<!DOCTYPE a><a/>", "a")


def test_annotation():
    raw = b'<schema><sequence><annotation/><element name="id" type="string"/></sequence></schema>'
    assert describe(raw, {}, "synthetic")["fields"] == [
        {"name": "id", "type": "string"}
    ]


def test_end_of_hole_and_assays_are_not_intervals(fixtures):
    root = fixtures / "wfs"
    for name in ["bores", "boresg"]:
        raw = (root / f"verification/{name}.xsd").read_bytes()
        assert not describe(raw, {}, name)["interval_candidates"]
    fields = describe((root / "describe_intervals.xsd").read_bytes(), {}, "synthetic")
    assert set(fields["interval_candidates"]) == {
        "from_m",
        "to_m",
        "text",
        "log",
        "bore",
    }
