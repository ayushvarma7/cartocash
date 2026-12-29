"""EXPLAIN ANALYZE for the slowest model's core query (sheet overlap matching), two ways."""
import statistics
import time

from record import RESULTS, connect, save_json

COLS = "invoice, stock_code, description, quantity, invoice_date, price, customer_id, country"

WINDOWS = f"""
with source as (
    select *, min(source_sheet) over (partition by {COLS}) as first_sheet from raw.retail_lines),
matched as (
    select source_sheet, first_sheet,
        count(*) filter (where source_sheet = first_sheet) over (partition by {COLS}) as copies,
        row_number() over (partition by source_sheet, {COLS}
                           order by cast(source_row as bigint)) as occurrence
    from source)
select count(*) filter (where source_sheet <> first_sheet and occurrence <= copies) from matched
"""

GROUPED = f"""
with keyed as (
    select count(*) as n, source_sheet, {COLS} from raw.retail_lines group by source_sheet, {COLS}),
pairs as (
    select least(a.n, b.n) as overlap
    from keyed a join keyed b
      on a.source_sheet < b.source_sheet
     and a.invoice = b.invoice and a.stock_code = b.stock_code
     and a.description is not distinct from b.description and a.quantity = b.quantity
     and a.invoice_date = b.invoice_date and a.price = b.price
     and a.customer_id is not distinct from b.customer_id and a.country = b.country)
select sum(overlap) from pairs
"""


def measure(con, sql):
    times = []
    for _ in range(5):
        started = time.perf_counter()
        answer = con.execute(sql).fetchone()[0]
        times.append(round(time.perf_counter() - started, 3))
    plan = con.execute("explain analyze " + sql).fetchall()[0][1]
    return int(answer), times, plan


def main() -> None:
    out = {}
    with connect() as con:
        for name, sql in (("before_window_functions", WINDOWS), ("after_group_and_join", GROUPED)):
            answer, times, plan = measure(con, sql)
            (RESULTS / f"explain_{name}.txt").write_text(plan)
            out[name] = {"overlap_rows": answer, "seconds": times,
                         "median_seconds": statistics.median(times)}
    save_json("query_plan.json", out)
    print(out)


if __name__ == "__main__":
    main()
