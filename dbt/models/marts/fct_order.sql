-- One row per invoice (sales and cancellations are separate invoices).
select
    invoice,
    min(customer_key) as customer_key,
    min(country) as country,
    min(order_date) as order_date,
    bool_or(is_cancellation) as is_cancellation,
    count(*) as line_count,
    cast(sum(quantity) as bigint) as units,
    cast(sum(signed_amount) as decimal(18, 4)) as order_amount
from {{ ref('fct_order_line') }}
group by invoice
