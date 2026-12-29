-- Q7. Time from a visitor's first view to their first purchase. Visitors who buy after the data
-- ends are missing (right-censored), so long waits are understated.
with v as (
    select visitor_id,
        min(event_ms) filter (where event_type = 'view') as first_view,
        min(event_ms) filter (where event_type = 'transaction') as first_buy,
        min(data_origin) as data_origin
    from intermediate.int_web__sessions group by visitor_id
),
d as (
    select (first_buy - first_view) / 60000.0 as minutes, data_origin from v
    where first_buy >= first_view
)
select count(*) as buyers,
    round(median(minutes), 1) as median_minutes,
    round(quantile_cont(minutes, 0.75), 1) as p75_minutes,
    round(quantile_cont(minutes, 0.90), 1) as p90_minutes,
    round(avg((minutes <= 30)::int), 4) as share_within_30_minutes,
    round(avg((minutes <= 1440)::int), 4) as share_within_1_day,
    min(data_origin) as data_origin
from d
