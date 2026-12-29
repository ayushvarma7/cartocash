-- One row per stock code. Naming rule: the description used on most sale lines,
-- ties broken by the most recent use.
with lines as (
    select * from {{ ref('fct_order_line') }}
),
descriptions as (
    select stock_code, description, line_type, invoiced_at
    from {{ ref('int_retail__valid_lines') }}
    where line_type <> 'excluded' and description is not null
),
ranked as (
    select stock_code, description,
        row_number() over (
            partition by stock_code
            order by count(*) filter (where line_type = 'sale') desc, max(invoiced_at) desc, description
        ) as choice
    from descriptions
    group by stock_code, description
)
select
    lines.stock_code,
    coalesce(max(ranked.description), 'No description') as description,
    min(lines.order_date) as first_seen_date,
    max(lines.order_date) as last_seen_date
from lines
left join ranked on ranked.stock_code = lines.stock_code and ranked.choice = 1
group by lines.stock_code
