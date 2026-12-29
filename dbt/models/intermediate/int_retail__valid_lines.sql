-- Applies the rules in docs/decision-log.md. Excluded lines stay, with a reason.
with lines as (
    select * from {{ ref('stg_retail__lines') }}
),
codes as (
    select upper(stock_code) as stock_code, category from {{ ref('non_product_codes') }}
),
classified as (
    select lines.*,
        case
            when is_overlap then 'overlap'
            when codes.category is not null then codes.category
            when unit_price = 0 then 'zero_price'
            when unit_price < 0 then 'negative_price'
            when not is_cancellation and quantity <= 0 then 'negative_quantity'
        end as exclusion_reason
    from lines
    left join codes using (stock_code)
)
select *,
    case
        when exclusion_reason is not null then 'excluded'
        when is_cancellation then 'cancellation'
        else 'sale'
    end as line_type
from classified
