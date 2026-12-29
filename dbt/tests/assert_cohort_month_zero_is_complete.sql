select * from {{ ref('mart_customer_cohort') }}
where months_since_first = 0 and active_customers <> cohort_size
