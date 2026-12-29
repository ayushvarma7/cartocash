select line_id from {{ ref('fct_order_line') }}
where order_date < date '2009-12-01' or order_date > date '2011-12-09'
