"""Reproduce the source profile listed in the project brief and record differences."""
import json
import re

from common import RETAIL_COLUMNS, ROOT
from excel import read_workbook

EXPECTED = {
    "total_rows": 1067371, "sheet1_rows": 525461, "sheet2_rows": 541910,
    "calendar_months": 25, "overlap_rows_per_sheet": 22523,
    "rows_after_overlap_removal": 1044848, "exact_duplicates_after_overlap": 11812,
    "missing_customer_rows": 243007, "cancellation_rows": 19494,
    "negative_qty_not_cancellation": 3457, "zero_price_rows": 6202,
    "negative_price_rows": 5, "customers": 5942, "countries": 43,
    "stock_codes": 5305, "codes_with_multiple_descriptions": 1232,
}


def profile() -> dict:
    df = read_workbook()
    first, second = df.source_sheet.unique()[:2]
    start, end = "2010-12-01", "2010-12-10"
    window = (df.invoice_date >= start) & (df.invoice_date < end)
    a = df[window & (df.source_sheet == first)][RETAIL_COLUMNS]
    b = df[window & (df.source_sheet == second)][RETAIL_COLUMNS]
    order = RETAIL_COLUMNS
    same = a.sort_values(order).reset_index(drop=True).equals(
        b.sort_values(order).reset_index(drop=True))
    deduped = df[~(window & (df.source_sheet == second))]
    described = df.dropna(subset=["description"]).groupby("stock_code").description.nunique()
    non_product = sorted(
        c for c in df.stock_code.unique() if not re.match(r"^\d{5}[A-Za-z]{0,2}$", c))
    return {
        "total_rows": len(df),
        "sheet1_rows": int((df.source_sheet == first).sum()),
        "sheet2_rows": int((df.source_sheet == second).sum()),
        "period": [str(df.invoice_date.min()), str(df.invoice_date.max())],
        "calendar_months": int(df.invoice_date.dt.to_period("M").nunique()),
        "overlap_rows_per_sheet": len(a),
        "overlap_copies_identical": bool(same and len(a) == len(b)),
        "rows_after_overlap_removal": len(deduped),
        "exact_duplicates_after_overlap": int(deduped.duplicated(subset=RETAIL_COLUMNS).sum()),
        "missing_customer_rows": int(df.customer_id.isna().sum()),
        "cancellation_rows": int(df.invoice.str.startswith("C").sum()),
        "negative_qty_not_cancellation": int(
            ((df.quantity < 0) & ~df.invoice.str.startswith("C")).sum()),
        "zero_price_rows": int((df.price == 0).sum()),
        "negative_price_rows": int((df.price < 0).sum()),
        "customers": int(df.customer_id.nunique()),
        "countries": int(df.country.nunique()),
        "stock_codes": int(df.stock_code.nunique()),
        "stock_codes_case_insensitive": int(df.stock_code.str.upper().nunique()),
        "codes_with_multiple_descriptions": int((described > 1).sum()),
        "non_standard_codes": non_product,
    }


if __name__ == "__main__":
    result = profile()
    comparison = {
        key: {"expected": value, "observed": result[key], "match": result[key] == value}
        for key, value in EXPECTED.items()
    }
    out = {"observed": result, "comparison": comparison}
    (ROOT / "results" / "profile.json").write_text(json.dumps(out, indent=2) + "\n")
    for key, row in comparison.items():
        print(f"{key:36} expected {row['expected']:>9} observed {row['observed']:>9} "
              f"{'ok' if row['match'] else 'DIFF'}")
    print(result["period"], result["overlap_copies_identical"], result["stock_codes_case_insensitive"])
    print(result["non_standard_codes"])
