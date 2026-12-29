-- Q5. What do cancellations cost and are they concentrated?
with by_product as (
    select stock_code as name, sum(cancelled_amount)::double as cancelled
    from marts.fct_order_line where is_cancellation group by 1
),
by_customer as (
    select customer_key::varchar as name, sum(cancelled_amount)::double as cancelled
    from marts.fct_order_line where is_cancellation group by 1
),
invoices as (
    select invoice, sum(cancelled_amount)::double as cancelled
    from marts.fct_order_line where is_cancellation group by 1
),
totals as (
    select sum(gross_amount)::double as gross, sum(cancelled_amount)::double as cancelled
    from marts.fct_order_line
),
top as (
    select 'products' as dimension, cancelled, row_number() over (order by cancelled desc) as n
    from by_product
    union all
    select 'customers', cancelled, row_number() over (order by cancelled desc) from by_customer
    union all
    select 'invoices', cancelled, row_number() over (order by cancelled desc) from invoices
)
select dimension, k as top_n,
    round(sum(top.cancelled), 2) as cancelled_value,
    round(sum(top.cancelled) / any_value(totals.cancelled), 4) as share_of_all_cancelled,
    round(any_value(totals.cancelled), 2) as all_cancelled_value,
    round(any_value(totals.cancelled) / any_value(totals.gross), 4) as cancelled_share_of_gross
from top, totals, (values (2), (10), (50)) as sizes(k)
where top.n <= k
group by dimension, k
order by dimension, k
