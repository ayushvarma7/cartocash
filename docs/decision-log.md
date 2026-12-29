# Decision log

Rules 1 to 5 were written on 2026-12-29 from the source profile (`results/profile.json`),
before any revenue figure was calculated.

## 1. Overlap between the two sheets
Both sheets hold the same 22,523 rows for 1 to 9 December 2010. A row from the second sheet
(Year 2010-2011) is flagged as overlap when an identical row exists in the first sheet, matched
one for one (all eight source columns). The rule is driven by the data, not by hard-coded dates.

## 2. Exact repeats within one sheet
11,812 rows repeat another row exactly. They are **kept** in revenue and flagged. The source has
no line number, so a second identical line can be a real second scan. Removing them would be
guessing. The size of their effect is reported in the revenue bridge notes.

## 3. Missing customer
Rows with no customer are included in revenue and order counts and assigned to the Unknown
customer (key -1). They are excluded from customer counts, cohorts, retention and segments.

## 4. Non-product codes
Codes are trimmed and upper-cased first (5,305 raw codes become fewer). Non-product codes are an
explicit list in `dbt/seeds/non_product_codes.csv`, not a pattern, because some unusual codes
(DCGS..., PADS, SP1002) are real goods. Postage, carriage, discounts, manual entries, fees, bad
debt, adjustments, samples, test rows and gift vouchers are excluded from revenue, each as its
own step in the revenue bridge. Vouchers are excluded because selling one is not yet a sale.

## 5. Sales, cancellations and odd values
- Sale: invoice does not start with C, quantity > 0, price > 0.
- Cancellation: invoice starts with C and price > 0. Its amount is negative.
- Price of zero: excluded (no value; includes stock notes such as "damages").
- Negative price: only bad debt adjustments, excluded under rule 4.
- Negative quantity without C: all have a price of zero, so they are stock adjustments.
- Cancellations are not matched back to an original invoice; the source has no reference.
  A cancellation counts in the month it was raised.

## 6. Partial month
The source ends on 9 December 2011. December 2011 is flagged partial, left out of year on year
comparisons and treated as not yet observed in retention.

## 7. Stack and versions
dbt 1.x (dbt-core 1.12.8), dbt-duckdb 1.12.0, dbt-metricflow 0.16.0, DuckDB 2.0.1. Extra
libraries beyond the listed tools: pandas and openpyxl (read Excel), numpy and scipy (experiment
statistics), matplotlib (static charts). dbt v2 is a rewrite of the engine with different
adapter support, so this project stays on 1.x.

## 8. Web data
Retailrocket needs a Kaggle login, which was not available. `ingest/generate_web.py` writes a
seeded event set in the same file layout, marked `data_origin = generated`. Its rates were chosen
by hand, so funnel results demonstrate the method only.
