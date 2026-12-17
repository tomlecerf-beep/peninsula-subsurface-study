import csv
from peninsula_study.adapters import intervals, mapped


def test_bad(fixtures):
    with (fixtures / 'research/invalid_intervals.csv').open() as f:
        good, bad, n = intervals(
            csv.DictReader(f),
            {'B001': {'identifier_namespace': 'x'}},
            'source',
            'x',
            'a' * 64,
        )
    assert len(bad) == 4 and (not good) and (not n)
    assert list(mapped([{'x': '001'}], {'id': 'x'})) == [{'id': '001'}]
