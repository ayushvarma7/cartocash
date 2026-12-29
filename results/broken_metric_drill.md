# Broken metric drill, run locally on 2026-12-29
Change: net_revenue's measure pointed at gross_amount instead of signed_amount.
Result of pytest tests/test_pipeline.py (excerpt):
```
E                       net_revenue   84.750000    82.250000  False
1 failed, 4 passed in 7.69s
```
The change was reverted. The same check on a GitHub pull request is pending (no remote).
