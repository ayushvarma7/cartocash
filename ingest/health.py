"""Pipeline health from the load audit: failed loads, missing periods, unusual row counts.

  python ingest/health.py            exit code 1 if any check fails; writes results/health.json
"""
import json
import statistics
import sys
from datetime import date
from pathlib import Path

import duckdb

from common import DB, RETAIL_LANDING, ROOT, WEB_LANDING, read_manifest

# A period is unusual when its rows are under 1/N or over N times the typical (median) period.
VOLUME_FACTOR = 3.0


def check(con: duckdb.DuckDBPyConnection, expected: dict[str, set[str]]) -> list[dict]:
    """expected maps an audit source name to the periods that should have loaded."""
    latest = con.execute("""
        select source, period, status, rows_loaded from raw.load_audit
        qualify row_number() over (partition by source, period order by finished_at desc) = 1
    """).fetchall()
    results = []
    for source, periods in expected.items():
        rows = {p: (status, n) for s, p, status, n in latest if s == source}
        failed = sorted(p for s, p, status, _ in latest
                        if s in (source, source.split("_")[0]) and status != "success")
        missing = sorted(periods - {p for p, (status, _) in rows.items() if status == "success"})
        counts = {p: n for p, (status, n) in rows.items() if status == "success"}
        typical = statistics.median(counts.values()) if counts else 0
        unusual = sorted(p for p, n in counts.items()
                         if not typical / VOLUME_FACTOR <= n <= typical * VOLUME_FACTOR)
        newest = max(counts, default=None)
        for name, problems in (("latest load failed", failed), ("period not loaded", missing),
                               ("unusual row count", unusual)):
            results.append({"source": source, "check": name, "passed": not problems,
                            "problems": problems[:10], "problem_count": len(problems)})
        results.append({"source": source, "check": "fresh up to the newest landed period",
                        "passed": newest == max(periods, default=None), "problems": [],
                        "newest_loaded": newest})
    return results


def expected_periods() -> dict[str, set[str]]:
    return {"retail": set(read_manifest(RETAIL_LANDING)),
            "web_events": set(read_manifest(WEB_LANDING)["days"])}


def main(out: Path | None = ROOT / "results" / "health.json") -> None:
    with duckdb.connect(str(DB), read_only=True) as con:
        checks = check(con, expected_periods())
    ok = all(c["passed"] for c in checks)
    report = {"date": str(date.today()), "healthy": ok, "checks": checks}
    if out:
        out.write_text(json.dumps(report, indent=2) + "\n")
    for c in checks:
        print("PASS" if c["passed"] else "FAIL", c["source"], c["check"], c["problems"][:3])
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main(None if "--no-report" in sys.argv else ROOT / "results" / "health.json")
