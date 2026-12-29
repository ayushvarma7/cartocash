-- Q6. Where does the web funnel lose visitors, by hour (UTC), weekday and category?
-- A different shop from the revenue questions. Check data_origin before reading anything into it.
with s as (
    select *, dayname(session_date) as weekday from marts.fct_web_session
),
cuts as (
    select 'all' as cut, 'all' as value, * from s
    union all select 'hour_utc', lpad(start_hour_utc::varchar, 2, '0'), * from s
    union all select 'weekday', weekday, * from s
    union all select 'category', first_view_category, * from s
)
select cut, value,
    count(*) as sessions,
    count(*) filter (where reached_view) as view_sessions,
    count(*) filter (where ordered_cart) as strict_cart_sessions,
    count(*) filter (where ordered_purchase) as strict_purchase_sessions,
    count(*) filter (where reached_cart) as loose_cart_sessions,
    count(*) filter (where reached_purchase) as loose_purchase_sessions,
    round(count(*) filter (where ordered_cart) / nullif(count(*) filter (where reached_view), 0), 4)
        as view_to_cart,
    round(count(*) filter (where ordered_purchase)
        / nullif(count(*) filter (where ordered_cart), 0), 4) as cart_to_purchase,
    min(data_origin) as data_origin
from cuts
group by cut, value
order by cut, value
