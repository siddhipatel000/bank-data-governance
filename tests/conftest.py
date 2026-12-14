"""Run `python src/run_all.py` before pytest."""
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from settings import DB_PATH, REPORTS  # noqa: E402


@pytest.fixture(scope="session")
def con():
    return sqlite3.connect(DB_PATH)


@pytest.fixture(scope="session")
def report():
    return lambda name: pd.read_csv(REPORTS / f"{name}.csv")
