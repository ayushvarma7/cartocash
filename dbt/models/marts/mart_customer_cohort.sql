-- Cohort month x months since first order. Cells that cannot have been observed yet are
-- absent (blank when pivoted), never zero. Partial months do not count as observed.
with orders as (
    select customer_key, cast(date_trunc('month', order_date) as date) as order_month, order_amount
    from {{ ref('fct_order') }}
    where customer_key <> -1 and not is_cancellation
),
last_complete as (
    select max(order_month) as month_start
    from orders
    where order_month not in (
        {%- for m in var('partial_months') %}date '{{ m }}'{% if not loop.last %}, {% endif %}{% endfor -%}
    )
),
firsts as (
    select customer_key, min(order_month) as cohort_month from orders group by customer_key
),
sizes as (
    select cohort_month, count(*) as cohort_size from firsts group by cohort_month
),
cells as (
    select sizes.cohort_month, sizes.cohort_size, offsets.months_since_first
    from sizes
    cross join last_complete
    cross join lateral (
        select unnest(range(date_diff('month', sizes.cohort_month, last_complete.month_start) + 1))
            as months_since_first
    ) as offsets
),
activity as (
    select firsts.cohort_month,
        date_diff('month', firsts.cohort_month, orders.order_month) as months_since_first,
        count(distinct orders.customer_key) as active_customers,
        sum(orders.order_amount) as revenue
    from orders
    join firsts using (customer_key)
    group by 1, 2
)
select
    cast(cells.cohort_month as varchar) || '|' || cells.months_since_first as cohort_key,
    cells.cohort_month,
    cast(cells.months_since_first as integer) as months_since_first,
    cells.cohort_size,
    coalesce(activity.active_customers, 0) as active_customers,
    coalesce(activity.active_customers, 0) / cells.cohort_size as retention_rate,
    cast(coalesce(activity.revenue, 0) as decimal(18, 4)) as sales_amount
from cells
left join activity using (cohort_month, months_since_first)
