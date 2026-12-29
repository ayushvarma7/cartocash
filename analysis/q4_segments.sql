-- Q4. Which segments matter most and who has gone quiet? Rules (as of the day after the last sale):
--   champion         bought in the last 90 days and has 5+ orders
--   active_repeat    bought in the last 180 days and has 2+ orders (not champion)
--   recent_one_time  bought in the last 180 days, 1 order
--   quiet_repeat     no purchase for more than 180 days, 2+ orders
--   lapsed_one_time  no purchase for more than 180 days, 1 order
select segment, count(*) as customers,
    round(count(*) / sum(count(*)) over (), 4) as customer_share,
    round(sum(monetary)::double, 2) as net_revenue,
    round(sum(monetary)::double / sum(sum(monetary)::double) over (), 4) as revenue_share,
    median(recency_days) as median_recency_days, median(frequency) as median_orders
from marts.mart_customer_rfm
group by segment
order by net_revenue desc
