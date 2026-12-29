"""Compare every MetricFlow metric with a calculation made from the raw tables.

The independent side does not read any dbt model. It reuses only the published non-product code
list, finds the sheet overlap by date instead of row matching, and builds sessions in pandas.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd

from record import DB, ROOT, connect, save_csv

LINES = f"""
with t as (
    select invoice, upper(trim(stock_code)) as code, cast(quantity as integer) as qty,
        cast(price as decimal(18,4)) as price, cast(invoice_date as timestamp) as sold_at,
        cast(customer_id as bigint) as customer, source_sheet
    from raw.retail_lines),
k as (
    select *, qty * price as amount, invoice like 'C%' as cancel from t
    where not (source_sheet = 'Year 2010-2011' and sold_at < timestamp '2010-12-10')
      and code not in (select upper(stock_code)
                       from read_csv('{ROOT}/dbt/seeds/non_product_codes.csv', header=true))
      and price > 0 and (invoice like 'C%' or qty > 0))
select * from k
"""


def independent(con) -> dict:
    lines = con.execute(LINES).fetchdf()
    lines["amount"] = lines.amount.astype(float)
    sales = lines[~lines.cancel]
    known = sales.dropna(subset=["customer"])
    per_customer = known.groupby("customer").invoice.nunique()
    gross = sales.amount.sum()
    result = {
        "gross_revenue": gross,
        "cancelled_value": -lines[lines.cancel].amount.sum(),
        "net_revenue": lines.amount.sum(),
        "orders": sales.invoice.nunique(),
        "average_order_value": gross / sales.invoice.nunique(),
        "active_customers": known.customer.nunique(),
        "new_customers": len(per_customer),
        "repeat_customers": int((per_customer >= 2).sum()),
        "repeat_purchase_rate": (per_customer >= 2).mean(),
    }
    month = known["sold_at"].dt.year * 12 + known["sold_at"].dt.month
    first = month.groupby(known.customer).transform("min")
    observed = known.assign(cohort=first, n=month - first)
    partial = 2011 * 12 + 12
    last = month[month != partial].max()
    cohort = observed[["customer", "cohort"]].drop_duplicates()
    eligible = cohort[cohort.cohort <= last - 1]
    retained = observed[(observed.n == 1) & (observed.cohort + 1 <= last)].customer.nunique()
    result.update(retained_customers_m1=retained, cohort_customers_m1=len(eligible),
                  retention_rate_m1=retained / len(eligible))

    events = con.execute("""
        select distinct cast("timestamp" as bigint) as ms, cast(visitorid as bigint) as visitor,
            event, cast(itemid as bigint) as item, transactionid from raw.events""").fetchdf()
    if len(events):
        rank = events.event.map({"view": 1, "addtocart": 2, "transaction": 3})
        events = events.assign(rank=rank).sort_values(["visitor", "ms", "rank", "item"])
        new = (events.visitor != events.visitor.shift()) | (events.ms.diff() > 30 * 60_000)
        events["session"] = new.cumsum()

        def first_time(name, after=None):
            found = events[events.event == name]
            if after is not None:
                found = found[found.ms >= found.session.map(after)]
            return found.groupby("session").ms.min()

        viewed = first_time("view")
        carted = first_time("addtocart", viewed)
        bought = first_time("transaction", carted)
        sessions = events.session.nunique()
        purchases = events[events.event == "transaction"].session.nunique()
        result.update(
            sessions=sessions, view_sessions=len(viewed), cart_sessions=len(carted),
            ordered_purchase_sessions=len(bought), purchase_sessions=purchases,
            view_to_cart_rate=len(carted) / len(viewed),
            cart_to_purchase_rate=len(bought) / len(carted),
            session_conversion=purchases / sessions)
    return result


def mf_query(metrics, group_by=None) -> pd.DataFrame:
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "out.csv"
        command = [str(ROOT / ".venv/bin/mf"), "query", "--metrics", ",".join(metrics),
                   "--csv", str(out), "--decimals", "8"]
        if group_by:
            command += ["--group-by", group_by]
        env = {**os.environ, "CARTOCASH_DB": DB, "DBT_PROFILES_DIR": "."}
        done = subprocess.run(command, cwd=ROOT / "dbt", env=env, capture_output=True, text=True)
        if done.returncode or not out.exists():
            raise RuntimeError(done.stdout[-2000:] + done.stderr[-2000:])
        return pd.read_csv(out)


def refresh_manifest() -> None:
    """MetricFlow reads the last parsed manifest, which names the database it was built against."""
    env = {**os.environ, "CARTOCASH_DB": DB, "DBT_PROFILES_DIR": "."}
    subprocess.run([str(ROOT / ".venv/bin/dbt"), "parse"], cwd=ROOT / "dbt", env=env, check=True,
                   capture_output=True)


def from_metricflow(with_web: bool) -> dict:
    refresh_manifest()
    names = ["gross_revenue", "cancelled_value", "net_revenue", "orders", "average_order_value",
             "active_customers", "new_customers", "repeat_customers", "repeat_purchase_rate"]
    if with_web:
        names += ["sessions", "view_sessions", "cart_sessions", "ordered_purchase_sessions",
                  "purchase_sessions", "view_to_cart_rate", "cart_to_purchase_rate",
                  "session_conversion"]
    result = mf_query(names).iloc[0].to_dict()
    cohorts = mf_query(["retained_customers", "cohort_customers", "retention_rate"],
                       "cohort_cell__months_since_first")
    month_one = cohorts[cohorts.cohort_cell__months_since_first == 1].iloc[0]
    for name in ("retained_customers", "cohort_customers", "retention_rate"):
        result[f"{name}_m1"] = month_one[name]
    return result


def compare() -> pd.DataFrame:
    with connect() as con:
        expected = independent(con)
    actual = from_metricflow("sessions" in expected)
    rows = [{"metric": name, "metricflow": float(actual[name]), "independent": float(value),
             "match": abs(float(actual[name]) - float(value)) <= max(0.005, abs(value) * 1e-9)}
            for name, value in expected.items()]
    return pd.DataFrame(rows)


if __name__ == "__main__":
    table = compare()
    save_csv("metric_crosscheck.csv", table)
    print(table.to_string(index=False))
    sys.exit(0 if table.match.all() else 1)
