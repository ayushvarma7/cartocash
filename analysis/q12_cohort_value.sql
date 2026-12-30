-- Q12. Cumulative net revenue per acquired customer, by first-order month and age.
-- Only complete months are used. A cell is blank until the whole cohort has reached that age.
-- This is revenue to date, not a forecast of lifetime value.
with line as (
    select f.customer_key, c.first_order_month as cohort_month,
        date_diff('month', c.first_order_month, f.order_date) as age, f.signed_amount
    from marts.fct_order_line f
    join marts.dim_customer c using (customer_key)
    join marts.dim_date d on d.date_day = f.order_date
    where f.customer_key <> -1 and not d.is_partial_month and c.first_order_month is not null
),
last_month as (select max(month_start) as m from marts.dim_date where not is_partial_month
               and date_day in (select order_date from marts.fct_order_line)),
cohort as (select cohort_month, count(distinct customer_key) as customers from line
           where age = 0 group by 1),
ages as (select unnest([0, 1, 3, 6, 12]) as age)
select c.cohort_month, c.customers, a.age as months_since_first,
    case when date_diff('month', c.cohort_month, l.m) >= a.age then
        round(sum(x.signed_amount) / c.customers, 2) end as cumulative_net_per_customer
from cohort c cross join ages a cross join last_month l
left join line x on x.cohort_month = c.cohort_month and x.age <= a.age
group by c.cohort_month, c.customers, a.age, l.m
order by 1, 3
