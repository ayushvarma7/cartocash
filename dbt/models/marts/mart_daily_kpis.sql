-- One row per day and country. active_customers and orders are not additive across days.
with lines as (
    select order_date, country,
        sum(gross_amount) as gross_revenue,
        sum(cancelled_amount) as cancelled_value,
        sum(signed_amount) as net_revenue,
        count(distinct invoice) filter (where not is_cancellation) as orders,
        count(distinct customer_key) filter (where customer_key <> -1 and not is_cancellation)
            as active_customers
    from {{ ref('fct_order_line') }}
    group by order_date, country
),
new_customers as (
    select first_order_date as order_date, country, count(*) as new_customers
    from {{ ref('dim_customer') }}
    where first_order_date is not null
    group by all
)
select
    cast(lines.order_date as varchar) || '|' || lines.country as kpi_key,
    lines.order_date,
    lines.country,
    cast(lines.gross_revenue as decimal(18, 4)) as gross_revenue,
    cast(lines.cancelled_value as decimal(18, 4)) as cancelled_value,
    cast(lines.net_revenue as decimal(18, 4)) as net_revenue,
    lines.orders,
    lines.active_customers,
    coalesce(new_customers.new_customers, 0) as new_customers,
    calendar.is_partial_month
from lines
join {{ ref('dim_date') }} as calendar on calendar.date_day = lines.order_date
left join new_customers
    on new_customers.order_date = lines.order_date and new_customers.country = lines.country
