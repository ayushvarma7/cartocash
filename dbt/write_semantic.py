"""Writes the semantic layer YAML: semantic models, metrics and the time spine.

The metric list lives here so that owner, formula, grain and filters are stated once
per metric. The generated files in models/semantic/ are committed.
"""
from pathlib import Path

import yaml

OUT = Path(__file__).parent / "models" / "semantic"
ROWS = ("product sale and cancellation lines; non-product codes, overlap copies and "
        "zero prices excluded")
NO_CUSTOMER = "missing customers excluded"


def time(name, grain="day"):
    return {"name": name, "type": "time", "type_params": {"time_granularity": grain}}


def cat(name, expr=None):
    return {"name": name, "type": "categorical", **({"expr": expr} if expr else {})}


def measure(name, agg, expr):
    return {"name": name, "agg": agg, "expr": expr}


def model(name, table, time_dim, entity, key, dims, measures, grain="day", foreign=()):
    return {
        "name": name, "model": f"ref('{table}')", "defaults": {"agg_time_dimension": time_dim},
        "entities": [{"name": entity, "type": "primary", "expr": key}, *foreign],
        "dimensions": [time(time_dim, grain), *dims], "measures": measures,
    }


def flag(column):
    return f"case when {column} then 1 else 0 end"


SEMANTIC_MODELS = [
    model("order_lines", "fct_order_line", "order_date", "order_line", "line_id", [cat("country")], [
        measure("gross_amount", "sum", "gross_amount"),
        measure("cancelled_amount", "sum", "cancelled_amount"),
        measure("signed_amount", "sum", "signed_amount"),
        measure("sale_invoices", "count_distinct",
                "case when not is_cancellation then invoice end"),
        measure("buying_customers", "count_distinct",
                "case when not is_cancellation and customer_key <> -1 then customer_key end"),
    ], foreign=[{"name": "customer", "type": "foreign", "expr": "customer_key"}]),
    model("customers", "dim_customer", "first_order_date", "customer", "customer_key",
          [cat("acquisition_country", "country")], [
              measure("acquired_customers", "count_distinct",
                      "case when first_order_date is not null then customer_key end"),
              measure("acquired_repeat_customers", "count_distinct",
                      "case when is_repeat then customer_key end")]),
    model("cohort_cells", "mart_customer_cohort", "cohort_month", "cohort_cell", "cohort_key",
          [cat("months_since_first")], [
              measure("retained_customers", "sum", "active_customers"),
              measure("cohort_customers", "sum", "cohort_size")], grain="month"),
    model("web_sessions", "fct_web_session", "session_date", "web_session", "session_id",
          [cat("first_view_category"), cat("start_hour_utc"), cat("data_origin")], [
              measure("session_count", "count_distinct", "session_id"),
              measure("view_sessions", "sum", flag("reached_view")),
              measure("ordered_cart_sessions", "sum", flag("ordered_cart")),
              measure("ordered_purchase_sessions", "sum", flag("ordered_purchase")),
              measure("purchase_sessions", "sum", flag("reached_purchase"))]),
]


def config(name, owner, formula, grain, filters):
    return {"meta": {"owner": owner, "formula": formula, "grain": grain, "filters": filters,
                     "example": f"mf query --metrics {name} --group-by metric_time__month"}}


def simple(name, label, description, measure_name, owner, formula, grain, filters):
    return {"name": name, "label": label, "description": description, "type": "simple",
            "type_params": {"measure": measure_name},
            "config": config(name, owner, formula, grain, filters)}


def ratio(name, label, description, numerator, denominator, owner, formula, filters):
    return {"name": name, "label": label, "description": description, "type": "ratio",
            "type_params": {"numerator": numerator, "denominator": denominator},
            "config": config(name, owner, formula, "ratio", filters)}


FINANCE, CRM, WEB = "Retail finance", "CRM", "Digital"

