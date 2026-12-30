"""A month reloaded with corrected rows: the incremental build must equal a full refresh."""
import shutil
import subprocess
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
TOTALS = "select count(*), sum(signed_amount) from marts.fct_order_line"


def totals(env):
    with duckdb.connect(env["CARTOCASH_DB"], read_only=True) as con:
        return con.execute(TOTALS).fetchone()


def dbt(env, *extra):
    subprocess.run([str(ROOT / ".venv/bin/dbt"), "run", "--select", "+fct_order_line",
                    "--profiles-dir", ".", *extra], cwd=ROOT / "dbt", env=env, check=True,
                   capture_output=True)


def test_reloaded_month_matches_full_refresh(env, tmp_path):
    # work on a copy so other tests keep the original warehouse (same file name: same catalog)
    copy = tmp_path / Path(env["CARTOCASH_DB"]).name
    shutil.copyfile(env["CARTOCASH_DB"], copy)
    env = {**env, "CARTOCASH_DB": str(copy)}
    before = totals(env)
    with duckdb.connect(str(copy)) as con:
        month = con.execute("select max(load_month) from marts.fct_order_line "
                            "where line_type = 'sale'").fetchone()[0]
        # a corrected file for that month: every quantity doubled, loaded later
        con.execute("""update raw.retail_lines set
            loaded_at = (select max(loaded_at) from raw.retail_lines) + interval 1 hour,
            quantity = cast(cast(quantity as integer) * 2 as varchar)
            where load_month = ?""", [month])
    dbt(env)
    incremental = totals(env)
    dbt(env, "--full-refresh")
    assert incremental == totals(env)
    assert incremental[1] != before[1]
