{{ config(tags=['web']) }}
-- One row per day and funnel step.
with sessions as (
    select * from {{ ref('fct_web_session') }}
),
steps as (
    select session_date, 1 as step_order, 'view' as step,
        count(*) filter (where reached_view) as loose_sessions,
        count(*) filter (where reached_view) as strict_sessions
    from sessions group by session_date
    union all
    select session_date, 2, 'add_to_cart',
        count(*) filter (where reached_cart), count(*) filter (where ordered_cart)
    from sessions group by session_date
    union all
    select session_date, 3, 'purchase',
        count(*) filter (where reached_purchase), count(*) filter (where ordered_purchase)
    from sessions group by session_date
)
select cast(session_date as varchar) || '|' || step as funnel_key, *
from steps
