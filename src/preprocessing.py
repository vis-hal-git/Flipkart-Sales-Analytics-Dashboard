from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/flipkart_sales.csv"
OUT = ROOT / "data/processed"
REPORT = ROOT / "reports"
ID, PRODUCT, CATEGORY, PRICE, UNITS, SALES, DATE, PAY, RATING = COLS = [
    "Order ID", "Product Name", "Category", "Price (INR)", "Quantity Sold",
    "Total Sales (INR)", "Order Date", "Payment Method", "Customer Rating"]
NUM = [PRICE, UNITS, SALES, RATING]


def clean(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    if set(COLS) - set(raw):
        raise ValueError(f"Missing fields {set(COLS) - set(raw)}")
    d = raw[COLS].copy()
    for col in [ID, PRODUCT, CATEGORY, PAY]:
        d[col] = d[col].astype("string").str.strip().replace("", pd.NA)
    d[DATE] = pd.to_datetime(d[DATE], format="%Y-%m-%d", errors="coerce")
    d[NUM] = d[NUM].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    audit = dict(rows=len(d), missing=raw.isna().sum().to_dict(),
                 duplicates=int(d.duplicated().sum()), outliers={})
    d = d.drop_duplicates()
    valid = (d[ID].notna() & d[DATE].notna() & d[PRICE].gt(0)
             & d[UNITS].gt(0) & d[UNITS].mod(1).eq(0))
    audit["invalid_core"] = int((~valid).sum())
    d = d.loc[valid].copy()
    if d.empty or d[ID].duplicated().any():
        raise ValueError("No valid orders or conflicting order IDs")
    for col in [PRODUCT, CATEGORY, PAY]:
        d[col] = d[col].fillna("Unknown")
    d[UNITS] = d[UNITS].astype(int)
    d[RATING] = d[RATING].where(d[RATING].between(1, 5))
    audit["unrated"] = int(d[RATING].isna().sum())
    expected = (d[PRICE] * d[UNITS]).round(2)
    audit["corrected"] = int((d[SALES].round(2) != expected).sum())
    d[SALES] = expected
    dt = d[DATE].dt
    d["Year"], d["Month"], d["Quarter"] = dt.year, dt.strftime("%Y-%m"), dt.to_period("Q").astype(str)
    d["Day"], d["Day of Week"], d["Weekend"] = dt.day, dt.day_name(), dt.weekday >= 5
    for col in NUM:
        a, b = d[col].quantile([.25, .75])
        delta = 1.5 * (b - a)
        flag = (d[col] < a - delta) | (d[col] > b + delta)
        d[col + " outlier"] = flag
        audit["outliers"][col] = int(flag.sum())
    audit["retained"] = len(d)
    return d.sort_values([DATE, ID]).reset_index(drop=True), audit
