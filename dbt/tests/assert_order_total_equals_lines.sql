select orders.invoice
from {{ ref('fct_order') }} as orders
join (select invoice, sum(signed_amount) as total from {{ ref('fct_order_line') }} group by invoice)
    as lines using (invoice)
where orders.order_amount <> lines.total
