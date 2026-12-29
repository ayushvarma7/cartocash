{{ config(tags=['web']) }}
-- One row per session. "reached_*" is loose (step happened at all); "ordered_*" is strict
-- (cart not before the first view, purchase not before that cart).
with events as (
    select * from {{ ref('int_web__sessions') }}
),
first_view as (
    select session_id, min(event_ms) as view_ms, arg_min(item_id, (event_ms, item_id)) as item_id
    from events where event_type = 'view' group by session_id
),
first_cart as (
    select events.session_id, min(events.event_ms) as cart_ms
    from events join first_view using (session_id)
    where events.event_type = 'addtocart' and events.event_ms >= first_view.view_ms
    group by events.session_id
),
ordered_buy as (
    select events.session_id
    from events join first_cart using (session_id)
    where events.event_type = 'transaction' and events.event_ms >= first_cart.cart_ms
    group by events.session_id
),
sessions as (
    select session_id, visitor_id, session_number,
        min(event_at) as started_at,
        max(event_at) as ended_at,
        count(*) as event_count,
        count(distinct item_id) filter (where event_type = 'view') as items_viewed,
        bool_or(event_type = 'view') as reached_view,
        bool_or(event_type = 'addtocart') as reached_cart,
        bool_or(event_type = 'transaction') as reached_purchase,
        min(data_origin) as data_origin
    from events
    group by session_id, visitor_id, session_number
)
select
    sessions.session_id,
    sessions.visitor_id,
    sessions.session_number,
    cast(sessions.started_at as date) as session_date,
    sessions.started_at,
    sessions.ended_at,
    date_diff('second', sessions.started_at, sessions.ended_at) as duration_seconds,
    sessions.event_count,
    sessions.items_viewed,
    hour(sessions.started_at) as start_hour_utc,
    sessions.reached_view,
    sessions.reached_cart,
    sessions.reached_purchase,
    first_cart.session_id is not null as ordered_cart,
    ordered_buy.session_id is not null as ordered_purchase,
    coalesce(history.category_id, 'Unknown') as first_view_category,
    sessions.data_origin
from sessions
left join first_view using (session_id)
left join first_cart using (session_id)
left join ordered_buy using (session_id)
left join {{ ref('dim_web_item_history') }} as history
    on history.item_id = first_view.item_id
    and make_timestamp(first_view.view_ms * 1000) >= history.valid_from
    and (history.valid_to is null or make_timestamp(first_view.view_ms * 1000) < history.valid_to)
