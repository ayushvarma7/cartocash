# Answers to the eight questions

Every figure is from `results/q*.csv`, produced by `python analysis/run_questions.py`.
Questions 1 to 5 use real transactions (UCI Online Retail II). Questions 6 to 8 use **generated**
web events, so they show the method and say nothing about any real shop.

## 1. Year on year (Dec 2009 to Nov 2010 against Dec 2010 to Nov 2011)
Net revenue rose 1.8%, from £9,188,553 to £9,351,342 (+£162,790). Contributions:
more identified customers +£105,137; fewer orders per customer (4.29 to 4.11) -£367,655;
larger orders (£459.76 to £467.94) +£146,480; more sales with no customer id +£342,457;
more cancellations -£63,629.
**Shows:** growth is small. **Infer:** identified customers order less often. **Cannot show:** why,
or whether some "no customer id" sales are the same customers ordering another way.

## 2. Countries and products
The United Kingdom is 85.5% of net revenue; the next four countries are about 10%. The top 1% of
products (48 of 4,739) earn 18.6%, the top 10% earn 61.6% and the top 20% earn 77.9%.

## 3. Retention
Pooled over the January to May cohorts, month-1 retention was 20.0% in 2010 and 19.6% in 2011,
month-3 24.5% against 18.9%, month-6 23.9% against 19.6%. Newer cohorts look somewhat worse at the
same age and are much smaller. The December 2009 cohort (951 customers, 35% at month 1) includes
customers who were buying before the data starts, so it is not comparable. Cells that cannot be
observed yet are blank.

## 4. Segments
Rules are in `q4_segments.sql`. Champions (1,611 customers, 27.5%) bring 74.7% of identified net
revenue. Quiet repeat buyers (no order for over 180 days, 2+ orders): 1,238 customers, £1,758,861
of past net revenue, median 380 days since last order.

## 5. Cancellations
£719,693, or 3.7% of gross. Two invoices make up 34.1% of it: very large orders cancelled soon
after they were placed (C541433 and C581484, matching 541431 and 581483). The ten largest
customers account for 50.8%.

## 6. Funnel (generated)
197,504 sessions with a view; 9,125 (4.6%) added to cart after viewing; 2,709 of those (29.7%)
purchased. The largest loss is view to cart. Loose counts (any order) are 9,318 cart and 2,791
purchase sessions. The gap is sessions where a cart or purchase was recorded without the earlier
step (tracking gaps, which the generator injects). Differences by hour, weekday and category are
small because the generator applies the same rates everywhere.

## 7. Time to purchase (generated)
2,782 buyers; median 9.3 minutes from first view, 76.9% within 30 minutes, 90th percentile about
6.2 days. Later purchases than the data window are unseen (right-censoring).

## 8. Sample size (SIMULATED plan on generated visitors)
Baseline 6.1% of visitors add to cart and about 1,095 new visitors arrive per day. A 10% relative
lift needs 25,192 visitors per arm, about 47 days; 5% needs 180 days; 20% needs 13 days.
