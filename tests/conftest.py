import os
from pathlib import Path

import pytest

os.environ["PROJ_NETWORK"] = "OFF"


@pytest.fixture
def fixtures():
    return Path(__file__).parent / "fixtures"


@pytest.fixture
def offline_env(tmp_path):
    """Extend pytest's socket guard to child Python interpreters."""
    (tmp_path / "sitecustomize.py").write_text(
        "from pytest_socket import disable_socket\ndisable_socket()\n"
    )

    source = Path(__file__).resolve().parents[1] / "src"
    return {**os.environ, "PYTHONPATH": os.pathsep.join([str(tmp_path), str(source)])}
