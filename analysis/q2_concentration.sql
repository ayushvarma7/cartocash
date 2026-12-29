-- Q2. Which countries and products drive net revenue, and how concentrated is it?
with country as (
    select 'country' as kind, country as name, sum(signed_amount)::double as net
    from marts.fct_order_line group by country
),
product as (
    select 'product' as kind, p.description || ' [' || f.stock_code || ']' as name,
        sum(f.signed_amount)::double as net
    from marts.fct_order_line f join marts.dim_product p using (stock_code)
    group by f.stock_code, p.description
),
ranked as (
    select *,
        row_number() over (partition by kind order by net desc, name) as position,
        count(*) over (partition by kind) as members,
        sum(net) over (partition by kind) as total,
        sum(net) over (partition by kind order by net desc, name) as running
    from (select * from country union all select * from product)
)
select kind, position, name, round(net, 2) as net_revenue, round(net / total, 4) as share,
    round(running / total, 4) as cumulative_share, members,
    round(position / members, 4) as top_fraction_of_members
from ranked
where position <= 10
    or position in (ceil(members * 0.01), ceil(members * 0.05), ceil(members * 0.10),
                    ceil(members * 0.20))
order by kind, position
