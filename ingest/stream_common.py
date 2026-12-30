"""Topic names, message rules and the idempotent write used by the streaming path."""
import json
import os

import duckdb

from common import DATA, EVENT_COLUMNS

BROKER = os.environ.get("CARTOCASH_BROKER", "127.0.0.1:19092")
TOPIC, DEAD_LETTERS = "web.events", "web.events.dlq"
STREAM_DB = DATA / "warehouse" / "stream.duckdb"
EVENT_TYPES = {"view", "addtocart", "transaction"}

# The primary key is what makes redelivery harmless.
DDL = """
create table if not exists stream_events (
  ts bigint, visitorid bigint, event varchar, itemid bigint, transactionid varchar,
  received_at timestamp default current_timestamp,
  primary key (ts, visitorid, event, itemid, transactionid));
"""


class BadMessage(ValueError):
    pass


def parse(raw: bytes) -> tuple:
    """Message contract: every field present, ids are whole numbers, event is a known type."""
    try:
        body = json.loads(raw)
        missing = [c for c in EVENT_COLUMNS if c not in body]
        if missing:
            raise BadMessage(f"missing {', '.join(missing)}")
        if body["event"] not in EVENT_TYPES:
            raise BadMessage(f"unknown event type {body['event']!r}")
        return (int(body["timestamp"]), int(body["visitorid"]), body["event"],
                int(body["itemid"]), str(body["transactionid"] or ""))
    except BadMessage:
        raise
    except (ValueError, TypeError) as error:
        raise BadMessage(str(error)) from error


def write_batch(con: duckdb.DuckDBPyConnection, rows: list[tuple]) -> None:
    """Insert in one transaction, skipping events that are already there."""
    if not rows:
        return
    import pandas as pd

    batch = pd.DataFrame(rows, columns=["ts", "visitorid", "event", "itemid", "transactionid"])
    con.register("batch", batch)
    con.execute("insert or ignore into stream_events (ts, visitorid, event, itemid, transactionid) "
                "select * from batch")
    con.unregister("batch")


def connect(path=STREAM_DB) -> duckdb.DuckDBPyConnection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(path))
    con.execute(DDL)
    return con
