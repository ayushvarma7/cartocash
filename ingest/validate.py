"""Reject a landing file before it can touch the warehouse."""
import csv
from datetime import datetime
from pathlib import Path

from common import sha256


class ValidationError(Exception):
    pass


def validate_file(path: Path, columns: list, entry: dict, row_check=None) -> None:
    """Check existence, header, checksum, row count and per-row parsing."""
    if not path.exists():
        raise ValidationError(f"{path.name}: file is missing")
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.reader(handle)
        header = next(reader, [])
        missing = [c for c in columns if c not in header]
        if missing:
            raise ValidationError(f"{path.name}: missing column(s) {', '.join(missing)}")
        if header != columns:
            raise ValidationError(f"{path.name}: unexpected header {header}")
        rows = 0
        for line, values in enumerate(reader, start=2):
            rows += 1
            if len(values) != len(columns):
                raise ValidationError(f"{path.name} line {line}: {len(values)} fields")
            if row_check:
                try:
                    row_check(dict(zip(columns, values)))
                except ValueError as error:
                    raise ValidationError(f"{path.name} line {line}: {error}") from error
    if rows != entry["rows"]:
        raise ValidationError(f"{path.name}: {rows} rows, manifest says {entry['rows']}")
    if sha256(path) != entry["sha256"]:
        raise ValidationError(f"{path.name}: checksum differs from manifest")


def retail_row_check(month: str):
    def check(row: dict) -> None:
        int(row["quantity"])
        float(row["price"])
        stamp = datetime.strptime(row["invoice_date"], "%Y-%m-%d %H:%M:%S")
        if stamp.strftime("%Y-%m") != month:
            raise ValueError(f"date {row['invoice_date']} is outside month {month}")
    return check
