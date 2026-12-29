{{ config(
    materialized='incremental',
    incremental_strategy='delete+insert',
    unique_key='load_month',
    on_schema_change='fail'
) }}
-- One row per valid sale or cancellation line.
-- Incremental strategy: any month reloaded since the last run is deleted and rebuilt whole,
-- so reruns and late files cannot duplicate or strand rows.
select
    line_id,
    invoice,
    stock_code,
    coalesce(customer_id, -1) as customer_key,
    country,
    cast(invoiced_at as date) as order_date,
    invoiced_at,
    line_type,
    is_cancellation,
    is_exact_repeat,
    quantity,
    unit_price,
    cast(case when line_type = 'sale' then line_amount else 0 end as decimal(18, 4)) as gross_amount,
    cast(case when line_type = 'cancellation' then -line_amount else 0 end as decimal(18, 4))
        as cancelled_amount,
    line_amount as signed_amount,
    load_month,
    loaded_at
from {{ ref('int_retail__valid_lines') }}
where line_type in ('sale', 'cancellation')
{% if is_incremental() %}
  and load_month in (
      select load_month
      from {{ ref('int_retail__valid_lines') }}
      group by load_month
      having max(loaded_at) > (select coalesce(max(loaded_at), timestamp '1900-01-01') from {{ this }})
  )
{% endif %}
