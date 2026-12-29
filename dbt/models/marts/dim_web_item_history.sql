{{ config(tags=['web']) }}
-- SCD2: one row per item per period of unchanged category and availability.
with changes as (
    select item_id, changed_at,
        max(value) filter (where property = 'categoryid') as category_id,
        max(value) filter (where property = 'available') as available
    from {{ ref('stg_web__item_properties') }}
    group by item_id, changed_at
),
filled as (
    select item_id, changed_at,
        last_value(category_id ignore nulls) over history as category_id,
        last_value(available ignore nulls) over history as available
    from changes
    window history as (partition by item_id order by changed_at
                       rows between unbounded preceding and current row)
),
flagged as (
    select *,
        row_number() over history = 1
        or category_id is distinct from lag(category_id) over history
        or available is distinct from lag(available) over history as is_change
    from filled
    window history as (partition by item_id order by changed_at)
),
periods as (
    select item_id, changed_at as valid_from, category_id, available,
        lead(changed_at) over (partition by item_id order by changed_at) as valid_to
    from flagged
    where is_change
)
select
    cast(item_id as varchar) || '|' || cast(valid_from as varchar) as item_history_key,
    item_id,
    category_id,
    available = '1' as is_available,
    valid_from,
    valid_to,
    valid_to is null as is_current
from periods
