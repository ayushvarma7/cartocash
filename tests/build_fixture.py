"""Build the whole warehouse from the fixtures into $CARTOCASH_DATA (run as a script)."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "ingest"), str(ROOT / "tests" / "fixtures")]

import pandas as pd  # noqa: E402

from common import DATA, RETAIL_LANDING, WEB_LANDING  # noqa: E402
from load import connect, load_retail_month, load_web_day  # noqa: E402
from make_web import write  # noqa: E402
from split import split_months  # noqa: E402
from split_web import split_web  # noqa: E402


def main() -> None:
    assert "CARTOCASH_DATA" in os.environ, "refusing to write fixtures into the real data folder"
    frame = pd.read_csv(ROOT / "tests/fixtures/retail.csv", parse_dates=["invoice_date"],
                        dtype={"invoice": str, "stock_code": str, "customer_id": "Int64"})
    manifest = split_months(frame, RETAIL_LANDING)
    write(DATA / "web_fixture")
    web = split_web(DATA / "web_fixture", "fixture", WEB_LANDING)
    con = connect()
    for month in sorted(manifest):
        load_retail_month(month, con)
    for day in sorted(web["days"]):
        load_web_day(day, con)
    con.close()
    subprocess.run([str(ROOT / ".venv/bin/dbt"), "build", "--profiles-dir", ".",
                    "--full-refresh"], cwd=ROOT / "dbt", check=True)


if __name__ == "__main__":
    main()
