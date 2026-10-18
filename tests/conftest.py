from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
AS_OF = datetime(2026, 10, 18, tzinfo=timezone.utc)


@pytest.fixture
def orders_contract():
    from contractguard import load_contract

    return load_contract(EXAMPLES / "contracts" / "orders.yml")


@pytest.fixture
def clean_df():
    from contractguard.io import read_data

    return read_data(EXAMPLES / "data" / "orders_clean.csv")


@pytest.fixture
def broken_df():
    from contractguard.io import read_data

    return read_data(EXAMPLES / "data" / "orders_broken.csv")


def mini(**over):
    """A small contract dict to tweak per test."""
    c = {"dataset": "t", "version": "1.0.0", "columns": [{"name": "id", "type": "integer", "nullable": False}]}
    c.update(over)
    return c


@pytest.fixture
def df_small():
    return pd.DataFrame({"id": ["1", "2", "3"]})
