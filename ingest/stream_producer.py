"""Replay the landed web events into Kafka, keyed by visitor so one visitor stays in order.

  python ingest/stream_producer.py [--days N] [--bad N]
"""
import argparse
import csv
import json

from confluent_kafka import Producer
from confluent_kafka.admin import AdminClient, NewTopic

from common import WEB_LANDING, read_manifest
from stream_common import BROKER, DEAD_LETTERS, TOPIC


def ensure_topics() -> None:
    admin = AdminClient({"bootstrap.servers": BROKER})
    existing = admin.list_topics(timeout=20).topics
    wanted = [NewTopic(t, num_partitions=3, replication_factor=1)
              for t in (TOPIC, DEAD_LETTERS) if t not in existing]
    if wanted:
        for future in admin.create_topics(wanted).values():
            future.result()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, help="only the first N days")
    parser.add_argument("--bad", type=int, default=0, help="also send N deliberately bad messages")
    args = parser.parse_args()
    ensure_topics()
    producer = Producer({"bootstrap.servers": BROKER, "enable.idempotence": True,
                         "linger.ms": 50})
    manifest = read_manifest(WEB_LANDING)
    sent = 0
    for day in sorted(manifest["days"])[:args.days]:
        with open(WEB_LANDING / manifest["days"][day]["events"]["file"]) as handle:
            for row in csv.DictReader(handle):
                producer.produce(TOPIC, key=row["visitorid"], value=json.dumps(row))
                sent += 1
                if sent % 10000 == 0:
                    producer.flush()
    for i in range(args.bad):
        producer.produce(TOPIC, key="bad", value=["not json", '{"event": "view"}'][i % 2])
    if producer.flush(60):
        raise SystemExit("some messages were not delivered")
    print(json.dumps({"events_sent": sent, "bad_sent": args.bad}))


if __name__ == "__main__":
    main()
