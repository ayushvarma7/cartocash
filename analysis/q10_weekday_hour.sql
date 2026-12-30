-- Q10. When do orders arrive? Sales by weekday and hour of the invoice time (shop's local clock).
select isodow(invoiced_at) as iso_weekday, dayname(invoiced_at) as weekday,
    hour(invoiced_at) as hour, count(distinct invoice) as orders,
    round(sum(gross_amount), 2) as gross_revenue
from marts.fct_order_line
where not is_cancellation
group by 1, 2, 3
order by 1, 3
