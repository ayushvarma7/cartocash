-- Q8. Inputs for the sample size question: baseline add-to-cart rate per visitor and new visitors
-- per day. The calculation is in analysis/experiment/stats.py, run by analysis/run_questions.py.
with v as (
    select visitor_id, bool_or(reached_cart) as added, min(session_date) as first_day
    from marts.fct_web_session group by 1
)
select avg(added::int) as baseline_add_to_cart_rate, count(*) as visitors,
    count(*) / (date_diff('day', min(first_day), max(first_day)) + 1) as new_visitors_per_day
from v
