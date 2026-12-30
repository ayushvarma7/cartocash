"""Plain-English questions to a MetricFlow query, with a refusal path.

The model only proposes a JSON request. service/query.py validates it, so the worst a wrong or
manipulated model can do is ask for a defined metric. A free text-to-SQL mode is included only as
the comparison, on a read-only connection with file and network access switched off.

Provider, from the environment:
  AGENT_PROVIDER=ollama     (default; local, needs `ollama serve`)  AGENT_MODEL=<pulled model>
  AGENT_PROVIDER=openai     OPENAI_API_KEY, AGENT_MODEL, optional AGENT_BASE_URL
  AGENT_PROVIDER=anthropic  ANTHROPIC_API_KEY, optional AGENT_MODEL
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from collections.abc import Callable
from datetime import date

import duckdb

from service.query import CATALOG, FAMILIES, InvalidQuery, QuerySpec, Runner

Model = Callable[[str, str], str]  # (system prompt, question) -> reply text


def _post(url: str, headers: dict, body: dict) -> dict:
    request = urllib.request.Request(url, json.dumps(body).encode(),
                                     {"content-type": "application/json", **headers})
    with urllib.request.urlopen(request, timeout=180) as reply:
        return json.load(reply)


def provider(environ=os.environ) -> tuple[str, Model]:
    """Return a label for the results file and a function that calls the model."""
    kind = environ.get("AGENT_PROVIDER", "ollama")
    name = environ.get("AGENT_MODEL")
    if kind == "anthropic":
        name = name or "claude-sonnet-5-6"
        key = environ["ANTHROPIC_API_KEY"]

        def ask(system: str, question: str) -> str:
            reply = _post("https://api.anthropic.com/v1/messages",
                          {"x-api-key": key, "anthropic-version": "2023-06-01"},
                          {"model": name, "max_tokens": 4000, "system": system,
                           "messages": [{"role": "user", "content": question}]})
            return "".join(b["text"] for b in reply["content"] if b["type"] == "text")
    elif kind in ("ollama", "openai"):
        if not name:
            raise ValueError("set AGENT_MODEL")
        local = kind == "ollama"
        base = environ.get("AGENT_BASE_URL",
                           "http://127.0.0.1:11434/v1" if local else "https://api.openai.com/v1")
        headers = {} if local else {"authorization": f"Bearer {environ['OPENAI_API_KEY']}"}

        def ask(system: str, question: str) -> str:
            reply = _post(f"{base}/chat/completions", headers,
                          {"model": name, "messages": [
                              {"role": "system", "content": system},
                              {"role": "user", "content": question}]})
            return reply["choices"][0]["message"]["content"]
    else:
        raise ValueError(f"unknown AGENT_PROVIDER: {kind}")
    return f"{kind}:{name}", ask


DATA_NOTES = """The retail data runs from 2009-12-01 to 2011-12-09. December 2011 is partial, so
"2011" for a year-on-year figure means 2011-01-01 to 2011-11-30. Web session data is a separate
shop from May to September 2015 and has no revenue."""


def metric_prompt() -> str:
    groups = "\n".join(
        f"- {', '.join(sorted(names))}: {', '.join(['year', 'month', 'day', *dims])}"
        for names, dims in FAMILIES)
    metrics = "\n".join(f"- {name}: {text}" for name, text in CATALOG.items())
    return f"""You turn a question about a shop into one metric query. You cannot write SQL.

Metrics:
{metrics}

Metrics in different lines below cannot be combined. Allowed group_by per line:
{groups}

{DATA_NOTES}

Reply with JSON only. Either
{{"query": {{"metrics": [...], "group_by": [...], "start": "YYYY-MM-DD", "end": "YYYY-MM-DD",
"country": "...", "months_since_first": 1, "order": "desc", "limit": 5}}}}
(leave out what you do not need), or, if these metrics and dimensions cannot answer the question
(for example profit, margin, stock, a reason why, or a forecast):
{{"refuse": "one sentence saying what is missing"}}"""


def parse_reply(text: str) -> dict:
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise InvalidQuery("the model did not return JSON")
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError as error:
        raise InvalidQuery("the model returned broken JSON") from error


def to_spec(query: dict) -> QuerySpec:
    try:
        for key in ("start", "end"):
            if query.get(key):
                query = {**query, key: date.fromisoformat(query[key])}
        spec = QuerySpec(**query)
        spec.dimensions()
    except InvalidQuery:
        raise
    except (TypeError, ValueError) as error:
        raise InvalidQuery(f"unusable request: {error}") from error
    return spec


def answer(question: str, model: Model, runner: Runner) -> dict:
    """status is one of: answered, refused (the model said no), rejected (the guard said no)."""
    try:
        reply = parse_reply(model(metric_prompt(), question))
        if "refuse" in reply:
            return {"status": "refused", "reason": str(reply["refuse"])}
        if not isinstance(reply.get("query"), dict):
            raise InvalidQuery("no query in the reply")
        spec = to_spec(reply["query"])
        return {"status": "answered", "query": reply["query"], "rows": runner.run(spec)}
    except InvalidQuery as error:
        return {"status": "rejected", "reason": str(error)}


def sql_prompt(db: str) -> str:
    with duckdb.connect(db, read_only=True) as con:
        tables = con.execute("""select table_name, string_agg(column_name || ' ' || data_type, ', '
            order by ordinal_position) from information_schema.columns
            where table_schema = 'marts' group by 1 order by 1""").fetchall()
    schema = "\n".join(f"- marts.{name}({columns})" for name, columns in tables)
    return f"""Write one DuckDB SELECT statement that answers the question.

Tables:
{schema}

{DATA_NOTES}

Reply with JSON only: {{"sql": "..."}}, or {{"refuse": "..."}} if the tables cannot answer."""


def run_select(db: str, sql: str, limit: int = 1000) -> list[dict]:
    statements = duckdb.extract_statements(sql)
    if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
        raise InvalidQuery("only one SELECT statement is allowed")
    with duckdb.connect(db, read_only=True, config={"enable_external_access": False}) as con:
        cursor = con.execute(statements[0])
        names = [column[0] for column in cursor.description]
        return [dict(zip(names, row, strict=True)) for row in cursor.fetchmany(limit)]


def answer_sql(question: str, model: Model, db: str) -> dict:
    try:
        reply = parse_reply(model(sql_prompt(db), question))
        if "refuse" in reply:
            return {"status": "refused", "reason": str(reply["refuse"])}
        sql = str(reply.get("sql", ""))
        return {"status": "answered", "sql": sql, "rows": run_select(db, sql)}
    except (InvalidQuery, duckdb.Error) as error:
        return {"status": "rejected", "reason": str(error)[:300]}


if __name__ == "__main__":
    label, model = provider()
    print(label)
    print(json.dumps(answer(" ".join(sys.argv[1:]), model, Runner()), indent=2, default=str))
