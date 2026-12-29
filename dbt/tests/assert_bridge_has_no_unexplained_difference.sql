select * from {{ ref('ops_revenue_bridge') }}
where step = 'unexplained_difference' and amount <> 0
