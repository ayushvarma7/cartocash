"""Run the business questions and save each answer in results/."""
import sys
from pathlib import Path

import numpy as np

from record import ROOT, connect, save_csv
sys.path.insert(0, str(Path(__file__).resolve().parent / "experiment"))
from stats import sample_size  # noqa: E402

QUESTIONS = ["q1_revenue_change", "q2_concentration", "q3_retention", "q4_segments",
             "q5_cancellations", "q6_funnel", "q7_time_to_purchase",
             "q9_basket_affinity", "q10_weekday_hour", "q11_return_timing", "q12_cohort_value"]


def sizing(con):
    """Q8: visitors and days needed to detect a lift in the add-to-cart rate (SIMULATED plan)."""
    import pandas as pd

    baseline, visitors, days, origin = con.execute("""
        with v as (select visitor_id, bool_or(reached_cart) as added, min(session_date) as first_day,
                       min(data_origin) as data_origin
                   from marts.fct_web_session group by 1)
        select avg(added::int), count(*), date_diff('day', min(first_day), max(first_day)) + 1,
            min(data_origin) from v""").fetchone()
    rows = []
    for lift in (0.05, 0.10, 0.15, 0.20):
        per_arm = sample_size(baseline, baseline * (1 + lift))
        rows.append({"relative_lift": lift, "baseline_rate": round(baseline, 5),
                     "target_rate": round(baseline * (1 + lift), 5),
                     "visitors_per_arm": per_arm, "visitors_total": 2 * per_arm,
                     "days_needed": int(np.ceil(2 * per_arm / (visitors / days))),
                     "data_origin": origin, "label": "SIMULATED"})
    return pd.DataFrame(rows)


def main() -> None:
    with connect() as con:
        for name in QUESTIONS:
            frame = con.execute((ROOT / "analysis" / f"{name}.sql").read_text()).fetchdf()
            save_csv(f"{name}.csv", frame)
            print(f"\n== {name}\n{frame.head(40).to_string(index=False)}")
        frame = sizing(con)
        save_csv("q8_sample_size.csv", frame)
        print(frame.to_string(index=False))


if __name__ == "__main__":
    main()
