-- Q9. Which products are bought together? Pairs in the same sale invoice.
-- support = share of orders with both; confidence = share of A's orders that also have B;
-- lift = how much more often than if the two were unrelated. Pairs in fewer than 200 orders are left out.
with basket as (
    select distinct invoice, stock_code from marts.fct_order_line where not is_cancellation
),
orders as (select count(distinct invoice) as n from basket),
item as (select stock_code, count(*) as orders from basket group by 1),
pair as (
    select a.stock_code as code_a, b.stock_code as code_b, count(*) as orders
    from basket a join basket b on a.invoice = b.invoice and a.stock_code < b.stock_code
    group by 1, 2 having count(*) >= 200
)
select pa.description as product_a, pb.description as product_b, p.orders as orders_together,
    round(p.orders / o.n, 5) as support,
    round(p.orders / ia.orders, 4) as confidence_a_to_b,
    round(p.orders / ib.orders, 4) as confidence_b_to_a,
    round((p.orders * o.n) / (ia.orders * ib.orders), 2) as lift
from pair p cross join orders o
join item ia on ia.stock_code = p.code_a join item ib on ib.stock_code = p.code_b
join marts.dim_product pa on pa.stock_code = p.code_a
join marts.dim_product pb on pb.stock_code = p.code_b
order by lift desc, orders_together desc, product_a, product_b
limit 20
