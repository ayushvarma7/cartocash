"""Monthly net revenue forecast, judged on held-out months.

Baseline first: seasonal naive (the same month last year). A candidate is only called better if
it has a lower error on the months it never saw. Every forecast uses data up to its origin only.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

from record import connect, save_csv, save_json  # noqa: E402

HOLDOUT = 6


def seasonal_naive(history: list[float]) -> float:
    return history[-12]


def seasonal_growth(history: list[float]) -> float:
    """Seasonal naive scaled by how the latest months compare with the same months a year earlier."""
    n = min(len(history) - 12, 12)
    return history[-12] * sum(history[-n:]) / sum(history[-n - 12:-12])


def last_value(history: list[float]) -> float:
    return history[-1]


MODELS = {"seasonal_naive": seasonal_naive, "seasonal_naive_growth": seasonal_growth,
          "last_value": last_value}


def backtest(values: list[float], holdout: int = HOLDOUT) -> dict:
    """One month ahead, rolling origin, over the last `holdout` months."""
    start = len(values) - holdout
    if start < 13:
        raise ValueError("need at least 13 months before the held-out period")
    out = {}
    for name, model in MODELS.items():
        predicted = [model(values[:i]) for i in range(start, len(values))]
        errors = [abs(p - a) for p, a in zip(predicted, values[start:], strict=True)]
        out[name] = {"predicted": predicted, "mae": sum(errors) / holdout,
                     "mape": sum(e / a for e, a in zip(errors, values[start:], strict=True))
                     / holdout}
    return out


def main() -> None:
    con = connect()
    rows = con.execute("""select d.month_start, sum(f.signed_amount)
        from marts.fct_order_line f join marts.dim_date d on d.date_day = f.order_date
        where not d.is_partial_month group by 1 order by 1""").fetchall()
    con.close()
    months = [m for m, _ in rows]
    values = [float(v) for _, v in rows]
    result = backtest(values)
    table = [[str(months[len(values) - HOLDOUT + i]), round(values[len(values) - HOLDOUT + i], 2),
              *[round(result[m]["predicted"][i], 2) for m in MODELS]] for i in range(HOLDOUT)]
    save_csv("forecast_holdout.csv", pd.DataFrame(table, columns=["month", "actual", *MODELS]))
    summary = {
        "series": "monthly net revenue, complete months only", "months": len(values),
        "held_out_months": HOLDOUT, "method": "one month ahead, rolling origin",
        "models": {m: {"mae": round(r["mae"], 2), "mape_pct": round(100 * r["mape"], 2)}
                   for m, r in result.items()},
        "lowest_mae": min(result, key=lambda m: result[m]["mae"]),
        "caveat": "Two years of history gives one earlier example of each season; six held-out "
                  "months cannot separate models reliably.",
    }
    save_json("forecast.json", summary)
    print(summary)


if __name__ == "__main__":
    main()
