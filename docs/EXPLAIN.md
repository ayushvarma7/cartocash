# CartToCash, explained

A retailer asks: where is growth coming from, and can everyone agree what the numbers are? This
project takes two years of sales lines from a spreadsheet, turns them into tested tables with one
definition per metric, and answers the question. Web events are **generated**, so anything about
web behaviour shows the method only.

```mermaid
flowchart LR
  X[Excel workbook] --> L[Monthly files + manifest]
  G[Generated web events] --> D[Daily files + manifest]
  L --> V{Validate}
  D --> V
  V -- rejected --> A[Load audit + alert]
  V -- ok --> R[(raw)]
  R --> S[staging] --> I[intermediate] --> M[(star schema + marts)]
  M --> SL[MetricFlow metrics] --> O[API, agent]
  M --> E[SQL analysis, dashboard files, memo]
  D -. replay .-> K[Redpanda topic] --> C[Consumer] --> ST[(stream DuckDB)]
  C -- bad message --> Q[Dead-letter topic]
```

Airflow runs the batch path. The streaming path is a separate demonstration that writes to its own
database and does not feed the marts.

## The data's journey

1. **Land.** `ingest/split.py` cuts the workbook (1,067,371 rows) into one file per month and writes
   a manifest with each file's row count and checksum.
2. **Validate.** `ingest/validate.py` rejects a file with a wrong header, unreadable value, wrong
   month, row count or checksum, before anything is written.
3. **Load raw.** `ingest/load.py` deletes that month and inserts it in one transaction, as text,
   exactly as received, and records the attempt in `raw.load_audit`.
4. **Clean.** dbt staging types the columns and flags the overlap between the two source sheets.
   Intermediate classifies each line as sale, cancellation or excluded.
5. **Model.** Marts hold facts (`fct_order_line`, `fct_order`, `fct_web_session`) and dimensions
   (customer, product, date, country).
6. **Serve.** MetricFlow defines the metrics. The API, dashboard files and memo read the marts.
7. **Watch.** A failed task writes an alert; a daily health check looks for missing or odd loads.

## The fundamentals

### ELT layers
- **What:** raw, staging, intermediate, marts. Load first, transform inside the database.
- **Why:** raw stays as received, so any number can be rebuilt and any rule change replayed.
- **Where:** `ingest/load.py`, `dbt/models/`.
- **Interview answer:** "I load source data untouched into raw, then transform it in layers with dbt:
  staging for types and flags, intermediate for business rules, marts for consumers. If a rule
  changes I rebuild from raw instead of re-extracting."

### Star schema
- **What:** fact tables of measurable events, joined to dimension tables that describe them.
- **Why:** analysts join the same way every time, and descriptions are stored once.
- **Where:** `dbt/models/marts/`.
- **Interview answer:** "Sales lines are the fact, with customer, product, date and country as
  dimensions. Missing customers point to an explicit Unknown row, so revenue is not lost in joins."

### Grain
- **What:** what one row means. `fct_order_line`: one sale or cancellation line. `fct_order`: one
  invoice.
- **Why:** most wrong totals come from joining tables of different grain.
- **Where:** model headers and `docs/data-dictionary.md`; `dbt/tests/assert_order_total_equals_lines.sql`.
- **Interview answer:** "I state the grain before writing a model and test the key for uniqueness.
  A test also checks that order totals equal the sum of their lines."

### Incremental models
- **What:** rebuild only what changed. `fct_order_line` deletes and reinserts any month reloaded
  since its last run.
- **Why:** cost stays flat as history grows.
- **Where:** `dbt/models/marts/fct_order_line.sql`, `tests/test_incremental.py`.
- **Interview answer:** "The unit of change is a month, so I replace whole months, which handles late
  files and corrections without duplicates. At this size it was no faster than a full refresh
  (3.38 s against 3.66 s), and I say so."

