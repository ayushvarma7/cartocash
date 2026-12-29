-- From the raw sum of quantity x price to net revenue, one named step per rule.
with raw_total as (
    select count(*) as line_rows,
        sum(cast(quantity as integer) * cast(price as decimal(18, 4))) as amount
    from {{ source('raw', 'retail_lines') }}
),
removed as (
    select exclusion_reason, count(*) as line_rows, sum(line_amount) as amount
    from {{ ref('int_retail__valid_lines') }}
    where line_type = 'excluded'
    group by exclusion_reason
),
reasons(step_order, exclusion_reason) as (
    values (2, 'overlap'), (3, 'postage'), (4, 'discount'), (5, 'manual'), (6, 'fee'),
           (7, 'bad_debt'), (8, 'adjustment'), (9, 'samples'), (10, 'test'), (11, 'gift_voucher'),
           (12, 'zero_price'), (13, 'negative_price'), (14, 'negative_quantity')
),
steps as (
    select 1 as step_order, 'raw_quantity_x_price' as step, line_rows, amount from raw_total
    union all
    select reasons.step_order, 'remove_' || reasons.exclusion_reason,
        coalesce(removed.line_rows, 0), coalesce(-removed.amount, 0)
    from reasons left join removed using (exclusion_reason)
),
fact as (
    select count(*) as line_rows, coalesce(sum(signed_amount), 0) as amount
    from {{ ref('fct_order_line') }}
),
all_steps as (
    select * from steps
    union all
    select 15, 'net_revenue', line_rows, amount from fact
    union all
    select 16, 'unexplained_difference', 0,
        (select sum(amount) from steps) - (select amount from fact)
)
select
    step_order,
    step,
    cast(line_rows as bigint) as line_rows,
    cast(amount as decimal(18, 4)) as amount,
    cast(case when step_order <= 14 then sum(amount) over (order by step_order) else amount end
        as decimal(18, 4)) as running_total
from all_steps
