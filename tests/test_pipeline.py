"""Integration: fixtures -> warehouse -> dbt build -> MetricFlow -> independent cross-check."""
import os
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    data = tmp_path_factory.mktemp("data")
    values = {**os.environ, "CARTOCASH_DATA": str(data),
              "CARTOCASH_DB": str(data / "warehouse" / "fixture.duckdb"),
              "CARTOCASH_RESULTS": str(data / "results"), "DBT_PROFILES_DIR": "."}
    done = subprocess.run([sys.executable, str(ROOT / "tests/build_fixture.py")], env=values,
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stdout[-4000:] + done.stderr[-4000:]
    return values


def query(env, sql):
    with duckdb.connect(env["CARTOCASH_DB"], read_only=True) as con:
        return con.execute(sql).fetchall()


def test_hand_calculated_net_revenue(env):
    # sales 10 + 12 + 2.5 + 3.75 + 6 + 5 + 6.25 + 6.25 + 15 + 12 + 6 = 84.75, cancellation -2.5
    assert float(query(env, "select sum(signed_amount) from marts.fct_order_line")[0][0]) == 82.25


def test_sessions_and_funnel(env):
    rows = query(env, """select visitor_id, count(*), sum(reached_cart::int),
        sum(ordered_cart::int), sum(ordered_purchase::int)
        from marts.fct_web_session group by 1 order by 1""")
    assert rows == [(1, 1, 1, 1, 1), (2, 2, 0, 0, 0), (3, 1, 1, 1, 0), (4, 1, 1, 0, 0),
                    (5, 1, 1, 1, 0)]


def test_item_history_has_two_periods_for_the_changed_item(env):
    assert query(env, """select item_id, count(*), sum(is_current::int)
        from marts.dim_web_item_history group by 1 order by 1""") == [(11, 1, 1), (12, 2, 1)]


def test_semantic_layer_is_valid(env):
    done = subprocess.run([str(ROOT / ".venv/bin/mf"), "validate-configs"], cwd=ROOT / "dbt",
                          env=env, capture_output=True, text=True)
    assert done.returncode == 0 and "Breaking issues" not in done.stdout, done.stdout[-3000:]


def test_every_metric_matches_independent_calculation(env):
    done = subprocess.run([sys.executable, str(ROOT / "analysis/metric_crosscheck.py")], env=env,
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stdout[-4000:] + done.stderr[-2000:]
