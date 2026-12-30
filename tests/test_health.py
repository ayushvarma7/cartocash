import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ingest"))

from health import check  # noqa: E402
from load import audit, connect  # noqa: E402


def load(con, period, status, rows, minute):
    audit(con, "retail", period, "f.csv", status, rows, rows, None, 0)
    con.execute("update raw.load_audit set finished_at = ? where period = ? and status = ?",
                [datetime(2020, 1, 1) + timedelta(minutes=minute), period, status])


def failing(results):
    return {r["check"] for r in results if not r["passed"]}


def test_healthy_then_each_problem_is_caught(tmp_path):
    con = connect(tmp_path / "h.duckdb")
    for i, month in enumerate(["2011-01", "2011-02", "2011-03"]):
        load(con, month, "success", 1000, i)
    months = {"retail": {"2011-01", "2011-02", "2011-03"}}
    assert not failing(check(con, months))
    assert failing(check(con, {"retail": months["retail"] | {"2011-04"}})) == {
        "period not loaded", "fresh up to the newest landed period"}
    load(con, "2011-04", "success", 10, 5)
    load(con, "2011-02", "failed", 0, 9)
    assert failing(check(con, {"retail": months["retail"] | {"2011-04"}})) == {
        "latest load failed", "period not loaded", "unusual row count"}
