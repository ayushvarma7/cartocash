# Plan

1. M0: pinned environment, dbt connects to DuckDB, CI runs a build on fixtures.
2. M1: profile the workbook, split it into monthly files with a manifest, write the rules before any revenue.
3. M2: validated, transactional monthly loads run by Airflow; backfill all 25 months.
4. M3: staging, intermediate and star schema with tests and a revenue bridge.
5. M4: MetricFlow definitions, cross-checked against independent SQL.
6. M5: sessions, funnel and the eight questions.
7. M6: simulated experiment (A/A, sample size, power, peeking).
8. M7: dashboard exports, memo, README, CI. Human steps go to docs/needs-human.md.
9. Concerns: no Kaggle login, so web work runs on a generated event set and its "findings" describe the generator, not a shop.
10. Concerns: month-N retention fits a mart better than a metric layer; per-month Airflow runs rebuild small tables in full, which is fine only at this size.
