"""Static previews of the dashboard pages, drawn from the CSV exports. NOT Tableau."""
import os
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("CARTOCASH_EXPORTS", ROOT / "exports"))
OUT = ROOT / "screenshots"
BLUE, GREY, RED = "#2b6cb0", "#a0aec0", "#c05621"

plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "font.size": 9,
                     "axes.titlesize": 10, "axes.titlelocation": "left"})


def read(name):
    return pd.read_csv(DATA / f"{name}.csv")


def save(fig, name, footnote):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.text(0.01, 0.005, f"Static preview drawn with matplotlib, not Tableau. {footnote}",
             fontsize=7, color="#4a5568")
    fig.tight_layout(rect=(0, 0.03, 1, 0.94))
    fig.savefig(OUT / f"{name}.png", dpi=130)
    plt.close(fig)


def executive():
    monthly, country, bridge = read("monthly_kpis"), read("country_monthly"), read("revenue_bridge")
    fig, (a, b, c) = plt.subplots(3, 1, figsize=(10, 11))
    fig.suptitle("Executive: net revenue was flat to slightly up year on year", x=0.01, ha="left")
    colours = [GREY if p else BLUE for p in monthly.is_partial_month]
    a.bar(monthly.month.str[:7], monthly.net_revenue / 1000, color=colours)
    a.set_title("Net revenue by month, GBP thousands (grey = partial month)")
    a.tick_params(axis="x", rotation=90)
    top = country.groupby("country").net_revenue.sum().nlargest(8)[::-1]
    b.barh(top.index, top / 1000, color=BLUE)
    b.set_title("Net revenue by country, GBP thousands, all months (top 8)")
    steps = bridge[(bridge.step != "unexplained_difference") & (bridge.amount != 0)]
    labels = [s.replace("remove_", "").replace("_", " ") for s in steps.step]
    for i, row in enumerate(steps.itertuples()):
        total = row.step in ("raw_quantity_x_price", "net_revenue")
        bottom = 0 if total else min(row.running_total, row.running_total - row.amount)
        height = row.amount if total else abs(row.amount)
        c.bar(i, height / 1e6, bottom=bottom / 1e6,
              color=BLUE if total else (RED if row.amount < 0 else GREY))
    c.set_xticks(range(len(labels)), labels, rotation=45, ha="right")
    c.set_ylim(18, 20)
    c.set_title("Revenue bridge, GBP millions (axis starts at 18; red removes, grey adds back)")
    save(fig, "executive", "Net revenue = product sales minus cancellations.")


def customers():
    cohorts, segments, mix = read("cohort_retention"), read("segments"), read("new_vs_returning")
    fig = plt.figure(figsize=(12, 12))
    grid = fig.add_gridspec(2, 2, height_ratios=[2, 1])
    a, b, c = fig.add_subplot(grid[0, :]), fig.add_subplot(grid[1, 0]), fig.add_subplot(grid[1, 1])
    fig.suptitle("Customers: about one in five new customers buys again the next month",
                 x=0.01, ha="left")
    table = cohorts.pivot(index="cohort_month", columns="months_since_first",
                          values="retention_rate")
    image = a.imshow(np.ma.masked_invalid(table.values), cmap="Blues", vmin=0, vmax=0.5,
                     aspect="auto")
    a.set_yticks(range(len(table)), [m[:7] for m in table.index])
    a.set_xticks(range(len(table.columns)), table.columns)
    a.set_title("Retention by first-order month and months since (blank = not yet observable; "
                "month 0 is 100%)")
    fig.colorbar(image, ax=a, fraction=0.02)
    seg = segments.iloc[::-1]
    b.barh([f"{s} ({n:,})" for s, n in zip(seg.segment, seg.customers)], seg.net_revenue / 1e6,
           color=BLUE)
    b.set_title("Net revenue by segment (customers), GBP millions")
    wide = mix.pivot(index="month", columns="customer_type", values="gross_revenue").fillna(0)
    c.stackplot(range(len(wide)), wide["returning"] / 1000, wide["new"] / 1000,
                wide["unknown"] / 1000, labels=["returning", "new", "no customer id"],
                colors=[BLUE, RED, GREY])
    c.set_xticks(range(0, len(wide), 4), [m[:7] for m in wide.index[::4]])
    c.set_title("Gross revenue by customer type, GBP thousands (last month partial)")
    c.legend(frameon=False, fontsize=7, loc="upper left")
    save(fig, "customers", "December 2009 'new' customers include existing ones.")


