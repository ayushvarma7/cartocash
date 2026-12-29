"""Shared task definitions. Every task that opens DuckDB for writing uses the one-slot pool."""
from datetime import timedelta

from airflow.providers.standard.operators.bash import BashOperator

HOME = "/opt/cartocash"
PYTHON = "/opt/dbt-venv/bin/python"
DBT = f"cd {HOME}/dbt && /opt/dbt-venv/bin/dbt"
CLI = f"{PYTHON} {HOME}/ingest/cli.py"


def step(task_id: str, command: str, writer: bool = False, retries: int = 1) -> BashOperator:
    extra = {"pool": "duckdb_writer"} if writer else {}
    return BashOperator(task_id=task_id, bash_command=command, retries=retries,
                        retry_delay=timedelta(seconds=30), **extra)


def pipeline(kind: str, period: str, dbt_selection: str) -> None:
    """land -> validate -> load raw -> dbt build -> publish -> export"""
    land = step("land", f"{CLI} land-{kind} {period}")
    validate_command = (f"{CLI} validate-retail {period}" if kind == "retail"
                        else f"{CLI} land-web {period}")
    validate = step("validate", validate_command, retries=0)  # a bad file will not fix itself
    load = step("load_raw", f"{CLI} load-{kind} {period}", writer=True)
    build = step("dbt_build",
                 f"{DBT} build --profiles-dir . {dbt_selection} --exclude-resource-type unit_test",
                 writer=True)
    publish = step("publish", f"{PYTHON} {HOME}/ingest/publish.py", writer=True)
    export = step("export", f"{PYTHON} {HOME}/dashboard/export.py", writer=True)
    land >> validate >> load >> build >> publish >> export
