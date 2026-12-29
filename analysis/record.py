"""Helpers to save query output in results/ with the date and commit that produced it."""
import json
import os
import subprocess
from datetime import date
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
RESULTS = Path(os.environ.get("CARTOCASH_RESULTS", ROOT / "results"))
DB = os.environ.get("CARTOCASH_DB", str(ROOT / "data/warehouse/cartocash.duckdb"))


def connect():
    return duckdb.connect(DB, read_only=True)


def stamp() -> dict:
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                            capture_output=True, text=True).stdout.strip()
    return {"date": str(date.today()), "code_commit_at_run": commit}


def save_json(name: str, payload: dict) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / name).write_text(json.dumps({**stamp(), **payload}, indent=2, default=str) + "\n")


def save_csv(name: str, frame) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    frame.to_csv(RESULTS / name, index=False)
