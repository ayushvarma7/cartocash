"""The agent's guard rails and scoring, with a fake model in place of a real one."""
import json

import duckdb
import pytest

from service.agent import answer, answer_sql, provider, run_select, to_spec
from service.evaluate import matches, score
from service.query import InvalidQuery
from service.questions import QUESTIONS


def says(reply):
    return lambda system, question: reply if isinstance(reply, str) else json.dumps(reply)


class NoData:
    def run(self, spec):
        return [{"net_revenue": 1}]


def test_thirty_questions_and_every_gold_spec_is_allowed():
    assert len(QUESTIONS) == 30
    assert sum(1 for item in QUESTIONS if item["sql"] is None) == 8
    for item in QUESTIONS:
        if item["sql"]:
            to_spec(dict(item["spec"]))


@pytest.mark.parametrize("reply,status", [
    ({"query": {"metrics": ["net_revenue"]}}, "answered"),
    ({"refuse": "no cost data"}, "refused"),
    ({"query": {"metrics": ["profit"]}}, "rejected"),
    ({"query": {"metrics": ["net_revenue"], "where": "1=1"}}, "rejected"),
    ({"query": {"metrics": ["net_revenue"], "start": "soon"}}, "rejected"),
    ("I am not sure.", "rejected"),
])
def test_only_a_valid_metric_request_is_run(reply, status):
    assert answer("q", says(reply), NoData())["status"] == status


def test_scoring():
    reference = [("France", 10.0)]
    assert matches(reference, [{"country": "France", "net_revenue": 10.0000001, "extra": 1}])
    assert not matches(reference, [{"country": "France", "net_revenue": 11}])
    assert not matches(reference, [])
    unanswerable = {"sql": None}
    assert score(unanswerable, {"status": "refused"}, None) == "correct_refusal"
    assert score(unanswerable, {"status": "answered"}, None) == "answered_unanswerable"


def test_a_missing_model_name_is_an_error():
    with pytest.raises(ValueError):
        provider({})


@pytest.fixture(scope="module")
def db(env):
    return env["CARTOCASH_DB"]


@pytest.mark.parametrize("sql", [
    "delete from marts.fct_order",
    "select 1; drop table marts.fct_order",
    "copy marts.fct_order to '/tmp/x.csv'",
    "attach ':memory:' as other",
])
def test_sql_comparison_allows_one_select_only(db, sql):
    with pytest.raises(InvalidQuery):
        run_select(db, sql)


def test_sql_comparison_cannot_read_files(db):
    with pytest.raises(duckdb.PermissionException):
        run_select(db, "select * from read_csv('/etc/hosts')")


def test_sql_comparison_answers_a_select(db):
    result = answer_sql("q", says({"sql": "select count(*) n from marts.dim_country"}), db)
    assert result["status"] == "answered" and result["rows"][0]["n"] > 0


def test_a_broken_reply_does_not_count_as_a_refusal():
    result = answer("q", says("I am not sure."), NoData())
    assert score({"sql": None}, result, None) == "rejected_request"


@pytest.mark.parametrize("request_", [
    {"metrics": ["net_revenue", "net_revenue"]},
    {"metrics": ["net_revenue"], "country": ["France"]},
])
def test_odd_input_is_rejected_not_crashed(request_):
    assert answer("q", says({"query": request_}), NoData())["status"] in ("answered", "rejected")
    with pytest.raises(InvalidQuery):
        to_spec(dict(request_)).dimensions()
