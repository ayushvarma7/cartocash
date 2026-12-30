"""Run the streaming path end to end and prove nothing is lost or duplicated.

Needs the broker: make stream-up. Writes results/streaming.json.
"""
import json
import subprocess
import sys
import time

import duckdb

from common import DB, ROOT
from stream_common import STREAM_DB

sys.path.insert(0, str(ROOT / "analysis"))
from record import save_json  # noqa: E402


def run(script: str, *args: str, expect: int = 0) -> dict:
    done = subprocess.run([sys.executable, str(ROOT / "ingest" / script), *args],
                          capture_output=True, text=True, timeout=600)
    if done.returncode != expect:
        raise SystemExit(f"{script} exited {done.returncode}: {done.stderr[-2000:]}")
    lines = done.stdout.strip().splitlines()
    return json.loads(lines[-1]) if lines else {}


def stored() -> int:
    with duckdb.connect(str(STREAM_DB), read_only=True) as con:
        return con.execute("select count(*) from stream_events").fetchone()[0]


def main() -> None:
    STREAM_DB.unlink(missing_ok=True)
    with duckdb.connect(str(DB), read_only=True) as con:
        batch_distinct = con.execute("""select count(*) from (select distinct "timestamp",
            visitorid, event, itemid, coalesce(transactionid, '') from raw.events)""").fetchone()[0]
    group = f"drill-{int(time.time())}"  # a new group reads the topic from the start
    first = run("stream_producer.py", "--bad", "4")
    run("stream_consumer.py", "--group", group, "--crash-after-batches", "3", expect=9)
    after_crash = stored()
    started = time.time()
    resumed = run("stream_consumer.py", "--group", group)
    seconds = round(time.time() - started - 10, 1)  # the consumer waits 10 s before exiting
    after_restart = stored()
    second = run("stream_producer.py")  # the whole topic is delivered again
    redelivered = run("stream_consumer.py", "--group", group)
    result = {
        "events_origin": "generated", "events_sent_each_time": first["events_sent"],
        "distinct_events_in_batch_path": batch_distinct,
        "rows_after_crash_before_commit": after_crash,
        "rows_after_restart": after_restart, "resume_seconds": seconds,
        "messages_read_after_restart": resumed["messages_read"],
        "bad_messages_sent": first["bad_sent"], "dead_lettered": resumed["dead_lettered"],
        "messages_read_on_redelivery": redelivered["messages_read"],
        "events_sent_on_redelivery": second["events_sent"],
        "rows_after_redelivery": redelivered["rows_stored"],
    }
    result["passed"] = (after_restart == batch_distinct == redelivered["rows_stored"]
                        and resumed["dead_lettered"] == first["bad_sent"])
    save_json("streaming.json", result)
    print(json.dumps(result, indent=1))
    sys.exit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
