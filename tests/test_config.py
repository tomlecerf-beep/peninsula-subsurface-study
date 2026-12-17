from peninsula_study.config import ROOT, load, run_path


def test_configs():
    for p in (ROOT / "data").glob("*.json"):
        load(p.stem)
    for name in ("..", "a/b", "", "/tmp"):
        try:
            run_path(ROOT, name)
        except ValueError:
            continue
        raise AssertionError(name)


def test_schema_command(offline_env):
    import subprocess
    import sys

    result = subprocess.run(
        [sys.executable, "-m", "peninsula_study.config"],
        env=offline_env,
        capture_output=True,
        check=True,
    )
    assert b"Validated all schemas" in result.stdout
