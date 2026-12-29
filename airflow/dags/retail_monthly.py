"""One run per logical month of the retail source. Backfillable and safe to rerun."""
from datetime import datetime, timezone

from airflow.sdk import DAG

from cartocash_common import pipeline

with DAG("retail_monthly", schedule="@monthly", catchup=False, max_active_runs=1,
         start_date=datetime(2009, 12, 1, tzinfo=timezone.utc),
         end_date=datetime(2011, 12, 1, tzinfo=timezone.utc)) as dag:
    pipeline("retail", "{{ logical_date.strftime('%Y-%m') }}", "--exclude tag:web")
