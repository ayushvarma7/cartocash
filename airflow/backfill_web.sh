#!/usr/bin/env bash
# Backfill every day of the web events and wait for the runs to finish.
set -euo pipefail
cd "$(dirname "$0")/.."
air() { docker compose exec -T airflow-scheduler airflow "$@"; }
states() {
  docker compose exec -T postgres psql -U airflow -d airflow -tAc \
    "select state || ' ' || count(*) from dag_run where dag_id = 'web_daily' and run_type = 'backfill' group by state"
}

air dags unpause web_daily
started=$(date +%s)
air backfill create --dag-id web_daily --from-date 2015-05-03 --to-date 2015-09-16 --max-active-runs 1
while states | grep -qE "^(queued|running)"; do sleep 20; done
echo "backfill seconds: $(( $(date +%s) - started ))"
states
