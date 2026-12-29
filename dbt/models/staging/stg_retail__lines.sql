-- One row per source line, typed, with flags. Nothing is removed here.
{% set raw_columns = "invoice, stock_code, description, quantity, invoice_date, price, customer_id, country" %}
with source as (
    select *, min(source_sheet) over (partition by {{ raw_columns }}) as first_sheet
    from {{ source('raw', 'retail_lines') }}
),
matched as (
    select *,
        count(*) filter (where source_sheet = first_sheet)
            over (partition by {{ raw_columns }}) as first_sheet_copies,
        row_number() over (
            partition by source_sheet, {{ raw_columns }}
            order by cast(source_row as bigint)) as occurrence
    from source
),
typed as (
    select
        source_sheet || '#' || source_row as line_id,
        invoice,
        upper(trim(stock_code)) as stock_code,
        nullif(trim(description), '') as description,
        cast(quantity as integer) as quantity,
        cast(invoice_date as timestamp) as invoiced_at,
        cast(price as decimal(18, 4)) as unit_price,
        cast(customer_id as bigint) as customer_id,
        trim(country) as country,
        source_sheet,
        source_file,
        load_month,
        loaded_at,
        source_sheet <> first_sheet and occurrence <= first_sheet_copies as is_overlap,
        occurrence > 1 as occurs_again
    from matched
)
select
    * exclude (occurs_again),
    cast(quantity * unit_price as decimal(18, 4)) as line_amount,
    occurs_again and not is_overlap as is_exact_repeat,
    invoice like 'C%' as is_cancellation,
    stock_code in (select upper(stock_code) from {{ ref('non_product_codes') }}) as is_non_product,
    customer_id is null as is_missing_customer
from typed
