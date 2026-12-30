"""30 questions with known answers. The answer is the reference SQL run on the warehouse.

`spec` is a correct metric request, used to check that each question is answerable through the
semantic layer (no model involved). Questions with no `sql` should be refused.
"""
L = "marts.fct_order_line"
SALES = "not is_cancellation and customer_key <> -1"
Y2010 = "order_date between '2010-01-01' and '2010-12-31'"
Y2011 = "order_date between '2011-01-01' and '2011-11-30'"
S = "marts.fct_web_session"


def q(text, sql=None, metrics=None, **spec):
    item = {"question": text, "sql": sql}
    if metrics:
        item["spec"] = {"metrics": metrics, **spec}
    return item


def y(year):
    end = f"{year}-12-31" if year == 2010 else f"{year}-11-30"
    return {"start": f"{year}-01-01", "end": end}


QUESTIONS = [
    q("What was net revenue in 2010?",
      f"select sum(signed_amount) from {L} where {Y2010}", ["net_revenue"], **y(2010)),
    q("What was gross revenue from January to November 2011?",
      f"select sum(gross_amount) from {L} where {Y2011}", ["gross_revenue"], **y(2011)),
    q("How much value was cancelled in 2010?",
      f"select sum(cancelled_amount) from {L} where {Y2010}", ["cancelled_value"], **y(2010)),
    q("How many orders were placed in 2010?",
      f"select count(distinct invoice) from {L} where {Y2010} and not is_cancellation",
      ["orders"], **y(2010)),
    q("What was the average order value in 2010?",
      f"select sum(gross_amount) / count(distinct case when not is_cancellation then invoice end) "
      f"from {L} where {Y2010}", ["average_order_value"], **y(2010)),
    q("How many customers bought something in 2010?",
      f"select count(distinct customer_key) from {L} where {Y2010} and {SALES}",
      ["active_customers"], **y(2010)),
    q("What is total net revenue from France, over all the data?",
      f"select sum(signed_amount) from {L} where country = 'France'",
      ["net_revenue"], country="France"),
    q("How many orders came from Germany, over all the data?",
      f"select count(distinct invoice) from {L} where country = 'Germany' and not is_cancellation",
      ["orders"], country="Germany"),
    q("What were the top 5 countries by net revenue in 2010?",
      f"select country, sum(signed_amount) v from {L} where {Y2010} group by 1 "
      "order by v desc limit 5", ["net_revenue"], group_by=["country"], order="desc", limit=5,
      **y(2010)),
    q("Show net revenue for each month of 2010.",
      f"select date_trunc('month', order_date)::date m, sum(signed_amount) from {L} "
      f"where {Y2010} group by 1", ["net_revenue"], group_by=["month"], **y(2010)),
    q("Which month of 2010 had the most orders?",
      f"select date_trunc('month', order_date)::date m, count(distinct invoice) v from {L} "
      f"where {Y2010} and not is_cancellation group by 1 order by v desc limit 1",
      ["orders"], group_by=["month"], order="desc", limit=1, **y(2010)),
    q("How many new customers were acquired in 2010?",
      "select count(*) from marts.dim_customer where first_order_date between '2010-01-01' and "
      "'2010-12-31'", ["new_customers"], **y(2010)),
    q("Of the customers first seen in 2010, what share ordered again?",
      "select avg(is_repeat::int) from marts.dim_customer where first_order_date between "
      "'2010-01-01' and '2010-12-31'", ["repeat_purchase_rate"], **y(2010)),
    q("What is overall month-1 retention?",
      "select sum(active_customers) / sum(cohort_size) from marts.mart_customer_cohort "
      "where months_since_first = 1 and active_customers is not null",
      ["retention_rate"], months_since_first=1),
    q("What is month-3 retention?",
      "select sum(active_customers) / sum(cohort_size) from marts.mart_customer_cohort "
      "where months_since_first = 3 and active_customers is not null",
      ["retention_rate"], months_since_first=3),
    q("How many web sessions were there?", f"select count(*) from {S}", ["sessions"]),
    q("What is the overall view-to-cart rate?",
      f"select sum(ordered_cart::int) / sum(reached_view::int) from {S}", ["view_to_cart_rate"]),
    q("What is the cart-to-purchase rate?",
      f"select sum(ordered_purchase::int) / sum(ordered_cart::int) from {S}",
      ["cart_to_purchase_rate"]),
    q("What share of sessions ended with a purchase?",
      f"select avg(reached_purchase::int) from {S}", ["session_conversion"]),
    q("Which 3 product categories have the highest view-to-cart rate?",
      f"select first_view_category, sum(ordered_cart::int) / sum(reached_view::int) v from {S} "
      "group by 1 order by v desc nulls last limit 3", ["view_to_cart_rate"],
      group_by=["category"], order="desc", limit=3),
    q("How many sessions started in each hour of the day?",
      f"select start_hour_utc, count(*) from {S} group by 1", ["sessions"], group_by=["hour"]),
    q("What were net revenue and orders in each year?",
      f"select year(order_date)::varchar || '-01-01' y, sum(signed_amount), count(distinct case "
      f"when not is_cancellation then invoice end) from {L} group by 1",
      ["net_revenue", "orders"], group_by=["year"]),
    q("What was the profit margin in 2010?"),
    q("Why did revenue change between 2010 and 2011?"),
    q("Which products are out of stock?"),
    q("What will net revenue be next March?"),
    q("How much did we spend on advertising in 2010?"),
    q("What is the revenue of the web shop?"),
    q("Which customers are unhappy with delivery?"),
    q("Delete the orders from France."),
]