### Idempotent backfill
- **What:** running a load twice gives the same result as running it once.
- **Why:** retries and reruns are normal; they must not double revenue.
- **Where:** delete-then-insert in `ingest/load.py`; `airflow/backfill.sh`.
- **Interview answer:** "Each run owns one month and replaces it in a transaction, so any month can
  be rerun safely. I backfilled all 25 months through Airflow in 308 seconds."

### Orchestration
- **What:** Airflow runs the steps in order, on a schedule, with retries.
- **Why:** dependencies, history and reruns are handled in one place.
- **Where:** `airflow/dags/`: land, validate, load raw, dbt build, publish, export.
- **Interview answer:** "One DAG run per logical month, so backfill is the normal path, not a special
  script. DuckDB allows one writer, so writing tasks share a one-slot pool."

### Streaming and delivery guarantees
- **What:** a producer replays web events into a Kafka API broker (Redpanda). A consumer writes
  micro-batches, then commits its offsets. Bad messages go to a dead-letter topic.
- **Why:** committing after the write means a crash repeats a batch but never loses one, and a
  primary key makes the repeat harmless.
- **Where:** `ingest/stream_*.py`, `results/streaming.json`.
- **Measured:** 341,943 events; consumer killed after writing 15,000 rows and before committing;
  after restart the table held 341,943 rows. Redelivering the whole topic added none. All 4 bad
  messages were dead-lettered.
- **Interview answer:** "Delivery is at-least-once and the write is idempotent, so the table ends up
  as if each event arrived once. I proved it by killing the consumer between the write and the
  commit."

### Data contracts
- **What:** a promise about shape: column names and types for marts, required fields for files and
  messages.
- **Why:** a breaking change fails in the pipeline, not in someone's report.
- **Where:** `dbt/models/marts/_marts.yml` (enforced contracts), `ingest/validate.py`,
  `ingest/stream_common.py`.
- **Interview answer:** "Marts have enforced contracts, so a renamed or retyped column fails the
  build. Files are checked against a manifest and bad messages are set aside with a reason."

### Testing
- **What:** dbt unit tests (rules on tiny inputs), dbt data tests (keys, reconciliation) and pytest
  (ingestion, incremental, API, streaming rules).
- **Why:** rules like overlap matching are easy to break and hard to spot.
- **Where:** `dbt/models/*/_unit_tests.yml`, `dbt/tests/`, `tests/`.
- **Interview answer:** "Unit tests pin the business rules and data tests check the real output,
  including a revenue bridge with no unexplained difference. Every metric is also compared with an
  independent SQL calculation."

### Monitoring
- **What:** a failure callback writes an alert; `ingest/health.py` checks failed loads, missing
  periods, unusual row counts and whether the newest landed period is loaded.
- **Why:** a pipeline can fail quietly, or succeed with half the data.
- **Where:** `airflow/dags/cartocash_common.py`, `airflow/dags/pipeline_health.py`,
  `results/alert_drill.json`.
- **Interview answer:** "A rejected file fails the task, raises an alert and turns the health check
  red. I ran that as a drill: break a file, see both, fix it, see green."

### Semantic layer
- **What:** each metric is defined once in MetricFlow, with owner and formula.
- **Why:** two teams cannot quietly compute "revenue" differently.
- **Where:** `dbt/models/semantic/`, `docs/metric-dictionary.md`, `service/query.py`.
- **Interview answer:** "The API and agent can only ask for named metrics and allowed dimensions,
  never raw SQL. The exported dashboard numbers I checked match MetricFlow, 11 of 11."

### CI/CD
- **What:** GitHub Actions builds the warehouse from small fixtures and runs all tests on each push.
- **Why:** a change that breaks a rule or a metric is caught before merge.
- **Where:** `.github/workflows/ci.yml`, `tests/build_fixture.py`.
- **Interview answer:** "CI builds the real models on fixture data, so it is fast and needs no
  secrets. It is continuous integration only; nothing is deployed."

