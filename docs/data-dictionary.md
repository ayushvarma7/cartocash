# Data dictionary

Column names and types for every mart are enforced in `dbt/models/marts/_marts.yml`.

| Model | Grain | Notes |
|---|---|---|
| raw.retail_lines | source row | text, with sheet, row number, file, month, load time |
| raw.events, raw.item_properties | source row | `data_origin` in events: retailrocket, generated or fixture |
| raw.load_audit | load attempt | successes and failures |
| stg_retail__lines | source row | typed; flags overlap, exact repeat, cancellation, non-product, missing customer |
| stg_web__events, stg_web__item_properties | distinct event / change | |
| int_retail__valid_lines | source row | `line_type` sale, cancellation or excluded with `exclusion_reason` |
| int_web__sessions | event | session number, 30 minute rule |
| dim_customer | customer | -1 is Unknown; segment, first order month |
| dim_product | stock code | one chosen description |
| dim_date, dim_country | day, country | `is_partial_month` |
| dim_web_item_history | item period | SCD2 of category and availability |
| fct_order_line | sale or cancellation line | incremental; `signed_amount` = gross - cancelled |
| fct_order | invoice | |
| fct_web_session | session | loose `reached_*` and strict `ordered_*` flags |
| mart_customer_cohort | cohort month x months since | immature cells absent |
| mart_customer_rfm | identified customer | recency, frequency, value, segment |
| mart_daily_kpis | day x country | customer counts are not additive |
| mart_funnel_daily | day x step | |
| ops_load_audit, ops_revenue_bridge | load, adjustment step | |
