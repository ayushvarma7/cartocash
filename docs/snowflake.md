# Snowflake target (prepared, never run)

The `snowflake` output in `dbt/profiles.yml` has not been connected to an account. Start only when
you have time to finish: the trial lasts 30 days or until the credit runs out.

1. Sign up for the trial (no card). Create a key pair and register the public key:
   ```bash
   openssl genrsa 2048 | openssl pkcs8 -topk8 -v2 aes-256-cbc -inform PEM -out ~/.ssh/snowflake_key.p8
   ```
   ```bash
   openssl rsa -in ~/.ssh/snowflake_key.p8 -pubout -out ~/.ssh/snowflake_key.pub
   ```
   Then `ALTER USER <you> SET RSA_PUBLIC_KEY='<key body>';`
2. Set a hard limit before running anything:
   ```sql
   CREATE WAREHOUSE CARTOCASH_WH WAREHOUSE_SIZE = 'XSMALL' AUTO_SUSPEND = 60 INITIALLY_SUSPENDED = TRUE;
   CREATE RESOURCE MONITOR CARTOCASH_LIMIT WITH CREDIT_QUOTA = 5
     TRIGGERS ON 90 PERCENT DO SUSPEND ON 100 PERCENT DO SUSPEND_IMMEDIATE;
   ALTER WAREHOUSE CARTOCASH_WH SET RESOURCE_MONITOR = CARTOCASH_LIMIT;
   CREATE DATABASE CARTOCASH;
   CREATE ROLE CARTOCASH_ROLE;  -- grant it usage on the warehouse and ownership of the database
   ```
3. `.venv/bin/pip install "dbt-snowflake<2" -r requirements-snowflake.txt` and export the `SNOWFLAKE_*`
   variables.
4. Load the retail raw table: `.venv/bin/python ingest/snowflake_load.py all`
   (`--dry-run` prints the SQL first). It replaces each month in a transaction, so reruns are safe.
   It has only been checked as text. Web events are not loaded.
5. `cd dbt && ../.venv/bin/dbt build --target snowflake --profiles-dir .`
6. Record every change you had to make, take screenshots, then drop the warehouse.

## SQL that is likely to need changes
Found by searching the models; none of it has been tried on Snowflake.

| Used in the models | Snowflake equivalent to try |
|---|---|
| `count(*) filter (where ...)` | `count_if(...)` or `sum(case ...)` |
| `generate_series`, `range` | `table(generator(...))` |
| `make_timestamp` | `to_timestamp_ntz` |
| `arg_min`, `arg_max` | `min_by`, `max_by` |
| `isodow`, `dayname` | `dayofweekiso`, `dayname` (short names) |
| `exclude (...)` | `exclude (...)`, check syntax |

A dbt macro per difference (`adapter.dispatch`) would keep one set of models for both.
