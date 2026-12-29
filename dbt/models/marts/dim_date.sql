with days as (
    select cast(unnest(generate_series(date '2009-12-01', date '2015-12-31', interval 1 day)) as date)
        as date_day
)
select
    date_day,
    year(date_day) as year_number,
    cast(date_trunc('month', date_day) as date) as month_start,
    isodow(date_day) as iso_weekday,
    dayname(date_day) as weekday_name,
    cast(date_trunc('month', date_day) as date) in (
        {%- for m in var('partial_months') %}date '{{ m }}'{% if not loop.last %}, {% endif %}{% endfor -%}
    ) as is_partial_month
from days
