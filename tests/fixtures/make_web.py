"""Writes the hand-made web fixture: five visitors, each testing one funnel or session case."""
import csv
import sys
from pathlib import Path

DAY = 86_400_000
T0 = 1_430_611_200_000  # 2015-05-03 00:00:00 UTC

EVENTS = [
    # visitor 1: view, cart, purchase in order
    (T0 + 1_000, 1, "view", 11, ""), (T0 + 2_000, 1, "addtocart", 11, ""),
    (T0 + 3_000, 1, "transaction", 11, "9001"),
    # visitor 2: exactly 30 minutes apart (one session), then more than 30 minutes (another)
    (T0 + 1_000, 2, "view", 11, ""), (T0 + 1_801_000, 2, "view", 12, ""),
    (T0 + 3_700_000, 2, "view", 12, ""),
    # visitor 3: a session that crosses midnight
    (T0 + DAY - 60_000, 3, "view", 11, ""), (T0 + DAY + 60_000, 3, "addtocart", 11, ""),
    # visitor 4: cart recorded before the view (loose funnel only)
    (T0 + DAY + 1_000, 4, "addtocart", 12, ""), (T0 + DAY + 9_000, 4, "view", 12, ""),
    # visitor 5: simultaneous view and cart count as in order
    (T0 + DAY + 5_000, 5, "view", 11, ""), (T0 + DAY + 5_000, 5, "addtocart", 11, ""),
]
ITEMS = [(T0, 11, "categoryid", "100"), (T0, 11, "available", "1"),
         (T0, 12, "categoryid", "200"), (T0, 12, "available", "1"),
         (T0 + DAY, 12, "available", "0")]


def write(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name, header, rows in (
            ("events.csv", ["timestamp", "visitorid", "event", "itemid", "transactionid"], EVENTS),
            ("item_properties_part1.csv", ["timestamp", "itemid", "property", "value"], ITEMS)):
        with open(folder / name, "w", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(header)
            writer.writerows(rows)


if __name__ == "__main__":
    write(Path(sys.argv[1]))
