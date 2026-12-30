-- Q11. How long after buying is a line cancelled? Each cancellation line with a customer is matched
-- to the latest earlier sale of the same product to the same customer. The source has no link
-- between the two, so this is an estimate.
with cancel as (
    select line_id, customer_key, stock_code, invoiced_at, cancelled_amount
    from marts.fct_order_line where is_cancellation and customer_key <> -1
),
sale as (
    select customer_key, stock_code, invoiced_at from marts.fct_order_line
    where not is_cancellation and customer_key <> -1
),
matched as (
    select c.cancelled_amount,
        date_diff('day', max(s.invoiced_at), c.invoiced_at) as days
    from cancel c left join sale s on s.customer_key = c.customer_key
        and s.stock_code = c.stock_code and s.invoiced_at <= c.invoiced_at
    group by c.line_id, c.invoiced_at, c.cancelled_amount
)
select case when days is null then '6: no earlier sale found'
            when days = 0 then '1: same day'
            when days <= 7 then '2: 1 to 7 days'
            when days <= 30 then '3: 8 to 30 days'
            when days <= 90 then '4: 31 to 90 days'
            else '5: over 90 days' end as bucket,
    count(*) as cancellation_lines, round(sum(cancelled_amount), 2) as cancelled_value,
    round(sum(cancelled_amount) / sum(sum(cancelled_amount)) over (), 4) as share_of_value
from matched group by 1 order by 1
