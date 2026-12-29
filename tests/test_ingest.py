import csv
import json

import pandas as pd
import pytest

from common import RETAIL_FILE_COLUMNS
from load import connect, load_retail_month
from split import split_months
from validate import ValidationError


def workbook():
    return pd.DataFrame({
        "invoice": ["1", "1", "C2"], "stock_code": ["10001", "10001", "10001"],
        "description": ["MUG", "MUG", "MUG"], "quantity": [2, 2, -1],
        "invoice_date": pd.to_datetime(["2010-01-31 23:59:00", "2010-01-31 23:59:00",
                                        "2010-02-01 00:00:00"]),
        "price": [1.5, 1.5, 1.5], "customer_id": pd.array([7, 7, None], dtype="Int64"),
        "country": ["France"] * 3, "source_sheet": ["a"] * 3,
    })


def test_split_keeps_every_row_and_sheet(tmp_path):
    manifest = split_months(workbook(), tmp_path)
    assert {k: v["rows"] for k, v in manifest.items()} == {"2010-01": 2, "2010-02": 1}
    assert manifest["2010-01"]["sheets"] == {"a": 2}
    assert manifest["2010-01"]["control_total"] == 6.0


def test_rerun_replaces_the_month(tmp_path):
    split_months(workbook(), tmp_path)
    con = connect(tmp_path / "w.duckdb")
    for _ in range(3):
        load_retail_month("2010-01", con, tmp_path)
    assert con.execute("select count(*) from raw.retail_lines").fetchone()[0] == 2


def test_missing_column_never_reaches_raw(tmp_path):
    split_months(workbook(), tmp_path)
    path = tmp_path / "retail_2010-01.csv"
    with open(path, newline="") as handle:
        rows = list(csv.reader(handle))
    drop = RETAIL_FILE_COLUMNS.index("price")
    with open(path, "w", newline="") as handle:
        csv.writer(handle).writerows([r[:drop] + r[drop + 1:] for r in rows])
    con = connect(tmp_path / "w.duckdb")
    with pytest.raises(ValidationError, match="missing column"):
        load_retail_month("2010-01", con, tmp_path)
    assert con.execute("select count(*) from raw.retail_lines").fetchone()[0] == 0
    assert con.execute("select status from raw.load_audit").fetchall() == [("failed",)]


def test_changed_file_fails_checksum(tmp_path):
    split_months(workbook(), tmp_path)
    path = tmp_path / "retail_2010-02.csv"
    path.write_text(path.read_text().replace("MUG", "CUP"))
    with pytest.raises(ValidationError, match="checksum"):
        load_retail_month("2010-02", connect(tmp_path / "w.duckdb"), tmp_path)


def test_row_count_mismatch_fails(tmp_path):
    split_months(workbook(), tmp_path)
    manifest = json.loads((tmp_path / "manifest.json").read_text())
    manifest["2010-02"]["rows"] = 5
    (tmp_path / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ValidationError, match="manifest says 5"):
        load_retail_month("2010-02", connect(tmp_path / "w.duckdb"), tmp_path)
