"""Load the monthly retail files into Snowflake raw tables. NOT RUN against a real account yet.

  python ingest/snowflake_load.py 2011-11            one month
  python ingest/snowflake_load.py all --dry-run      print the SQL, connect to nothing

Per month: upload the file to the table stage (PUT), then delete that month and COPY INTO inside one
transaction, so a rerun replaces the month and never duplicates it. Credentials come from the
SNOWFLAKE_* environment variables (see docs/needs-human.md).
"""
from __future__ import annotations

import argparse
import os

from common import RETAIL_FILE_COLUMNS, RETAIL_LANDING, read_manifest
from validate import retail_row_check, validate_file

TABLE = "raw.retail_lines"


def setup_sql() -> list[str]:
    columns = ", ".join(f"{c} varchar" for c in RETAIL_FILE_COLUMNS)
    return ["create schema if not exists raw",
            f"create table if not exists {TABLE} ({columns}, source_file varchar, "
            "load_month date, loaded_at timestamp_ntz)"]


def month_sql(month: str, path: str, file_name: str) -> tuple[str, list[str]]:
    """The PUT statement (outside the transaction) and the statements that run inside it."""
    stage = f"@raw.%retail_lines/{month}"
    fields = ", ".join(f"${i}" for i in range(1, len(RETAIL_FILE_COLUMNS) + 1))
    names = ", ".join(RETAIL_FILE_COLUMNS)
    put = f"put 'file://{path}' {stage} overwrite = true auto_compress = true"
    inside = [
        f"delete from {TABLE} where load_month = '{month}-01'",
        f"copy into {TABLE} ({names}, source_file, load_month, loaded_at) from "
        f"(select {fields}, '{file_name}', '{month}-01'::date, sysdate() from {stage}) "
        "file_format = (type = csv skip_header = 1 field_optionally_enclosed_by = '\"' "
        "empty_field_as_null = true null_if = ('')) force = true on_error = abort_statement",
    ]
    return put, inside


def connect():
    import snowflake.connector  # pip install -r requirements-snowflake.txt
    from cryptography.hazmat.primitives import serialization

    with open(os.environ["SNOWFLAKE_PRIVATE_KEY_PATH"], "rb") as handle:
        phrase = os.environ.get("SNOWFLAKE_PRIVATE_KEY_PASSPHRASE")
        key = serialization.load_pem_private_key(handle.read(),
                                                 phrase.encode() if phrase else None)
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"], user=os.environ["SNOWFLAKE_USER"],
        private_key=key.private_bytes(serialization.Encoding.DER,
                                      serialization.PrivateFormat.PKCS8,
                                      serialization.NoEncryption()),
        role=os.environ.get("SNOWFLAKE_ROLE", "CARTOCASH_ROLE"),
        warehouse=os.environ.get("SNOWFLAKE_WAREHOUSE", "CARTOCASH_WH"),
        database=os.environ.get("SNOWFLAKE_DATABASE", "CARTOCASH"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("month", help="YYYY-MM or all")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    manifest = read_manifest(RETAIL_LANDING)
    months = sorted(manifest) if args.month == "all" else [args.month]
    cursor = None
    if not args.dry_run:
        cursor = connect().cursor()
        for statement in setup_sql():
            cursor.execute(statement)
    for month in months:
        entry = manifest[month]
        path = RETAIL_LANDING / entry["file"]
        validate_file(path, RETAIL_FILE_COLUMNS, entry, retail_row_check(month))
        put, inside = month_sql(month, str(path), entry["file"])
        if args.dry_run:
            print(";\n".join([put, "begin", *inside, "commit"]) + ";\n")
            continue
        cursor.execute(put)
        cursor.execute("begin")
        try:
            for statement in inside:
                cursor.execute(statement)
            loaded = cursor.execute(
                f"select count(*) from {TABLE} where load_month = '{month}-01'").fetchone()[0]
            if loaded != entry["rows"]:
                raise ValueError(f"{month}: loaded {loaded}, expected {entry['rows']}")
            cursor.execute("commit")
        except Exception:
            cursor.execute("rollback")
            raise
        print(month, loaded)


if __name__ == "__main__":
    main()
