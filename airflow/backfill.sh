#!/usr/bin/env bash
# Backfill all 25 months of retail_monthly and wait for them to finish.
set -euo pipefail
cd "$(dirname "$0")/.."
air() { docker compose exec -T airflow-scheduler airflow "$@"; }
states() {
  docker compose exec -T postgres psql -U airflow -d airflow -tAc \
    "select state || ' ' || count(*) from dag_run where dag_id = 'retail_monthly' and run_type = 'backfill' group by state"
}

air dags unpause retail_monthly
started=$(date +%s)
air backfill create --dag-id retail_monthly --from-date 2009-12-01 --to-date 2011-12-01 --max-active-runs 1
while states | grep -qE "^(queued|running)"; do sleep 20; done
echo "backfill seconds: $(( $(date +%s) - started ))"
states
