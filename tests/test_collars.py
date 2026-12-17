from peninsula_study.collars import reconcile


def test_ids():

    def f(i, bore, d):
        return {
            "geometry": {"type": "Point", "coordinates": [1, 2]},
            "properties": {"id": i, "bore": bore, "depth": d},
        }

    rows = [
        f(i, b, d)
        for i, (b, d) in enumerate(
            [
                ("01", 1),
                ("01", 1),
                ("1", 2),
                ("1", 3),
                ("2", 4),
            ]
        )
    ]
    kept, bad, dup, n = reconcile(rows, rows, "a", "0" * 64, "EPSG:7855")
    assert set(kept) == {"01", "2"} and len(bad) == n == 2 and (dup == 1)
