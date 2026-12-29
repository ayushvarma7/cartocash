{{ config(tags=['web']) }}
-- Events with a session number. A new session starts after MORE than the gap of inactivity;
-- midnight does not split a session. Simultaneous events are ordered view, cart, purchase.
with events as (
    select *,
        case event_type when 'view' then 1 when 'addtocart' then 2 else 3 end as event_rank
    from {{ ref('stg_web__events') }}
),
gaps as (
    select *,
        event_ms - lag(event_ms) over (
            partition by visitor_id order by event_ms, event_rank, item_id, transaction_id) as gap_ms
    from events
),
numbered as (
    select *,
        sum(case when gap_ms is null or gap_ms > {{ var('session_gap_minutes') }} * 60000
                 then 1 else 0 end) over (
            partition by visitor_id order by event_ms, event_rank, item_id, transaction_id
            rows between unbounded preceding and current row) as session_number
    from gaps
)
select
    cast(visitor_id as varchar) || '-' || cast(session_number as bigint) as session_id,
    visitor_id,
    cast(session_number as bigint) as session_number,
    event_ms,
    event_at,
    event_type,
    event_rank,
    item_id,
    transaction_id,
    data_origin
from numbered
