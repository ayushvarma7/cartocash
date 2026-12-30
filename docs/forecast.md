# Forecast of monthly net revenue

Question: can anything beat "the same month last year"?

Method: the 24 complete months (Dec 2009 to Nov 2011). The last six are held out and forecast one
month ahead, each using only the months before it. Run `make forecast`.

| Model | Mean absolute error | Mean absolute percentage error |
|---|---|---|
| Seasonal naive (baseline) | 60,414 | 6.91% |
| Seasonal naive x recent growth | 70,401 | 8.40% |
| Last month's value | 134,845 | 12.10% |

Source: `results/forecast.json`, month by month in `results/forecast_holdout.csv`.

**Verdict:** keep the baseline. The growth adjustment did not win, so no better model is claimed.

**Limits:** two years of history gives one earlier example of each season, and six held-out months
cannot separate close models reliably.
