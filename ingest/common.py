"""Shared paths, column names and file helpers for ingestion."""
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("CARTOCASH_DATA", ROOT / "data")).resolve()
DB = Path(os.environ.get("CARTOCASH_DB", DATA / "warehouse" / "cartocash.duckdb")).resolve()
RETAIL_XLSX = DATA / "online_retail_II.xlsx"
RETAIL_LANDING = DATA / "landing" / "retail"
WEB_LANDING = DATA / "landing" / "web"
RETAILROCKET = DATA / "retailrocket"

RETAIL_COLUMNS = [
    "invoice", "stock_code", "description", "quantity",
    "invoice_date", "price", "customer_id", "country",
]
RETAIL_FILE_COLUMNS = RETAIL_COLUMNS + ["source_sheet", "source_row"]
EVENT_COLUMNS = ["timestamp", "visitorid", "event", "itemid", "transactionid"]
ITEM_COLUMNS = ["timestamp", "itemid", "property", "value"]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def read_manifest(folder: Path) -> dict:
    return json.loads((folder / "manifest.json").read_text())


def write_manifest(folder: Path, manifest: dict) -> None:
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n")
