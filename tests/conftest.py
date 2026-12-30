"""A warehouse built once from the fixtures, shared by the integration tests."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="session")
def env(tmp_path_factory):
    data = tmp_path_factory.mktemp("data")
    values = {**os.environ, "CARTOCASH_DATA": str(data),
              "CARTOCASH_DB": str(data / "warehouse" / "fixture.duckdb"),
              "CARTOCASH_RESULTS": str(data / "results"), "DBT_PROFILES_DIR": "."}
    done = subprocess.run([sys.executable, str(ROOT / "tests/build_fixture.py")], env=values,
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stdout[-4000:] + done.stderr[-4000:]
    return values
