from peninsula_study.config import ROOT, load, run_path


def test_configs():
    for p in (ROOT / 'data').glob('*.json'):
        load(p.stem)
    for name in ('..', 'a/b', '', '/tmp'):
        try:
            run_path(ROOT, name)
        except ValueError:
            continue
        raise AssertionError(name)
