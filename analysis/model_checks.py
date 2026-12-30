"""M3 evidence: revenue bridge, double count, exact repeats, incremental against full refresh."""
import subprocess
import sys
import time

from record import DB, ROOT, connect, save_csv, save_json

TOTALS = ("select count(*) as line_count, sum(signed_amount) as net, sum(gross_amount) as gross, "
          "sum(cancelled_amount) as cancelled from marts.fct_order_line")


def dbt(*args) -> float:
    started = time.time()
    subprocess.run([str(ROOT / ".venv/bin/dbt"), *args, "--profiles-dir", "."],
                   cwd=ROOT / "dbt", check=True, capture_output=True,
                   env={**__import__("os").environ, "CARTOCASH_DB": DB})
    return round(time.time() - started, 2)


def totals() -> dict:
    with connect() as con:
        row = con.execute(TOTALS).fetchdf().iloc[0]
    return {k: round(float(v), 4) for k, v in row.items()}


def main() -> None:
    # Same work on both sides: reload one month, then build the fact and everything upstream.
    def reload_month():
        subprocess.run([sys.executable, "ingest/cli.py", "load-retail", "2011-11"], cwd=ROOT,
                       check=True, capture_output=True)

    full_seconds, incremental_seconds = [], []
    for _ in range(5):
        reload_month()
        full_seconds.append(dbt("run", "--select", "+fct_order_line", "--full-refresh"))
    full = totals()
    for _ in range(5):
        reload_month()
        incremental_seconds.append(dbt("run", "--select", "+fct_order_line"))
    incremental = totals()
    dbt("build")

    with connect() as con:
        save_csv("revenue_bridge.csv",
                 con.execute("select * from marts.ops_revenue_bridge order by 1").fetchdf())
        naive, correct, overlap_lines, repeats, repeat_amount = con.execute("""
            select
              sum(line_amount) filter (where exclusion_reason is null or
                  (exclusion_reason = 'overlap' and unit_price > 0
                   and stock_code not in (select upper(stock_code) from main.non_product_codes)
                  )),
              sum(line_amount) filter (where exclusion_reason is null),
              count(*) filter (where exclusion_reason = 'overlap'),
              count(*) filter (where is_exact_repeat and exclusion_reason is null),
              sum(line_amount) filter (where is_exact_repeat and exclusion_reason is null)
            from intermediate.int_retail__valid_lines""").fetchone()
    median = lambda values: sorted(values)[len(values) // 2]
    save_json("model_checks.json", {
        "full_refresh_totals": full,
        "incremental_totals": incremental,
        "incremental_equals_full_refresh": full == incremental,
        "naive_union_net_revenue": float(naive),
        "correct_net_revenue": float(correct),
        "double_counted_revenue": round(float(naive - correct), 4),
        "overlap_rows_removed": overlap_lines,
        "exact_repeat_lines_kept": repeats,
        "exact_repeat_net_amount_kept": float(repeat_amount),
        "fct_order_line_full_refresh_seconds": full_seconds,
        "fct_order_line_incremental_seconds": incremental_seconds,
        "median_full_refresh_seconds": median(full_seconds),
        "median_incremental_seconds": median(incremental_seconds),
        "note": "Each run follows a reload of one month. Times include dbt start-up and the "
                "upstream models, which rebuild fully either way, so no speed gain is claimed.",
    })
    print((ROOT / "results/model_checks.json").read_text())


if __name__ == "__main__":
    main()
