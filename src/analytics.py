import numpy as np
import pandas as pd
from .preprocessing import ID, PRODUCT, CATEGORY, PRICE, UNITS, SALES, DATE, PAY, RATING


def summarize(d: pd.DataFrame, key: str) -> pd.DataFrame:
    g = d.groupby(key).agg(Revenue=(SALES, "sum"), Orders=(ID, "size"),
                           Units=(UNITS, "sum"), Price=(PRICE, "mean"),
                           Rating=(RATING, "mean"), Rated=(RATING, "count"))
    g["AOV"] = g.Revenue / g.Orders
    g["Share"] = g.Revenue / g.Revenue.sum()
    return g.sort_values("Revenue", ascending=False, kind="stable").reset_index()


def products(d: pd.DataFrame) -> pd.DataFrame:
    p = summarize(d, PRODUCT)
    p["Cumulative"] = p.Share.cumsum()
    before = p.Cumulative.shift(fill_value=0).round(12)
    p["ABC"] = np.select([before < .8, before < .95], ["A", "B"], default="C")
    p["Review"] = (p.Revenue >= p.Revenue.quantile(.75)) & (p.Rating < 3)
    return p


def periods(d: pd.DataFrame, freq: str, span=None) -> pd.DataFrame:
    start, end = span or (d[DATE].min(), d[DATE].max())
    idx = pd.period_range(start, end, freq=freq)
    t = d.groupby(d[DATE].dt.to_period(freq)).agg(
        Revenue=(SALES, "sum"), Orders=(ID, "size"), Units=(UNITS, "sum"),
        Rating=(RATING, "mean")).reindex(idx)
    t[["Revenue", "Orders", "Units"]] = t[["Revenue", "Orders", "Units"]].fillna(0)
    t["Full"] = (idx.start_time >= start) & (idx.end_time.normalize() <= end)
    if freq == "M":
        r = t.Revenue.where(t.Full)
        t["MoM"] = r / r.shift().replace(0, np.nan) - 1
    t.index = idx.astype(str)
    return t.rename_axis("Period").reset_index()


def kpis(d: pd.DataFrame, span=None) -> dict:
    if d.empty:
        return {}
    full = periods(d, "M", span).query("Full")
    return {"Revenue": round(d[SALES].sum(), 2), "Orders": d[ID].nunique(),
            "Units": d[UNITS].sum(), "AOV": d[SALES].mean(),
            "Price": d[PRICE].mean(), "Rating": d[RATING].mean(),
            "Best seller": d.groupby(PRODUCT)[UNITS].sum().idxmax(),
            "Top category": d.groupby(CATEGORY)[SALES].sum().idxmax(),
            "Top payment": d.groupby(PAY).size().idxmax(),
            "MoM": full.MoM.iloc[-1] if len(full) else np.nan,
            "Month": full.Period.iloc[-1] if len(full) else "—"}


def insights(d: pd.DataFrame, span=None) -> list[str]:
    k = kpis(d, span)
    if not k:
        return ["No matching orders."]
    p, c = products(d), summarize(d, CATEGORY)
    pay = summarize(d, PAY).set_index(PAY)
    m = periods(d, "M", span).query("Full")
    leader = k["Best seller"]
    lines = [
        f"{len(d):,} orders generated ₹{k['Revenue']:,.2f} from {k['Units']:,} units.",
        f"{k['Top category']} led with {c.Share.iloc[0]:.1%} of revenue. Check availability in this category before the next campaign.",
        f"{leader} led volume with {p.loc[p[PRODUCT] == leader, 'Units'].iloc[0]} units. {p[PRODUCT].iloc[0]} led revenue at ₹{p.Revenue.iloc[0]:,.2f}. Track both when planning replenishment.",
        f"The first {sum(p.ABC == 'A')} of {len(p)} products account for {p.loc[p.ABC == 'A', 'Share'].sum():.1%} of revenue.",
        f"{k['Top payment']} led with {pay.loc[k['Top payment'], 'Orders'] / len(d):.1%} of orders. Include it in checkout regression tests."]
    if len(m) and m.Revenue.max() > 0:
        peak = m.loc[m.Revenue.idxmax()]
        lines.append(f"{peak.Period} was the strongest full month at ₹{peak.Revenue:,.2f}. Check the campaign calendar before assuming a seasonal effect.")
    if pd.notna(k["MoM"]):
        lines.append(f"Revenue changed by {k['MoM']:+.1%} in {k['Month']} versus the previous full month.")
    for _, row in p[p.Review].iterrows():
        lines.append(f"Review {row[PRODUCT]} listings and collect feedback. It earned ₹{row.Revenue:,.2f} in the top revenue quartile but averaged {row.Rating:.2f}/5 across {row.Rated} ratings.")
    return lines


LIMITS = ("The extract covers roughly one year. Boundary periods can be partial. "
          "Days without recorded orders count as zero within the selected dates. "
          "Unusual prices merit source checks. Ratings describe orders and cannot establish causality. "
          "Customer identifiers, costs, returns, discounts and locations are unavailable, "
          "so retention, profit and geographic performance cannot be assessed.")
