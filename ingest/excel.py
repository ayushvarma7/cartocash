"""Read the two-sheet workbook once and cache it as a pickle."""
import pandas as pd

from common import DATA, RETAIL_COLUMNS, RETAIL_XLSX


def read_workbook() -> pd.DataFrame:
    cache = DATA / "workbook.pkl"
    if cache.exists() and cache.stat().st_mtime > RETAIL_XLSX.stat().st_mtime:
        return pd.read_pickle(cache)
    sheets = pd.read_excel(
        RETAIL_XLSX, sheet_name=None, engine="openpyxl",
        dtype={"Invoice": str, "StockCode": str, "Description": str,
               "Customer ID": "Int64", "Country": str},
    )
    frames = []
    for name, frame in sheets.items():
        frame.columns = RETAIL_COLUMNS
        frame["source_sheet"] = name
        frames.append(frame)
    combined = pd.concat(frames, ignore_index=True)
    combined.to_pickle(cache)
    return combined
