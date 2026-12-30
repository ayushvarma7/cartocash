#!/usr/bin/env bash
# Break one month's file, run it, and check that an alert is written and health turns red.
set -euo pipefail
cd "$(dirname "$0")/.."
air() { docker compose exec -T airflow-scheduler airflow "$@"; }
file=data/landing/retail/retail_2010-07.csv
cp "$file" "$file.bak"
trap 'mv -f "$file.bak" "$file" 2>/dev/null || true' EXIT
rm -f data/alerts.jsonl
.venv/bin/python -c "import csv,sys; r=list(csv.reader(open('$file.bak'))); i=r[0].index('price'); csv.writer(open('$file','w')).writerows([x[:i]+x[i+1:] for x in r])"
wait_for() {  # dag run_id
  for _ in $(seq 90); do
    state=$(docker compose exec -T postgres psql -U airflow -d airflow -tAc \
      "select state from dag_run where dag_id='$1' and run_id='$2'")
    case "$state" in success|failed) echo "$state"; return ;; esac
    sleep 5
  done
  echo timeout
}
for dag in retail_monthly pipeline_health; do air dags unpause "$dag" >/dev/null; done
air dags trigger retail_monthly --run-id drill_bad --logical-date 2010-07-01T12:00:00+00:00 >/dev/null
bad=$(wait_for retail_monthly drill_bad)
air dags trigger pipeline_health --run-id drill_red >/dev/null
red=$(wait_for pipeline_health drill_red)
mv -f "$file.bak" "$file"
air dags trigger retail_monthly --run-id drill_fixed --logical-date 2010-07-01T13:00:00+00:00 >/dev/null
fixed=$(wait_for retail_monthly drill_fixed)
air dags trigger pipeline_health --run-id drill_green >/dev/null
green=$(wait_for pipeline_health drill_green)
BAD=$bad RED=$red FIXED=$fixed GREEN=$green .venv/bin/python - <<'PY'
import json, os, sys
sys.path.insert(0, "analysis")
from record import save_json
alerts = [json.loads(line) for line in open("data/alerts.jsonl")]
states = {k.lower(): os.environ[k] for k in ("BAD", "RED", "FIXED", "GREEN")}
alerted = sorted({f"{a['dag']}.{a['task']}" for a in alerts})
passed = (states == {"bad": "failed", "red": "failed", "fixed": "success", "green": "success"}
          and {"retail_monthly.validate", "pipeline_health.health"} <= set(alerted))
save_json("alert_drill.json", {"bad_file_run": states["bad"], "health_after_bad_file": states["red"],
    "run_after_fix": states["fixed"], "health_after_fix": states["green"],
    "alerts_written_for": alerted, "passed": passed})
print(open("results/alert_drill.json").read())
sys.exit(0 if passed else 1)
PY
