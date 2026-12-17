import json
import os
import subprocess
import sys
from pathlib import Path
import pytest
from peninsula_study.publication import FILES, promote
ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize('mode', ['coverage', 'full'])
def test_pipeline(mode, fixtures, tmp_path):
    (tmp_path / 'sitecustomize.py').write_text('from pytest_socket import disable_socket\ndisable_socket()\n')

    def run(folder, extra):
        for script in sorted((ROOT / 'scripts').glob('0*.py')):
            subprocess.run(
                [
                    sys.executable,
                    str(script),
                    '--run-id',
                    'synthetic',
                    '--work-dir',
                    str(folder),
                    '--offline',
                    '--mode',
                    mode,
                    *extra,
                ],
                env=dict(os.environ, PYTHONPATH=str(tmp_path)),
                check=True,
            )
        return {k: (folder / 'synthetic/bundle' / k).read_bytes() for k in FILES}
    original = run(tmp_path, ['--fixture-dir', str(fixtures)])
    assert original == run(tmp_path / 'repeat', ['--replay-dir', str(tmp_path / 'synthetic')])
    expected = fixtures / 'expected'
    assert original[FILES[0]] == (expected / (mode + '_summary.json')).read_bytes()
    if mode == 'full':
        assert original[FILES[1]] == (expected / 'audit_report.md').read_bytes()
        p = json.loads(original[FILES[2]])
        assert {k: p[k] for k in [
            'snapshot',
            'started',
            'ended',
        ]} | dict(sources=[dict(id=r['id'], count=r['count']) for r in p['sources']]) == json.loads((expected / 'provenance.json').read_bytes())
    dest = tmp_path / 'new'

    def fail(src, target):
        if target.name == 'audit_report.md':
            raise OSError('disk')
        os.replace(src, target)
    with pytest.raises(OSError):
        promote(dest, original, fail)
    assert not any(((dest / k).exists() for k in FILES))
    for scenario in ('licence_failure', 'incomplete_fetch'):
        from peninsula_study.cli import main
        with pytest.raises(ValueError):
            main(
                1,
                [
                    '--run-id',
                    scenario,
                    '--work-dir',
                    str(tmp_path),
                    '--fixture-dir',
                    str(fixtures),
                    '--scenario',
                    scenario,
                    '--mode',
                    'coverage',
                ],
            )
        assert not (tmp_path / scenario / 'bundle').exists()
