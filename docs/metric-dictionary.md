# Metric dictionary

Generated from `dbt/write_semantic.py`. MetricFlow holds the definitions.

## Gross revenue (`gross_revenue`)

Value of product sale lines. Includes sales with no customer.

- Owner: Retail finance
- Formula: sum(quantity x price) on sale lines
- Grain: order line
- Filters: product sale and cancellation lines; non-product codes, overlap copies and zero prices excluded
- Example: `mf query --metrics gross_revenue --group-by metric_time__month`

## Cancelled value (`cancelled_value`)

Value of cancellation lines, as a positive number, dated when raised.

- Owner: Retail finance
- Formula: -sum(quantity x price) on C invoices
- Grain: order line
- Filters: product sale and cancellation lines; non-product codes, overlap copies and zero prices excluded
- Example: `mf query --metrics cancelled_value --group-by metric_time__month`

## Net revenue (`net_revenue`)

Gross revenue minus cancelled value.

- Owner: Retail finance
- Formula: sum(quantity x price) on sale and cancellation lines
- Grain: order line
- Filters: product sale and cancellation lines; non-product codes, overlap copies and zero prices excluded
- Example: `mf query --metrics net_revenue --group-by metric_time__month`

## Orders (`orders`)

Invoices with at least one product sale line. Cancellations are not orders.

- Owner: Retail finance
- Formula: count(distinct sale invoice)
- Grain: invoice
- Filters: product sale and cancellation lines; non-product codes, overlap copies and zero prices excluded
- Example: `mf query --metrics orders --group-by metric_time__month`

## Average order value (`average_order_value`)

Gross revenue per order. Never average daily averages.

- Owner: Retail finance
- Formula: gross_revenue / orders
- Grain: ratio
- Filters: product sale and cancellation lines; non-product codes, overlap copies and zero prices excluded
- Example: `mf query --metrics average_order_value --group-by metric_time__month`

## Active customers (`active_customers`)

Identified customers with a sale. Not additive over time or country.

- Owner: CRM
- Formula: count(distinct customer_id) on sale lines
- Grain: customer
- Filters: missing customers excluded
- Example: `mf query --metrics active_customers --group-by metric_time__month`

## New customers (`new_customers`)

Identified customers dated at their first order in the data. The first months include existing customers.

- Owner: CRM
- Formula: count(distinct customer) by first order date
- Grain: customer
- Filters: missing customers excluded
- Example: `mf query --metrics new_customers --group-by metric_time__month`

## Repeat customers (`repeat_customers`)

Of customers first seen in the period, those with two or more orders by the end.

- Owner: CRM
- Formula: count(distinct customer with 2+ orders) by first order date
- Grain: customer
- Filters: missing customers excluded
- Example: `mf query --metrics repeat_customers --group-by metric_time__month`

## Repeat purchase rate (`repeat_purchase_rate`)

Share of customers acquired in the period who ordered again. Recent periods are right-censored.

- Owner: CRM
- Formula: repeat_customers / new_customers
- Grain: ratio
- Filters: missing customers excluded
- Example: `mf query --metrics repeat_purchase_rate --group-by metric_time__month`

## Retained customers (`retained_customers`)

Cohort customers active N months after their first order.

- Owner: CRM
- Formula: sum of active customers in cohort cells
- Grain: cohort cell
- Filters: complete months only
- Example: `mf query --metrics retained_customers --group-by metric_time__month`

## Cohort customers (`cohort_customers`)

Size of the cohorts old enough to be observed at month N.

- Owner: CRM
- Formula: sum of cohort size in cohort cells
- Grain: cohort cell
- Filters: complete months only
- Example: `mf query --metrics cohort_customers --group-by metric_time__month`

## Month-N retention (`retention_rate`)

Built on the tested mart mart_customer_cohort. Always group or filter by months since first order.

- Owner: CRM
- Formula: retained_customers / cohort_customers
- Grain: ratio
- Filters: complete months only
- Example: `mf query --metrics retention_rate --group-by metric_time__month`

## Sessions (`sessions`)

Visits split after more than 30 minutes of inactivity.

- Owner: Digital
- Formula: count(distinct session)
- Grain: session
- Filters: web data only
- Example: `mf query --metrics sessions --group-by metric_time__month`

## View sessions (`view_sessions`)

Sessions with a product view.

- Owner: Digital
- Formula: sessions with a view
- Grain: session
- Filters: web data only
- Example: `mf query --metrics view_sessions --group-by metric_time__month`

## Cart sessions (`cart_sessions`)

Sessions that added to cart at or after the first view.

- Owner: Digital
- Formula: sessions with view then cart
- Grain: session
- Filters: web data only
- Example: `mf query --metrics cart_sessions --group-by metric_time__month`

## Ordered purchase sessions (`ordered_purchase_sessions`)

Sessions with view, then cart, then purchase.

- Owner: Digital
- Formula: sessions with view, cart, purchase in order
- Grain: session
- Filters: web data only
- Example: `mf query --metrics ordered_purchase_sessions --group-by metric_time__month`

## Purchase sessions (`purchase_sessions`)

Sessions with any transaction.

- Owner: Digital
- Formula: sessions with a transaction
- Grain: session
- Filters: web data only
- Example: `mf query --metrics purchase_sessions --group-by metric_time__month`

## View-to-cart rate (`view_to_cart_rate`)

Share of view sessions that then add to cart (strict order).

- Owner: Digital
- Formula: cart_sessions / view_sessions
- Grain: ratio
- Filters: web data only
- Example: `mf query --metrics view_to_cart_rate --group-by metric_time__month`

## Cart-to-purchase rate (`cart_to_purchase_rate`)

Share of cart sessions that then purchase (strict order).

- Owner: Digital
- Formula: ordered_purchase_sessions / cart_sessions
- Grain: ratio
- Filters: web data only
- Example: `mf query --metrics cart_to_purchase_rate --group-by metric_time__month`

## Session conversion (`session_conversion`)

Share of all sessions with a purchase, in any order.

- Owner: Digital
- Formula: purchase_sessions / sessions
- Grain: ratio
- Filters: web data only
- Example: `mf query --metrics session_conversion --group-by metric_time__month`

## Missing customers and the partial month

Sales with no customer count in revenue and orders, and are left out of every customer metric. December 2011 ends on the 9th: it is flagged partial, excluded from year on year comparisons and from retention.
