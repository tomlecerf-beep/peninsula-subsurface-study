import os
from pathlib import Path
import pytest
os.environ['PROJ_NETWORK'] = 'OFF'


@pytest.fixture
def fixtures():
    return Path(__file__).parent / 'fixtures'
