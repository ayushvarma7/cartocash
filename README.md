# CartToCash

**Question:** where is an online retailer's growth, and can everyone agree what the numbers are?

**New here?** [docs/EXPLAIN.md](docs/EXPLAIN.md) walks through the whole pipeline in plain language.

## Findings (real transactions, December 2009 to December 2011)
- Net revenue grew only **1.8%** year on year (£9.19m to £9.35m). Orders per identified customer
  fell from 4.29 to 4.11, worth about £368,000.
- **27.5%** of identified customers bring **74.7%** of identified net revenue. 1,238 repeat buyers
  have not ordered for more than 180 days.
- Cancellations cost 3.7% of gross; **two orders** are a third of that.
- A naive union of the two source sheets overstates net revenue by **£402,364**.

**Recommendation:** a win-back offer to quiet repeat customers, with a random holdout
([memo](docs/memo.md)).

![Executive preview](dashboard/screenshots/executive.png)

*Static preview, not Tableau. Public dashboard link: pending
([build guide](dashboard/BUILD_GUIDE.md)).*

> **Web funnel and experiment:** Retailrocket needs a Kaggle login, so these run on a
> **generated** event set and describe the generator, not a shop. The experiment is
> **simulated**. See [docs/needs-human.md](docs/needs-human.md) to swap in real events.

## Metrics
Official definitions live in MetricFlow ([metric dictionary](docs/metric-dictionary.md)) and serve
the API and the agent. The SQL analysis and dashboard files compute in SQL from the same marts and
are tied back to MetricFlow by checks ([metric_crosscheck.csv](results/metric_crosscheck.csv),
[dashboard_tieout.csv](results/dashboard_tieout.csv)).

## Architecture
```
workbook, event files -> monthly / daily landing files + manifest
  -> Airflow: land -> validate -> load raw -> dbt build -> publish -> export
  -> DuckDB: raw -> staging -> intermediate -> star schema
  -> MetricFlow -> SQL analysis, dashboard CSVs, experiment -> memo

web event files -> Redpanda (Kafka API) -> consumer -> separate DuckDB, bad messages -> dead-letter topic
```

## Measured
| What | Result | Source |
|---|---|---|
| Source rows | 1,067,371 | results/profile.json |
| Revenue bridge, unexplained difference | 0 | results/revenue_bridge.csv |
| Months backfilled by Airflow | 25 in 308 s | results/backfill.json |
| Web days backfilled by Airflow (generated events) | 137 in 1,278 s | results/backfill_web.json |
| `fct_order_line` after reloading a month: full refresh against incremental (median of 5) | 3.66 s against 3.38 s, no meaningful gain at this size | results/model_checks.json |
| A/A false positive rate (simulated) | 5.9% (95% 4.9 to 7.0) | results/experiment.json |
| Power, planned against achieved (simulated) | 80% against 78.8% | results/experiment.json |
| Exported dashboard CSV numbers tied to MetricFlow | 11 of 11 | results/dashboard_tieout.csv |
| Stream (generated events): consumer crashed before commit, then restarted | 341,943 sent, 341,943 rows, none lost or duplicated | results/streaming.json |
| Stream: whole topic delivered again; bad messages | no rows added; 4 of 4 dead-lettered | results/streaming.json |
| Alert drill: bad file, then fixed | alert raised, health red, then green | results/alert_drill.json |

## More findings
| Question | Short answer |
|---|---|
| Bought together | sets such as the herb markers: an order with one usually has the others (80 to 93%) |
| Busiest time | Thursday and noon; Saturday has 30 orders in two years |
| Cancellations | 79% of known-customer cancelled value matches a sale in the previous 30 days; two huge orders are a third of the total |
| Value per customer | 1,041 to 2,143 GBP net revenue in the first 12 months (January to November 2010 cohorts) |

Details and limits: [analysis/findings.md](analysis/findings.md). Static previews (not Tableau):

![Timing and baskets](dashboard/screenshots/baskets_timing.png)

![Value and returns](dashboard/screenshots/value_returns.png)

## Also built
| What | State | More |
|---|---|---|
| Revenue forecast | seasonal naive (6.91% error on 6 held-out months) beat a growth-adjusted model (8.40%) | [docs/forecast.md](docs/forecast.md) |
| Metrics API | read-only, validated queries; `make api` | [docs/metrics-api.md](docs/metrics-api.md) |
| Metrics agent | 30 questions, answer key checked (22 of 22); no model run yet | [docs/metrics-agent.md](docs/metrics-agent.md) |
| Snowflake target | raw loader and dbt profile written, never run | [docs/snowflake.md](docs/snowflake.md) |
| Streaming | Redpanda producer and consumer with crash drill; `make stream-up stream-drill stream-down` | [docs/EXPLAIN.md](docs/EXPLAIN.md) |
| Monitoring | Airflow failure alerts and `make health` | [docs/runbook.md](docs/runbook.md) |

## Screenshots
Airflow, monthly retail loads:

![Airflow retail_monthly runs](docs/img/airflow_retail_monthly.png)

Airflow, daily web loads (generated events):

![Airflow web_daily runs](docs/img/airflow_web_daily.png)

dbt lineage, from raw tables to metrics, dashboard and memo:

![dbt lineage graph](docs/img/dbt_lineage.png)

## How to run
Needs Python 3.12; Docker only for Airflow.
```bash
make setup
```
```bash
make test
```
```bash
make all
```
`make all` downloads the workbook (45 MB), generates web events, builds and checks everything.
For orchestration: `make airflow-up`, then `make backfill` and `bash airflow/backfill_web.sh`, then `make airflow-down`.
Streaming needs Docker and the landed web events (`make all` first).

## Data and licences
- Online Retail II: Chen, D. (2012), UCI Machine Learning Repository,
  https://doi.org/10.24432/C5CG6D, CC BY 4.0.
- Retailrocket e-commerce dataset (not included, not yet used): CC BY-NC-SA 4.0, non-commercial,
  share-alike. Publish aggregates only.

The two sources are different shops and are never joined. Raw data is not committed.

## Decisions and limits
[Decision log](docs/decision-log.md), [runbook](docs/runbook.md),
[data dictionary](docs/data-dictionary.md), [all eight answers](analysis/findings.md),
[experiment report](docs/experiment-report.md), [learning notes](docs/learning/).

- Observational data: nothing here shows what caused a change.
- About 23% of rows have no customer, so customer figures cover the rest only.
- Two years is little history. December 2011 is partial.
- CI runs the fixtures build and tests on every push; it does not process the full dataset.
