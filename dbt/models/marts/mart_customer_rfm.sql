-- One row per identified customer with at least one sale.
-- Segment rules use fixed thresholds so they can be explained and tested at the boundaries.
with orders as (
    select * from {{ ref('fct_order') }}
),
reference as (
    select max(order_date) + 1 as as_of_date from orders where not is_cancellation
),
customers as (
    select
        customer_key,
        max(order_date) filter (where not is_cancellation) as last_order_date,
        count(*) filter (where not is_cancellation) as frequency,
        cast(sum(order_amount) as decimal(18, 4)) as monetary
    from orders
    where customer_key <> -1
    group by customer_key
    having count(*) filter (where not is_cancellation) > 0
),
measured as (
    select customers.*, reference.as_of_date,
        date_diff('day', last_order_date, reference.as_of_date) as recency_days
    from customers cross join reference
)
select
    customer_key,
    as_of_date,
    last_order_date,
    recency_days,
    frequency,
    monetary,
    ntile(5) over (order by recency_days desc, customer_key) as r_score,
    ntile(5) over (order by frequency, customer_key) as f_score,
    ntile(5) over (order by monetary, customer_key) as m_score,
    case
        when recency_days <= 90 and frequency >= 5 then 'champion'
        when recency_days <= 180 and frequency >= 2 then 'active_repeat'
        when recency_days <= 180 then 'recent_one_time'
        when frequency >= 2 then 'quiet_repeat'
        else 'lapsed_one_time'
    end as segment
from measured
