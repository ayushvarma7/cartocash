"""Daily check of failed loads, missing periods and unusual volumes. A failure raises an alert."""
from datetime import datetime, timezone

from airflow.sdk import DAG

from cartocash_common import HOME, PYTHON, step

with DAG("pipeline_health", schedule="@daily", catchup=False,
         start_date=datetime(2026, 1, 1, tzinfo=timezone.utc)):
    step("health", f"{PYTHON} {HOME}/ingest/health.py --no-report", writer=True, retries=0)
