# Runbook

## Normal run
`make all` without Airflow, or `make airflow-up backfill` for the orchestrated retail load.
Only one process can write to DuckDB. Stop other writers first; Airflow enforces this with the
one-slot pool `duckdb_writer`.

## A load fails validation
The task `validate` or `load_raw` fails and `raw.load_audit` (mart `ops_load_audit`) holds the
reason. Nothing is written for that period. Fix or re-land the file (`make land`), then clear the
task in Airflow or run `.venv/bin/python ingest/cli.py load-retail YYYY-MM`.

## Rerun or backfill
Loading a month deletes and reinserts that month in one transaction; rerunning is safe.
`fct_order_line` rebuilds reloaded months. After changing model logic use
`cd dbt && ../.venv/bin/dbt build --full-refresh --profiles-dir .`.

## "Could not set lock on file"
Another process holds the warehouse (an open shell, a running task). Close it. Dashboards read
`data/warehouse/cartocash_readonly.duckdb`, which `ingest/publish.py` swaps in atomically.

## A month loads with zero valid lines
The incremental model would keep that month's old rows. Run a full refresh.

## Alerts and health
A failed task appends a line to `data/alerts.jsonl` (and posts to `ALERT_WEBHOOK_URL` if set).
`make health` lists failed loads, missing periods and unusual row counts. `make alert-drill`
(with Airflow up) breaks one file on purpose and restores it.

## Streaming
`make stream-up`, `make stream-drill`, `make stream-down`. The drill deletes and rebuilds
`data/warehouse/stream.duckdb`; the batch warehouse is only read.

## A metric disagrees
Run `make crosscheck`; the table shows which metric differs from the raw calculation.
