"""The Snowflake statements are checked as text only: there is no account to run them on."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ingest"))

from common import RETAIL_FILE_COLUMNS  # noqa: E402
from snowflake_load import month_sql  # noqa: E402


def test_a_month_is_replaced_not_appended():
    put, (delete, copy) = month_sql("2011-11", "/x/retail_2011-11.csv", "retail_2011-11.csv")
    assert put.startswith("put 'file:///x/retail_2011-11.csv'")
    assert "load_month = '2011-11-01'" in delete
    assert "force = true" in copy
    assert f"${len(RETAIL_FILE_COLUMNS)}," in copy