def baskets_and_timing():
    pairs, timing = read("basket_pairs"), read("weekday_hour")
    fig, (a, b) = plt.subplots(2, 1, figsize=(12, 11), gridspec_kw={"height_ratios": [1, 1.4]})
    fig.suptitle("Orders cluster around midday, and matching items are bought together",
                 x=0.01, ha="left")
    table = timing.pivot(index="iso_weekday", columns="hour", values="orders")
    names = timing.drop_duplicates("iso_weekday").set_index("iso_weekday").weekday
    image = a.imshow(np.ma.masked_invalid(table.values), cmap="Blues", aspect="auto")
    a.set_yticks(range(len(table)), [names[d] for d in table.index])
    a.set_xticks(range(len(table.columns)), table.columns)
    a.set_title("Orders by weekday and hour, all months (blank = none)")
    fig.colorbar(image, ax=a, fraction=0.02)
    top = pairs.head(12).iloc[::-1]
    labels = [f"{x[:30]} + {y[:30]}" for x, y in zip(top.product_a, top.product_b)]
    b.barh(labels, top.lift, color=BLUE)
    for i, row in enumerate(top.itertuples()):
        b.text(row.lift, i, f" {row.orders_together:,} orders", va="center", fontsize=7)
    b.set_title("Product pairs with the highest lift (in at least 200 orders together)")
    save(fig, "baskets_timing", "Lift compares with chance; it does not show one causes the other.")


def value_and_returns():
    value, returns = read("cohort_value"), read("return_timing")
    fig, (a, b) = plt.subplots(2, 1, figsize=(11, 9))
    fig.suptitle("Value builds over months; most cancelled value can be traced to a recent sale",
                 x=0.01, ha="left")
    table = value.pivot(index="cohort_month", columns="months_since_first",
                        values="cumulative_net_per_customer")
    for age, colour in zip((0, 3, 6, 12), (GREY, "#63b3ed", BLUE, "#1a365d")):
        a.plot([m[:7] for m in table.index], table[age], marker="o", ms=3, color=colour,
               label=f"after {age} months")
    a.set_title("Cumulative net revenue per customer by first-order month, GBP "
                "(first cohort includes existing customers)")
    a.tick_params(axis="x", rotation=90)
    a.legend(frameon=False, fontsize=7)
    b.barh([s[3:] for s in returns.bucket][::-1], returns.share_of_value[::-1] * 100, color=BLUE)
    b.set_title("Share of cancelled value (known customers) by days since the matching sale, %")
    save(fig, "value_returns", "Matching a cancellation to a sale is an estimate.")


def funnel():
    steps, category = read("funnel_steps"), read("funnel_by_category")
    buyers = read("time_to_purchase")
    origin = steps.data_origin.iloc[0]
    label = ("GENERATED events, not a real shop" if origin == "generated"
             else "Retailrocket, a different shop from the revenue pages (CC BY-NC-SA 4.0)")
    fig, (a, b, c) = plt.subplots(3, 1, figsize=(10, 10))
    fig.suptitle(f"Funnel: most sessions are lost between view and cart. {label}", x=0.01,
                 ha="left")
    a.bar(steps.step, steps.strict_sessions, color=BLUE)
    for i, value in enumerate(steps.strict_sessions):
        a.text(i, value, f"{int(value):,}", ha="center", va="bottom")
    a.set_title("Sessions reaching each step, in order")
    top = category.head(15)
    b.bar(top.category.astype(str), top.view_to_cart_rate * 100, color=BLUE)
    b.set_title("View-to-cart rate %, 15 most viewed categories")
    c.bar([s[3:] for s in buyers.bucket], buyers.buyers, color=BLUE)
    c.set_title("Buyers by time from first view to first purchase")
    save(fig, "funnel", label + ".")


if __name__ == "__main__":
    executive()
    customers()
    baskets_and_timing()
    value_and_returns()
    if (DATA / "funnel_steps.csv").exists():
        funnel()
    print(f"wrote previews to {OUT}")
