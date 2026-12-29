"""SIMULATED experiment on web visitors: A/A tests, sample size, power, SRM and peeking."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from record import connect, save_json  # noqa: E402
from stats import (assign, difference_interval, sample_size, srm_p, two_proportion_p,  # noqa: E402
                   visitor_hashes, wilson_interval)

ALPHA, POWER, RELATIVE_LIFT, RUNS, LOOKS, SEED = 0.05, 0.8, 0.10, 2000, 10, 11

VISITORS = """
    select visitor_id, bool_or(reached_cart) as added, min(started_at) as first_seen,
        min(data_origin) as data_origin
    from marts.fct_web_session group by visitor_id order by first_seen, visitor_id
"""


def run(frame, runs=RUNS) -> dict:
    hashes = visitor_hashes(frame.visitor_id)
    added = frame.added.to_numpy(dtype=bool)
    total, baseline = len(frame), float(added.mean())
    target = baseline * (1 + RELATIVE_LIFT)
    needed = sample_size(baseline, target, ALPHA, POWER)
    days = (frame.first_seen.max() - frame.first_seen.min()).days + 1
    rng = np.random.default_rng(SEED)

    false_positives = 0
    peek_hits = 0
    significant = 0
    powered_runs = runs
    looks = np.linspace(total / LOOKS, total, LOOKS).astype(int)
    arm_size = min(needed, total // 2 - 2000)
    convert_extra = (target - baseline) / (1 - baseline)
    for i in range(runs):
        arm = assign(hashes, f"aa-{i}")
        n_b = np.cumsum(arm)
        x_b = np.cumsum(added & arm)
        x_all = np.cumsum(added)
        at = looks - 1
        p = two_proportion_p(x_all[at] - x_b[at], looks - n_b[at], x_b[at], n_b[at])
        false_positives += p[-1] < ALPHA
        peek_hits += bool((p < ALPHA).any())

        arm = assign(hashes, f"power-{i}")
        a_index = np.flatnonzero(~arm)[:arm_size]
        b_index = np.flatnonzero(arm)[:arm_size]
        outcome_b = added[b_index]
        outcome_b = outcome_b | (rng.random(len(outcome_b)) < convert_extra)
        x_a, x_b_ = added[a_index].sum(), outcome_b.sum()
        significant += bool(two_proportion_p(x_a, len(a_index), x_b_, len(b_index)) < ALPHA
                            and x_b_ > x_a)

    # One illustrative simulated readout with the lift injected.
    arm = assign(hashes, "readout")
    a_index = np.flatnonzero(~arm)[:arm_size]
    b_index = np.flatnonzero(arm)[:arm_size]
    treated = added[b_index] | (rng.random(len(b_index)) < convert_extra)
    x_a, x_b = int(added[a_index].sum()), int(treated.sum())
    difference, low, high = difference_interval(x_a, len(a_index), x_b, len(b_index))
    healthy_b = int(assign(hashes, "readout").sum())
    broken_b = healthy_b - int(round(healthy_b * 0.03))  # 3% of treatment silently lost

    return {
        "label": "SIMULATED experiment",
        "data_origin": frame.data_origin.iloc[0],
        "unit_of_randomisation": "visitor",
        "metric": "share of visitors who add to cart",
        "visitors": total,
        "days_observed": int(days),
        "new_visitors_per_day": round(total / days, 1),
        "baseline_rate": baseline,
        "alpha": ALPHA,
        "planned_power": POWER,
        "minimum_relative_lift": RELATIVE_LIFT,
        "visitors_per_arm_needed": needed,
        "visitors_per_arm_used": arm_size,
        "days_needed": int(np.ceil(2 * needed / (total / days))),
        "aa_runs": runs,
        "aa_false_positive_rate": false_positives / runs,
        "aa_false_positive_95ci": wilson_interval(int(false_positives), runs),
        "power_runs": powered_runs,
        "achieved_power": significant / runs,
        "achieved_power_95ci": wilson_interval(int(significant), runs),
        "peeking_looks": LOOKS,
        "peeking_false_positive_rate": peek_hits / runs,
        "peeking_false_positive_95ci": wilson_interval(int(peek_hits), runs),
        "readout": {"control_visitors": len(a_index), "control_converted": x_a,
                    "treatment_visitors": len(b_index), "treatment_converted": x_b,
                    "difference": difference, "difference_95ci": [low, high],
                    "p_value": float(two_proportion_p(x_a, len(a_index), x_b, len(b_index)))},
        "sample_ratio_check": {
            "healthy_counts": [total - healthy_b, healthy_b],
            "healthy_p_value": srm_p(total - healthy_b, healthy_b),
            "broken_counts": [total - healthy_b, broken_b],
            "broken_p_value": srm_p(total - healthy_b, broken_b)},
    }


def main() -> None:
    with connect() as con:
        frame = con.execute(VISITORS).fetchdf()
    result = run(frame)
    save_json("experiment.json", result)
    for key, value in result.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
