"""Shared task definitions. Every task that opens DuckDB for writing uses the one-slot pool."""
import json
import logging
import os
import urllib.request
from datetime import datetime, timedelta, timezone

from airflow.providers.standard.operators.bash import BashOperator

HOME = "/opt/cartocash"
PYTHON = "/opt/dbt-venv/bin/python"
DBT = f"cd {HOME}/dbt && /opt/dbt-venv/bin/dbt"
CLI = f"{PYTHON} {HOME}/ingest/cli.py"


def alert_on_failure(context: dict) -> None:
    """Record a failed task, and post it to ALERT_WEBHOOK_URL when one is configured."""
    task = context["task_instance"]
    message = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "dag": task.dag_id, "task": task.task_id, "run": context["run_id"],
               "error": str(context.get("exception"))[:300]}
    with open(f"{HOME}/data/alerts.jsonl", "a") as handle:
        handle.write(json.dumps(message) + "\n")
    url = os.environ.get("ALERT_WEBHOOK_URL")
    if url:
        try:
            body = json.dumps({"text": json.dumps(message)}).encode()
            request = urllib.request.Request(url, body, {"Content-Type": "application/json"})
            urllib.request.urlopen(request, timeout=10)
        except OSError:
            logging.exception("alert webhook failed")


def step(task_id: str, command: str, writer: bool = False, retries: int = 1) -> BashOperator:
    extra = {"pool": "duckdb_writer"} if writer else {}
    return BashOperator(task_id=task_id, bash_command=command, retries=retries,
                        retry_delay=timedelta(seconds=30),
                        on_failure_callback=alert_on_failure, **extra)


def pipeline(kind: str, period: str, dbt_selection: str) -> None:
    """land -> validate -> load raw -> dbt build -> publish -> export"""
    land = step("land", f"{CLI} land-{kind} {period}")
    validate_command = (f"{CLI} validate-retail {period}" if kind == "retail"
                        else f"{CLI} land-web {period}")
    # a bad file will not fix itself, so no retry; writer because a rejection is recorded
    validate = step("validate", validate_command, writer=True, retries=0)
    load = step("load_raw", f"{CLI} load-{kind} {period}", writer=True)
    build = step("dbt_build",
                 f"{DBT} build --profiles-dir . {dbt_selection} --exclude-resource-type unit_test",
                 writer=True)
    publish = step("publish", f"{PYTHON} {HOME}/ingest/publish.py", writer=True)
    export = step("export", f"{PYTHON} {HOME}/dashboard/export.py", writer=True)
    land >> validate >> load >> build >> publish >> export
