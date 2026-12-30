"""The API accepts only defined metrics and dimensions, and answers match the warehouse."""
from concurrent.futures import ThreadPoolExecutor

import duckdb
import pytest
from fastapi.testclient import TestClient

from service.api import app, runner
from service.query import InvalidQuery, QuerySpec, Runner


class NoData:
    def run(self, spec):
        spec.dimensions()
        return []


@pytest.fixture
def client():
    app.dependency_overrides[runner] = NoData
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.mark.parametrize("body", [
    {"metrics": ["profit"]},
    {"metrics": []},
    {"metrics": ["net_revenue", "sessions"]},
    {"metrics": ["net_revenue"], "group_by": ["category"]},
    {"metrics": ["net_revenue"], "group_by": ["month", "year"]},
    {"metrics": ["net_revenue"], "sql": "drop table marts.fct_order"},
    {"metrics": ["net_revenue"], "start": "2011-02-01", "end": "2011-01-01"},
    {"metrics": ["net_revenue"], "limit": 100000},
    {"metrics": ["retention_rate"]},
    {"metrics": ["sessions"], "country": "France"},
])
def test_bad_requests_are_refused(client, body):
    assert client.post("/query", json=body).status_code == 422


def test_catalog_lists_the_metrics(client):
    assert "net_revenue" in client.get("/metrics").json()


@pytest.fixture(scope="module")
def real(env):
    return Runner(env["CARTOCASH_DB"])


def test_answer_matches_the_warehouse(env, real):
    with duckdb.connect(env["CARTOCASH_DB"], read_only=True) as con:
        expected = float(con.execute("select sum(signed_amount) from marts.fct_order_line")
                         .fetchone()[0])
    assert real.run(QuerySpec(["net_revenue"])) == [{"net_revenue": pytest.approx(expected)}]


def test_a_country_that_is_not_in_the_data_is_refused(real):
    with pytest.raises(InvalidQuery):
        real.run(QuerySpec(["net_revenue"], country="x' or '1'='1"))


def test_parallel_queries_do_not_hit_the_file_lock(real):
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda _: real.run(QuerySpec(["orders"])), range(4)))
    assert all(result == results[0] for result in results)
