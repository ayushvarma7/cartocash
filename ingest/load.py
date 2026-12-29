"""Transactional loads into DuckDB. A load replaces its own month or day, so reruns are safe."""
import time
import uuid
from datetime import datetime, timezone

import duckdb

from common import (DB, EVENT_COLUMNS, ITEM_COLUMNS, RETAIL_FILE_COLUMNS, RETAIL_LANDING,
                    WEB_LANDING, read_manifest)
from validate import ValidationError, retail_row_check, validate_file

DDL = """
create schema if not exists raw;
create table if not exists raw.retail_lines (
  invoice varchar, stock_code varchar, description varchar, quantity varchar,
  invoice_date varchar, price varchar, customer_id varchar, country varchar,
  source_sheet varchar, source_row varchar,
  source_file varchar, load_month date, loaded_at timestamp);
create table if not exists raw.events (
  "timestamp" varchar, visitorid varchar, event varchar, itemid varchar, transactionid varchar,
  source_file varchar, load_day date, loaded_at timestamp, data_origin varchar);
create table if not exists raw.item_properties (
  "timestamp" varchar, itemid varchar, property varchar, value varchar,
  source_file varchar, load_day date, loaded_at timestamp, data_origin varchar);
create table if not exists raw.load_audit (
  load_id varchar, source varchar, period varchar, file_name varchar, status varchar,
  rows_expected bigint, rows_loaded bigint, message varchar,
  finished_at timestamp, seconds double);
"""


def connect(path=DB) -> duckdb.DuckDBPyConnection:
    """Open the warehouse, waiting briefly if another writer holds the lock."""
    path.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(30):
        try:
            con = duckdb.connect(str(path))
            break
        except duckdb.IOException:
            if attempt == 29:
                raise
            time.sleep(2)
    con.execute(DDL)
    return con


def now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def audit(con, source, period, file_name, status, expected, loaded, message, started):
    con.execute("insert into raw.load_audit values (?,?,?,?,?,?,?,?,?,?)", [
        str(uuid.uuid4()), source, period, file_name, status, expected, loaded, message,
        now(), round(time.time() - started, 3)])


def _read_csv(path, columns) -> str:
    spec = ", ".join(f"'{c}': 'VARCHAR'" for c in columns)
    escaped = str(path).replace("'", "''")
    return (f"read_csv('{escaped}', header=true, columns={{{spec}}}, auto_detect=false, "
            "delim=',', quote='\"', escape='\"', nullstr='')")


def load_retail_month(month: str, con=None, folder=RETAIL_LANDING) -> int:
    """Validate and load one month ('YYYY-MM'), replacing whatever was loaded for it before."""
    own = con is None
    con = con or connect()
    started = time.time()
    entry = read_manifest(folder).get(month)
    try:
        if entry is None:
            raise ValidationError(f"month {month} is not in the manifest")
        path = folder / entry["file"]
        validate_file(path, RETAIL_FILE_COLUMNS, entry, retail_row_check(month))
    except ValidationError as error:
        audit(con, "retail", month, entry and entry["file"], "failed",
              entry and entry["rows"], 0, str(error), started)
        if own:
            con.close()
        raise
    first_day = f"{month}-01"
    con.execute("begin")
    try:
        con.execute("delete from raw.retail_lines where load_month = ?", [first_day])
        con.execute(
            f"insert into raw.retail_lines select *, ?, cast(? as date), ? "
            f"from {_read_csv(path, RETAIL_FILE_COLUMNS)}", [entry["file"], first_day, now()])
        loaded = con.execute("select count(*) from raw.retail_lines where load_month = ?",
                             [first_day]).fetchone()[0]
        if loaded != entry["rows"]:
            raise ValidationError(f"loaded {loaded} rows, expected {entry['rows']}")
        audit(con, "retail", month, entry["file"], "success", entry["rows"], loaded, None, started)
        con.execute("commit")
    except Exception:
        con.execute("rollback")
        raise
    finally:
        if own:
            con.close()
    return loaded


def load_web_day(day: str, con=None, folder=WEB_LANDING) -> int:
    """Load one UTC day of events and item property changes."""
    own = con is None
    con = con or connect()
    started = time.time()
    manifest = read_manifest(folder)
    entry = manifest["days"].get(day)
    try:
        if entry is None:
            raise ValidationError(f"day {day} is not in the manifest")
        for kind, columns in (("events", EVENT_COLUMNS), ("items", ITEM_COLUMNS)):
            validate_file(folder / entry[kind]["file"], columns, entry[kind])
    except ValidationError as error:
        audit(con, "web", day, None, "failed", None, 0, str(error), started)
        if own:
            con.close()
        raise
    con.execute("begin")
    try:
        total = 0
        for table, kind, columns in (("raw.events", "events", EVENT_COLUMNS),
                                     ("raw.item_properties", "items", ITEM_COLUMNS)):
            path = folder / entry[kind]["file"]
            con.execute(f"delete from {table} where load_day = ?", [day])
            con.execute(f"insert into {table} select *, ?, cast(? as date), ?, ? "
                        f"from {_read_csv(path, columns)}",
                        [path.name, day, now(), manifest["data_origin"]])
            loaded = con.execute(f"select count(*) from {table} where load_day = ?",
                                 [day]).fetchone()[0]
            if loaded != entry[kind]["rows"]:
                raise ValidationError(f"{path.name}: loaded {loaded}, expected {entry[kind]['rows']}")
            audit(con, f"web_{kind}", day, path.name, "success", entry[kind]["rows"], loaded,
                  None, started)
            total += loaded
        con.execute("commit")
    except Exception:
        con.execute("rollback")
        raise
    finally:
        if own:
            con.close()
    return total
