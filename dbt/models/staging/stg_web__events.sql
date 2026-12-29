{{ config(tags=['web']) }}
-- One row per distinct event. Exact repeats of an event are dropped.
select distinct
    cast("timestamp" as bigint) as event_ms,
    make_timestamp(cast("timestamp" as bigint) * 1000) as event_at,
    cast(visitorid as bigint) as visitor_id,
    event as event_type,
    cast(itemid as bigint) as item_id,
    cast(transactionid as bigint) as transaction_id,
    data_origin
from {{ source('raw', 'events') }}
