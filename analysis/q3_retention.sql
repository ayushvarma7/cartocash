-- Q3. Retention by first-purchase month, compared at the same age. Blank = not yet observable.
-- The December 2009 cohort includes customers who were already buying before the data starts.
select cohort_month, any_value(cohort_size) as cohort_size,
    round(max(retention_rate) filter (where months_since_first = 1), 4) as month_1,
    round(max(retention_rate) filter (where months_since_first = 3), 4) as month_3,
    round(max(retention_rate) filter (where months_since_first = 6), 4) as month_6,
    round(max(retention_rate) filter (where months_since_first = 12), 4) as month_12
from marts.mart_customer_cohort
group by cohort_month
order by cohort_month
