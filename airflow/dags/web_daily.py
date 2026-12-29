"""One run per logical day of the web events."""
from datetime import datetime, timezone

from airflow.sdk import DAG

from cartocash_common import pipeline

with DAG("web_daily", schedule="@daily", catchup=False, max_active_runs=1,
         start_date=datetime(2015, 5, 3, tzinfo=timezone.utc),
         end_date=datetime(2015, 9, 18, tzinfo=timezone.utc)) as dag:
    pipeline("web", "{{ logical_date.strftime('%Y-%m-%d') }}", "--select tag:web dim_date")
