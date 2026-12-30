-- Q1. How did net revenue change year on year, and how much came from customers, frequency and
-- order value? Two full 12-month windows; December 2011 is partial and left out.
-- Log decomposition: each factor's share of the change in identified gross revenue
-- (customers x orders per customer x average order value) adds up exactly.
-- The last column repeats year 2 average order value without orders that were fully cancelled
-- the same day (same customer, same total), so one reversed order cannot drive the story.
with invoices as (
    select invoice, customer_key, order_date, is_cancellation,
        abs(sum(signed_amount)) as total
    from marts.fct_order_line where customer_key <> -1
    group by all
),
reversed as (
    select s.invoice from invoices s join invoices c
      on c.customer_key = s.customer_key and c.order_date = s.order_date and c.total = s.total
     and c.is_cancellation and not s.is_cancellation
),
lines as (
    select *,
        case when order_date between date '2009-12-01' and date '2010-11-30' then 'y1'
             when order_date between date '2010-12-01' and date '2011-11-30' then 'y2' end as yr
    from marts.fct_order_line
),
y as (
    select yr,
        sum(signed_amount)::double as net,
        sum(cancelled_amount)::double as cancelled,
        sum(gross_amount) filter (where customer_key = -1)::double as unknown_gross,
        sum(gross_amount) filter (where customer_key <> -1)::double as known_gross,
        sum(gross_amount) filter (where customer_key <> -1
            and invoice not in (select invoice from reversed))::double
            / count(distinct invoice) filter (where customer_key <> -1 and not is_cancellation
            and invoice not in (select invoice from reversed)) as aov_excl_reversed,
        count(distinct customer_key) filter (where customer_key <> -1 and not is_cancellation)
            as customers,
        count(distinct invoice) filter (where customer_key <> -1 and not is_cancellation)
            as orders
    from lines where yr is not null group by yr
),
w as (
    select a.net as net_y1, b.net as net_y2,
        a.customers as customers_y1, b.customers as customers_y2,
        a.orders / a.customers as frequency_y1, b.orders / b.customers as frequency_y2,
        a.known_gross / a.orders as aov_y1, b.known_gross / b.orders as aov_y2,
        a.aov_excl_reversed as aov_x_y1, b.aov_excl_reversed as aov_x_y2,
        b.known_gross - a.known_gross as known_change,
        b.unknown_gross - a.unknown_gross as unknown_change,
        -(b.cancelled - a.cancelled) as cancellation_change,
        ln(b.known_gross / a.known_gross) as total_log,
        ln(b.customers / a.customers) as customer_log,
        ln((b.orders / b.customers) / (a.orders / a.customers)) as frequency_log,
        ln((b.known_gross / b.orders) / (a.known_gross / a.orders)) as aov_log
    from y a, y b where a.yr = 'y1' and b.yr = 'y2'
)
select
    round(net_y1, 2) as net_y1, round(net_y2, 2) as net_y2,
    round(net_y2 - net_y1, 2) as net_change, round(net_y2 / net_y1 - 1, 4) as net_change_pct,
    customers_y1, customers_y2,
    round(frequency_y1, 3) as orders_per_customer_y1,
    round(frequency_y2, 3) as orders_per_customer_y2,
    round(aov_y1, 2) as aov_y1, round(aov_y2, 2) as aov_y2,
    round(known_change * customer_log / total_log, 2) as from_customer_count,
    round(known_change * frequency_log / total_log, 2) as from_order_frequency,
    round(known_change * aov_log / total_log, 2) as from_order_value,
    round(unknown_change, 2) as from_sales_without_customer,
    round(cancellation_change, 2) as from_cancellations,
    round(aov_x_y1, 2) as aov_y1_excl_same_day_reversals,
    round(aov_x_y2, 2) as aov_y2_excl_same_day_reversals
from w
