PY := .venv/bin/python
DBT := cd dbt && ../.venv/bin/dbt
PYTHON312 ?= python3.12

.PHONY: setup test download land web web-real load build all publish export charts crosscheck \
	tieout analysis experiment airflow-up backfill airflow-down docs forecast api agent-check agent-eval stream-up stream-drill stream-down health alert-drill

setup:
	$(PYTHON312) -m venv .venv
	.venv/bin/pip install -q --upgrade pip
	.venv/bin/pip install -q -r requirements.txt

test:
	.venv/bin/pytest -q

download:
	$(PY) ingest/download.py

land: download
	$(PY) ingest/split.py

web:            ## real Retailrocket files if present in data/retailrocket, else generated events
	test -f data/retailrocket/events.csv || $(PY) ingest/generate_web.py
	$(PY) ingest/split_web.py

web-real:       ## one command once the Kaggle files are in data/retailrocket
	$(PY) ingest/split_web.py --source real
	$(PY) -c "import duckdb; c = duckdb.connect('data/warehouse/cartocash.duckdb'); c.execute('delete from raw.events'); c.execute('delete from raw.item_properties')"
	$(PY) ingest/cli.py load-web all
	$(MAKE) build publish export charts analysis experiment crosscheck tieout

load:
	$(PY) ingest/cli.py load-retail all
	$(PY) ingest/cli.py load-web all

build:
	$(DBT) build --profiles-dir .

publish:
	$(PY) ingest/publish.py

export: publish
	$(PY) dashboard/export.py

charts:
	$(PY) dashboard/charts.py

crosscheck:
	$(PY) analysis/metric_crosscheck.py

tieout:
	$(PY) dashboard/tieout.py

analysis:
	$(PY) analysis/run_questions.py

experiment:
	$(PY) analysis/experiment/simulate.py

all: land web load build export charts analysis experiment crosscheck tieout

.env:
	umask 077; printf 'AIRFLOW_UID=%s\nPOSTGRES_PASSWORD=%s\nAIRFLOW_JWT_SECRET=%s\n' \
		"$$(id -u)" "$$(openssl rand -hex 16)" "$$(openssl rand -hex 32)" > .env

airflow-up: .env
	docker compose build
	docker compose up airflow-init
	docker compose up -d airflow-api airflow-scheduler airflow-dag-processor

backfill:
	bash airflow/backfill.sh

airflow-down:
	docker compose down

docs:
	$(DBT) docs generate --profiles-dir .

forecast:
	$(PY) analysis/forecast/forecast.py

api:            ## read-only metrics API on http://127.0.0.1:8000/docs
	.venv/bin/uvicorn service.api:app --host 127.0.0.1 --port 8000

agent-check:    ## answer key: gold metric requests against reference SQL, no model needed
	PYTHONPATH=. $(PY) -m service.evaluate --check-gold

agent-eval:     ## needs a model, see docs/metrics-agent.md
	PYTHONPATH=. $(PY) -m service.evaluate --mode metrics
	PYTHONPATH=. $(PY) -m service.evaluate --mode sql

stream-up:      ## Kafka API broker (Redpanda) on 127.0.0.1:19092
	test -f .env || $(MAKE) .env
	.venv/bin/pip install -q -r requirements-stream.txt
	docker compose --profile stream up -d --wait redpanda

stream-drill:   ## produce, crash the consumer, restart, redeliver, check counts
	$(PY) ingest/stream_drill.py

stream-down:
	docker compose --profile stream rm -sf redpanda

health:         ## failed loads, missing periods, unusual volumes, freshness
	$(PY) ingest/health.py

alert-drill:    ## needs make airflow-up: bad file -> alert -> fix -> healthy
	bash airflow/alert_drill.sh
