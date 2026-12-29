"""Split the workbook into one landing file per month, with a manifest of counts and checksums."""
from pathlib import Path

import pandas as pd

from common import RETAIL_FILE_COLUMNS, RETAIL_LANDING, sha256, write_manifest


def split_months(frame: pd.DataFrame, folder: Path) -> dict:
    """Write one CSV per calendar month. Every input row lands in exactly one file."""
    folder.mkdir(parents=True, exist_ok=True)
    frame = frame.copy()
    frame["source_row"] = frame.groupby("source_sheet").cumcount() + 2  # spreadsheet row number
    months = frame["invoice_date"].dt.strftime("%Y-%m")
    manifest = {}
    for month, rows in frame.groupby(months, sort=True):
        path = folder / f"retail_{month}.csv"
        rows[RETAIL_FILE_COLUMNS].to_csv(path, index=False, date_format="%Y-%m-%d %H:%M:%S")
        manifest[month] = {
            "file": path.name,
            "rows": int(len(rows)),
            "sha256": sha256(path),
            "control_total": round(float((rows.quantity * rows.price).sum()), 2),
            "sheets": {k: int(v) for k, v in rows.source_sheet.value_counts().items()},
        }
    write_manifest(folder, manifest)
    return manifest


def main() -> None:
    from excel import read_workbook

    frame = read_workbook()
    manifest = split_months(frame, RETAIL_LANDING)
    total = sum(entry["rows"] for entry in manifest.values())
    assert total == len(frame), f"row loss while splitting: {total} != {len(frame)}"
    print(f"wrote {len(manifest)} monthly files, {total} rows")


if __name__ == "__main__":
    main()
