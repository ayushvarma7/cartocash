"""Check eleven dashboard export numbers against MetricFlow, saved to results/dashboard_tieout.csv."""
import os
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
from metric_crosscheck import mf_query, refresh_manifest  # noqa: E402
from record import save_csv  # noqa: E402

EXPORTS = Path(os.environ.get("CARTOCASH_EXPORTS", Path(__file__).resolve().parent / "exports"))


def read(name):
    return pd.read_csv(EXPORTS / f"{name}.csv")


def main() -> None:
    refresh_manifest()
    monthly = read("monthly_kpis").set_index("month")
    country = read("country_monthly")
    cohorts = read("cohort_retention")
    steps = read("funnel_steps").set_index("step")
    by_month = mf_query(["net_revenue", "orders", "average_order_value", "active_customers",
                         "gross_revenue"], "metric_time__month")
    by_month.index = by_month.metric_time__month.astype(str).str[:10]
    total = mf_query(["net_revenue", "cancelled_value", "view_to_cart_rate"]).iloc[0]
    by_country = mf_query(["net_revenue"], "order_line__country").set_index("order_line__country")
    month_one = mf_query(["retention_rate"], "cohort_cell__months_since_first")
    month_one = month_one[month_one.cohort_cell__months_since_first == 1].retention_rate.iloc[0]
    ones = cohorts[cohorts.months_since_first == 1]
    month = "2011-11-01"

    checks = [
        ("net revenue, Nov 2011", monthly.net_revenue[month], by_month.net_revenue[month]),
        ("gross revenue, Nov 2010", monthly.gross_revenue["2010-11-01"],
         by_month.gross_revenue["2010-11-01"]),
        ("orders, Nov 2011", monthly.orders[month], by_month.orders[month]),
        ("average order value, Nov 2011", monthly.average_order_value[month],
         by_month.average_order_value[month]),
        ("active customers, Nov 2011", monthly.active_customers[month],
         by_month.active_customers[month]),
        ("net revenue, all months", monthly.net_revenue.sum(), total.net_revenue),
        ("cancelled value, all months", monthly.cancelled_value.sum(), total.cancelled_value),
        ("net revenue, France", country[country.country == "France"].net_revenue.sum(),
         by_country.net_revenue["France"]),
        ("month-1 retention, all cohorts",
         ones.active_customers.sum() / ones.cohort_size.sum(), month_one),
        ("strict view-to-cart rate",
         steps.strict_sessions["add_to_cart"] / steps.strict_sessions["view"],
         total.view_to_cart_rate),
        ("gross revenue, sum of weekday and hour cells", read("weekday_hour").gross_revenue.sum(),
         mf_query(["gross_revenue"]).gross_revenue.iloc[0]),
    ]
    rows = [{"check": name, "dashboard_export": float(a), "metricflow": float(b),
             "difference": round(float(a) - float(b), 6),
             # exports are rounded to pence, then summed over up to 25 months
             "match": abs(float(a) - float(b)) <= (1.0 if "weekday" in name else 0.15)} for name, a, b in checks]
    table = pd.DataFrame(rows)
    save_csv("dashboard_tieout.csv", table)
    print(table.to_string(index=False))
    sys.exit(0 if table.match.all() else 1)


if __name__ == "__main__":
    main()
