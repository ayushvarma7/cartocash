-- One row per customer, plus the Unknown member (-1).
with sales as (
    select * from {{ ref('fct_order') }} where customer_key <> -1
),
summary as (
    select
        customer_key,
        min(order_date) filter (where not is_cancellation) as first_order_date,
        count(*) filter (where not is_cancellation) as order_count,
        -- country of the first sale: the semantic layer calls this acquisition_country
        arg_min(country, order_date) filter (where not is_cancellation) as country
    from sales
    group by customer_key
)
select
    summary.customer_key,
    summary.first_order_date,
    cast(date_trunc('month', summary.first_order_date) as date) as first_order_month,
    summary.country,
    summary.order_count,
    summary.order_count >= 2 as is_repeat,
    coalesce(rfm.segment, 'cancellations_only') as segment,
    false as is_unknown
from summary
left join {{ ref('mart_customer_rfm') }} as rfm using (customer_key)
union all
select -1, null, null, 'Unknown', null, false, 'unknown', true
