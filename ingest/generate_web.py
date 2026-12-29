"""Fallback web data: a seeded, generated event set in the Retailrocket file layout.

These are NOT real events. Every rate below is a parameter chosen here, so any pattern found
in this data describes this script, not a shop. Output is marked data_origin='generated'.
"""
import argparse

import numpy as np
import pandas as pd

from common import DATA

GENERATED = DATA / "web_generated"
DAY_MS = 86_400_000
START_MS = int(pd.Timestamp("2015-05-03", tz="UTC").timestamp() * 1000)


def generate(out=GENERATED, visitors=150_000, days=137, items=5_000, categories=40, seed=7):
    rng = np.random.default_rng(seed)
    out.mkdir(parents=True, exist_ok=True)
    category = rng.integers(1, categories + 1, items)
    popularity = 1 / np.arange(1, items + 1) ** 0.8
    popularity /= popularity.sum()
    hours = np.array([2, 1, 1, 1, 1, 2, 3, 4, 5, 6, 6, 6, 6, 6, 6, 6, 7, 8, 9, 10, 10, 9, 6, 4.0])
    hours /= hours.sum()

    sessions = 1 + rng.geometric(0.75, visitors) - 1  # most visitors come once
    visitor = np.repeat(np.arange(1, visitors + 1), sessions)
    n = len(visitor)
    first_day = rng.integers(0, days, visitors)
    order = np.concatenate([np.arange(k) for k in sessions])
    day = np.repeat(first_day, sessions) + order * rng.integers(1, 10, n)
    start = START_MS + day * DAY_MS + rng.choice(24, n, p=hours) * 3_600_000 \
        + rng.integers(0, 3_600_000, n)
    keep = day < days
    visitor, start = visitor[keep], start[keep]

    rows = []
    transaction = 0
    for who, began in zip(visitor, start):
        views = rng.geometric(0.6)
        seen = rng.choice(items, size=views, p=popularity) + 1
        clock = int(began)
        for item in seen:
            rows.append((clock, who, "view", item, None))
            if rng.random() < 0.028:
                clock += int(rng.integers(5_000, 200_000))
                rows.append((clock, who, "addtocart", item, None))
                if rng.random() < 0.30:
                    transaction += 1
                    clock += int(rng.integers(30_000, 600_000))
                    rows.append((clock, who, "transaction", item, transaction))
            clock += int(rng.exponential(90_000)) + 1_000
        odd = rng.random()  # tracking gaps: steps recorded without the earlier step
        if odd < 0.001:
            rows.append((int(began) - 1_000, who, "addtocart", seen[0], None))
        elif odd < 0.0015:
            transaction += 1
            rows.append((clock, who, "transaction", seen[-1], transaction))

    events = pd.DataFrame(rows, columns=["timestamp", "visitorid", "event", "itemid",
                                         "transactionid"])
    events["transactionid"] = events.transactionid.astype("Int64")
    events = events[(events.timestamp >= START_MS) & (events.timestamp < START_MS + days * DAY_MS)]
    events.sort_values(["timestamp", "visitorid"], kind="stable").to_csv(
        out / "events.csv", index=False)

    ids = np.arange(1, items + 1)
    props = [pd.DataFrame({"timestamp": START_MS, "itemid": ids, "property": "categoryid",
                           "value": category.astype(str)}),
             pd.DataFrame({"timestamp": START_MS, "itemid": ids, "property": "available",
                           "value": np.where(rng.random(items) < 0.9, "1", "0")})]
    for week in range(1, days // 7):
        changed = rng.choice(ids, size=items // 20, replace=False)
        props.append(pd.DataFrame({
            "timestamp": START_MS + week * 7 * DAY_MS, "itemid": changed, "property": "available",
            "value": np.where(rng.random(len(changed)) < 0.8, "1", "0")}))
    pd.concat(props, ignore_index=True).to_csv(out / "item_properties_part1.csv", index=False)
    print(f"generated {len(events)} events for {events.visitorid.nunique()} visitors in {out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--visitors", type=int, default=150_000)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()
    generate(visitors=args.visitors, seed=args.seed)