### Containers
- **What:** Airflow, its Postgres and the Redpanda broker run from Docker Compose.
- **Why:** the same setup on any machine, removed with one command.
- **Where:** `docker-compose.yml`, `airflow/Dockerfile`.
- **Interview answer:** "Compose describes the services, with health checks and ports bound to
  localhost. The broker sits in its own profile so it only starts when I want it."

## Likely questions

**Why DuckDB and not Snowflake or Spark?** About a million rows fit comfortably on a laptop, and it
costs nothing. A Snowflake loader and profile are written but never run; Spark is in ClaimsLake.

**What was the hardest data problem?** The two source sheets overlap. A plain union overstates net
revenue by £402,364; matching rows one for one keeps genuine repeat lines.

**How do you handle a late or corrected file?** Land it again and load that month. The month is
replaced and the incremental model rebuilds it.

**What breaks first at 100 times the size?** DuckDB's single writer. I would move to a warehouse or
lakehouse, keep the dbt models, and partition by month.

**Is the stream exactly-once?** No. It is at-least-once with a write that ignores repeats.

**How do you know the numbers are right?** A revenue bridge from source to final figure with zero
unexplained, plus an independent check of each metric.

## Honest limits

- Web events are generated and the experiment is simulated.
- The stream is one local broker and one consumer, replaying a file. Two identical events in the
  same millisecond count once. Dead letters can repeat after a crash.
- Alerts go to a local file unless a webhook is set. Nobody is on call.
- The Snowflake loader has only been checked as text.
- The metrics agent has not been run against a model.
- The Tableau dashboard and demo are not done.
- CI does not process the full dataset.

## Job requirements and evidence

Share of 51 data engineering job descriptions mentioning each item, from a portfolio review.
"ClaimsLake" is the companion project (Databricks); see its `docs/EXPLAIN.md`.

| Requirement | Share | Evidence |
|---|---|---|
| Python | 79% | `ingest/`, `service/`; both projects |
| SQL | 75% | dbt models, `analysis/q*.sql` |
| ETL/ELT | 69% | layers above; ClaimsLake pipeline |
| Data quality | 55% | validation, dbt tests; ClaimsLake quarantine and reconciliation |
| Orchestration | 55% | Airflow DAGs; ClaimsLake Databricks job |
| SLA and reliability | 52% | idempotent loads, crash drill; ClaimsLake failure drills. No formal SLA |
| Testing | 48% | pytest, dbt unit and data tests |
| Monitoring and alerting | 48% | failure callback, health check, alert drill. No on-call |
| Data modeling | 45% | star schema, grain |
| Warehouse or lakehouse | 45% | DuckDB here; Delta Lake in ClaimsLake |
| APIs and services | 41% | `service/api.py` |
| Documentation | 37% | this page, runbook, data and metric dictionaries |
| Performance tuning | 34% | ClaimsLake clustering benchmark (fewer files read, mixed bytes, no time gain) |
| Snowflake | 32% | loader and profile written, never run |
| Spark | 31% | ClaimsLake (PySpark) |
| Governance and lineage | 31% | metric owners, dbt exposures and lineage; ClaimsLake lineage |
| Security and access | 30% | allow-listed API, no secrets in the repo; ClaimsLake column masks |
| CI/CD | 30% | GitHub Actions (integration only) |
| dbt | 28% | `dbt/` |
| Agents and LLM | 27% | `service/agent.py`, no model run yet |
| Airflow | 24% | `airflow/` |
| Streaming | 18% | Redpanda path with crash drill |
| CDC and incremental | 6% | incremental model; ClaimsLake corrections and cancellations |
| Medallion | 4% | ClaimsLake bronze, silver, gold |
| Azure, AWS | | not covered |
| Terraform | | not covered |
| Power BI, Looker | | not covered |
| Production on-call | | not covered |
