# Building the Tableau Public dashboard (needs a person)

Status: **pending**. The PNGs in `screenshots/` are matplotlib previews, not Tableau.

## Before you start
1. Install Tableau Public (free) and make an account. Published work is visible to everyone.
2. First check that it opens `exports/monthly_kpis.csv` (Connect, Text file). If CSV is not
   offered, convert the exports to one Excel workbook and connect to that.
3. Run `make export` so the CSVs are current.
4. If `funnel_steps.csv` says `data_origin = generated`, either leave the funnel page out or keep
   a large "Generated data, not a real shop" title on it. Do not publish it unlabelled.

Add each CSV as its own data source; do not join them.

## Page 1: Executive. Title: "Sales were flat: customers ordered less often"
| Sheet | Source | Build |
|---|---|---|
| 4 headline tiles | monthly_kpis | Net revenue, orders, average order value, active customers for the latest complete month, each with the same month a year earlier |
| Monthly net revenue | monthly_kpis | `month` on columns (exact date), `net_revenue` on rows, colour by `is_partial_month` |
| Revenue by country | country_monthly | `country` on rows, SUM(net_revenue), top 10 filter |
| Revenue bridge | revenue_bridge | Gantt bar: rows before `net_revenue`, start at `running_total - amount`, size `amount` |

Average order value across months must be SUM(gross_revenue) / SUM(orders), never AVG.
Active customers must not be summed across months.

## Page 2: Customers. Title: "About one in five new customers returns the next month"
| Sheet | Source | Build |
|---|---|---|
| Retention heatmap | cohort_retention | `cohort_month` rows, `months_since_first` columns, colour AVG(retention_rate). Leave missing cells blank (Analysis, Table Layout, do not show missing values as zero) |
| Segments | segments | bar of `net_revenue` by `segment`, label `customers`; add the rule text from analysis/q4_segments.sql as a caption |
| New against returning | new_vs_returning | stacked area of `gross_revenue` by `customer_type` |

## Page 3: Funnel. Title must say which shop or that the data is generated
| Sheet | Source |
|---|---|
| Step counts and rates | funnel_steps (`strict_sessions`, `strict_rate_from_previous`) |
| Drop-off by category | funnel_by_category (`view_to_cart_rate`, top 15 by `view_sessions`) |
| Time to purchase | time_to_purchase (`bucket`, `buyers`) |

## Every page
Put the metric definitions (from docs/metric-dictionary.md) in a text box, note that December 2011
is partial, and credit: "Online Retail II, D. Chen, UCI, CC BY 4.0". For real Retailrocket data add
"Retailrocket, CC BY-NC-SA 4.0, non-commercial".

## After publishing
1. Test each filter. 2. Check the ten numbers in `results/dashboard_tieout.csv` on screen.
3. Put the public link in README.md and screenshots in `dashboard/screenshots/tableau_*.png`.
4. Save the workbook into `dashboard/workbook/`.

## Page 4: Timing and baskets
Data: `weekday_hour.csv` (heatmap: weekday rows, hour columns, orders as colour) and
`basket_pairs.csv` (bar of lift, with orders together as a label). State that lift is not causation.

## Page 5: Value and returns
Data: `cohort_value.csv` (lines of cumulative net revenue per customer at 0, 3, 6 and 12 months;
keep blanks blank) and `return_timing.csv` (bar of share of cancelled value). State that the first
cohort includes existing customers and that matching cancellations to sales is an estimate.