METRICS = [
    simple("gross_revenue", "Gross revenue",
           "Value of product sale lines. Includes sales with no customer.", "gross_amount",
           FINANCE, "sum(quantity x price) on sale lines", "order line", ROWS),
    simple("cancelled_value", "Cancelled value",
           "Value of cancellation lines, as a positive number, dated when raised.",
           "cancelled_amount", FINANCE, "-sum(quantity x price) on C invoices", "order line", ROWS),
    simple("net_revenue", "Net revenue", "Gross revenue minus cancelled value.", "signed_amount",
           FINANCE, "sum(quantity x price) on sale and cancellation lines", "order line", ROWS),
    simple("orders", "Orders",
           "Invoices with at least one product sale line. Cancellations are not orders.",
           "sale_invoices", FINANCE, "count(distinct sale invoice)", "invoice", ROWS),
    ratio("average_order_value", "Average order value",
          "Gross revenue per order. Never average daily averages.", "gross_revenue", "orders",
          FINANCE, "gross_revenue / orders", ROWS),
    simple("active_customers", "Active customers",
           "Identified customers with a sale. Not additive over time or country.",
           "buying_customers", CRM, "count(distinct customer_id) on sale lines", "customer",
           NO_CUSTOMER),
    simple("new_customers", "New customers",
           "Identified customers dated at their first order in the data. "
           "The first months include existing customers.", "acquired_customers", CRM,
           "count(distinct customer) by first order date", "customer", NO_CUSTOMER),
    simple("repeat_customers", "Repeat customers",
           "Of customers first seen in the period, those with two or more orders by the end.",
           "acquired_repeat_customers", CRM,
           "count(distinct customer with 2+ orders) by first order date", "customer", NO_CUSTOMER),
    ratio("repeat_purchase_rate", "Repeat purchase rate",
          "Share of customers acquired in the period who ordered again. "
          "Recent periods are right-censored.", "repeat_customers", "new_customers", CRM,
          "repeat_customers / new_customers", NO_CUSTOMER),
    simple("retained_customers", "Retained customers",
           "Cohort customers active N months after their first order.", "retained_customers", CRM,
           "sum of active customers in cohort cells", "cohort cell", "complete months only"),
    simple("cohort_customers", "Cohort customers",
           "Size of the cohorts old enough to be observed at month N.", "cohort_customers", CRM,
           "sum of cohort size in cohort cells", "cohort cell", "complete months only"),
    ratio("retention_rate", "Month-N retention",
          "Built on the tested mart mart_customer_cohort. Always group or filter by months "
          "since first order.", "retained_customers", "cohort_customers", CRM,
          "retained_customers / cohort_customers", "complete months only"),
    simple("sessions", "Sessions", "Visits split after more than 30 minutes of inactivity.",
           "session_count", WEB, "count(distinct session)", "session", "web data only"),
    simple("view_sessions", "View sessions", "Sessions with a product view.", "view_sessions", WEB,
           "sessions with a view", "session", "web data only"),
    simple("cart_sessions", "Cart sessions",
           "Sessions that added to cart at or after the first view.", "ordered_cart_sessions", WEB,
           "sessions with view then cart", "session", "web data only"),
    simple("ordered_purchase_sessions", "Ordered purchase sessions",
           "Sessions with view, then cart, then purchase.", "ordered_purchase_sessions", WEB,
           "sessions with view, cart, purchase in order", "session", "web data only"),
    simple("purchase_sessions", "Purchase sessions", "Sessions with any transaction.",
           "purchase_sessions", WEB, "sessions with a transaction", "session", "web data only"),
    ratio("view_to_cart_rate", "View-to-cart rate",
          "Share of view sessions that then add to cart (strict order).", "cart_sessions",
          "view_sessions", WEB, "cart_sessions / view_sessions", "web data only"),
    ratio("cart_to_purchase_rate", "Cart-to-purchase rate",
          "Share of cart sessions that then purchase (strict order).", "ordered_purchase_sessions",
          "cart_sessions", WEB, "ordered_purchase_sessions / cart_sessions", "web data only"),
    ratio("session_conversion", "Session conversion",
          "Share of all sessions with a purchase, in any order.", "purchase_sessions", "sessions",
          WEB, "purchase_sessions / sessions", "web data only"),
]


class NoAlias(yaml.SafeDumper):
    def ignore_aliases(self, data):
        return True


def write(name, payload):
    text = yaml.dump({"version": 2, **payload}, Dumper=NoAlias, sort_keys=False, width=100)
    (OUT / name).write_text("# Generated by dbt/write_semantic.py\n" + text)


def main():
    write("semantic_models.yml", {"semantic_models": SEMANTIC_MODELS})
    write("metrics.yml", {"metrics": METRICS})
    write("time_spine.yml", {"models": [{
        "name": "metricflow_time_spine",
        "time_spine": {"standard_granularity_column": "date_day"},
        "columns": [{"name": "date_day", "granularity": "day"}]}]})
    lines = ["# Metric dictionary", "",
             "Generated from `dbt/write_semantic.py`. MetricFlow holds the definitions.", ""]
    for m in METRICS:
        meta = m["config"]["meta"]
        lines += [f"## {m['label']} (`{m['name']}`)", "", m["description"], "",
                  f"- Owner: {meta['owner']}", f"- Formula: {meta['formula']}",
                  f"- Grain: {meta['grain']}", f"- Filters: {meta['filters']}",
                  f"- Example: `{meta['example']}`", ""]
    lines += ["## Missing customers and the partial month", "",
              "Sales with no customer count in revenue and orders, and are left out of every "
              "customer metric. December 2011 ends on the 9th: it is flagged partial, excluded "
              "from year on year comparisons and from retention."]
    (Path(__file__).parents[1] / "docs" / "metric-dictionary.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
