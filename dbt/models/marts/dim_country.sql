select country as country_name, country = 'United Kingdom' as is_uk
from {{ ref('fct_order_line') }}
group by country
