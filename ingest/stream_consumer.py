"""Load events from Kafka in micro-batches. At-least-once delivery plus an idempotent write.

Order per batch: write good rows to DuckDB, send bad messages to the dead-letter topic, then commit
the offsets. A crash before the commit means the batch is read again, and the key skips it.

  python ingest/stream_consumer.py [--group G] [--idle-exit SECONDS] [--crash-after-batches N]
"""
import argparse
import json
import os

from confluent_kafka import Consumer, Producer

from stream_common import BROKER, DEAD_LETTERS, TOPIC, BadMessage, connect, parse, write_batch

BATCH = 5000


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--group", default="cartocash-loader")
    parser.add_argument("--idle-exit", type=float, default=10.0)
    parser.add_argument("--crash-after-batches", type=int,
                        help="test hook: die after writing batch N, before committing it")
    args = parser.parse_args()
    consumer = Consumer({"bootstrap.servers": BROKER, "group.id": args.group,
                         "enable.auto.commit": False, "auto.offset.reset": "earliest",
                         "session.timeout.ms": 6000})
    dead = Producer({"bootstrap.servers": BROKER})
    consumer.subscribe([TOPIC])
    con = connect()
    read = rejected = batches = 0
    idle = 0.0
    while idle < args.idle_exit:
        messages = consumer.consume(BATCH, timeout=1.0)
        if not messages:
            idle += 1.0
            continue
        idle = 0.0
        rows = []
        for message in messages:
            if message.error():
                raise SystemExit(f"consume failed: {message.error()}")
            try:
                rows.append(parse(message.value()))
            except BadMessage as error:
                rejected += 1
                dead.produce(DEAD_LETTERS, value=message.value(),
                             headers={"reason": str(error)[:200]})
        write_batch(con, rows)
        if dead.flush(30):
            raise SystemExit("dead letters were not delivered; offsets not committed")
        batches += 1
        if batches == args.crash_after_batches:
            os._exit(9)
        consumer.commit(asynchronous=False)
        read += len(messages)
    stored = con.execute("select count(*) from stream_events").fetchone()[0]
    consumer.close()
    print(json.dumps({"messages_read": read, "dead_lettered": rejected, "rows_stored": stored}))


if __name__ == "__main__":
    main()
