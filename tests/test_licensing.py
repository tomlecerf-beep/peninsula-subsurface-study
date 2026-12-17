from peninsula_study.licensing import CORE, approve


def test_lineage():
    approve(CORE, "publication")
    for key in [
        "elvis_dem_lidar",
        "unknown",
        "wmis_groundwater",
        "vvg_catalogue_dtw",
        "x",
    ]:
        try:
            approve(["x"], "publication", {"x": ["y"], "y": [key]})
        except ValueError:
            continue
        raise AssertionError(key)
