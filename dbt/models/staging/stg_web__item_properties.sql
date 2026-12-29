{{ config(tags=['web']) }}
select distinct
    make_timestamp(cast("timestamp" as bigint) * 1000) as changed_at,
    cast(itemid as bigint) as item_id,
    property,
    value
from {{ source('raw', 'item_properties') }}
