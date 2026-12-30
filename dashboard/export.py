"""Write small aggregate CSVs for the dashboard from the read-only warehouse copy."""
import os
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("CARTOCASH_DATA", ROOT / "data"))
DB = Path(os.environ.get("CARTOCASH_DB", DATA / "warehouse" / "cartocash.duckdb"))
READONLY = DB.with_name(DB.stem + "_readonly.duckdb")
OUT = Path(os.environ.get("CARTOCASH_EXPORTS", ROOT / "dashboard" / "exports"))

MONTH = "cast(date_trunc('month', order_date) as date)"

RETAIL = {
    "monthly_kpis": f"""
        with m as (
            select {MONTH} as month,
                round(sum(gross_amount), 2) as gross_revenue,
                round(sum(cancelled_amount), 2) as cancelled_value,
                round(sum(signed_amount), 2) as net_revenue,
                count(distinct invoice) filter (where not is_cancellation) as orders,
                count(distinct customer_key) filter (
                    where customer_key <> -1 and not is_cancellation) as active_customers
            from marts.fct_order_line group by 1)
        select m.*, round(m.gross_revenue / nullif(m.orders, 0), 2) as average_order_value,
            d.is_partial_month,
            case when not d.is_partial_month then
                round(m.net_revenue / p.net_revenue - 1, 4) end as net_revenue_yoy_change
        from m
        join marts.dim_date d on d.date_day = m.month
        left join m as p on p.month = m.month - interval 1 year
        order by 1""",
    "country_monthly": f"""
        select {MONTH} as month, country, round(sum(signed_amount), 2) as net_revenue,
            count(distinct invoice) filter (where not is_cancellation) as orders
        from marts.fct_order_line group by 1, 2 order by 1, 2""",
    "top_products": """
        select f.stock_code, p.description, round(sum(f.signed_amount), 2) as net_revenue,
            sum(f.quantity) as units
        from marts.fct_order_line f join marts.dim_product p using (stock_code)
        group by 1, 2 order by net_revenue desc, 1 limit 50""",
    "revenue_bridge": "select * from marts.ops_revenue_bridge order by step_order",
    "cohort_retention": """
        select cohort_month, months_since_first, cohort_size, active_customers,
            round(retention_rate, 4) as retention_rate
        from marts.mart_customer_cohort order by 1, 2""",
    "segments": """
        select segment, count(*) as customers, round(sum(monetary), 2) as net_revenue,
            median(recency_days) as median_recency_days, median(frequency) as median_orders
        from marts.mart_customer_rfm group by 1 order by net_revenue desc""",
    "new_vs_returning": f"""
        select {MONTH} as month,
            case when f.customer_key = -1 then 'unknown'
                 when {MONTH} = c.first_order_month then 'new' else 'returning' end
                as customer_type,
            round(sum(f.gross_amount), 2) as gross_revenue
        from marts.fct_order_line f join marts.dim_customer c using (customer_key)
        where not f.is_cancellation
        group by 1, 2 order by 1, 2""",
}

WEB = {
    "funnel_steps": """
        with t as (
            select step_order, step, sum(loose_sessions) as loose_sessions,
                sum(strict_sessions) as strict_sessions
            from marts.mart_funnel_daily group by 1, 2)
        select t.*, round(strict_sessions / lag(strict_sessions) over (order by step_order), 4)
            as strict_rate_from_previous,
            (select min(data_origin) from marts.fct_web_session) as data_origin
        from t order by step_order""",
    "funnel_by_category": """
        select first_view_category as category, count(*) as view_sessions,
            count(*) filter (where ordered_cart) as cart_sessions,
            count(*) filter (where ordered_purchase) as purchase_sessions,
            round(count(*) filter (where ordered_cart) / count(*), 4) as view_to_cart_rate,
            min(data_origin) as data_origin
        from marts.fct_web_session where reached_view group by 1 order by view_sessions desc""",
    "time_to_purchase": """
        with v as (
            select visitor_id, min(event_ms) filter (where event_type = 'view') as first_view,
                min(event_ms) filter (where event_type = 'transaction') as first_buy,
                min(data_origin) as data_origin
            from intermediate.int_web__sessions group by 1),
        d as (select (first_buy - first_view) / 60000.0 as minutes, data_origin from v
              where first_buy >= first_view)
        select case when minutes < 5 then '1: under 5 minutes'
                    when minutes < 30 then '2: 5 to 30 minutes'
                    when minutes < 1440 then '3: 30 minutes to 1 day'
                    when minutes < 10080 then '4: 1 to 7 days'
                    else '5: over 7 days' end as bucket,
            count(*) as buyers, min(data_origin) as data_origin
        from d group by 1 order by 1""",
}

# The extra pages use the analysis SQL itself, so a number cannot differ between the two.
for _name, _file in {"basket_pairs": "q9_basket_affinity", "weekday_hour": "q10_weekday_hour",
                     "return_timing": "q11_return_timing", "cohort_value": "q12_cohort_value"}.items():
    RETAIL[_name] = (ROOT / "analysis" / f"{_file}.sql").read_text()


def export() -> list:
    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(READONLY), read_only=True)
    have = {r[0] for r in con.execute(
        "select table_name from information_schema.tables where table_schema = 'marts'"
    ).fetchall()}
    queries = dict(RETAIL) if "fct_order_line" in have else {}
    if "fct_web_session" in have:
        queries.update(WEB)
    for name, sql in queries.items():
        con.execute(sql).fetchdf().to_csv(OUT / f"{name}.csv", index=False)
    con.close()
    return sorted(queries)


if __name__ == "__main__":
    print("exported", ", ".join(export()))
