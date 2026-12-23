import json
import logging
import pandas as pd
from .preprocessing import RAW, OUT, REPORT, CATEGORY, PAY, DATE, NUM, clean
from .analytics import kpis, periods, products, summarize, insights, LIMITS
from .forecasting import forecast
from .database import build_db
from .excel import excel


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    REPORT.mkdir(exist_ok=True)
    raw = pd.read_csv(RAW)
    d, audit = clean(raw)
    logging.info("Cleaned %s", audit)
    (REPORT/"audit.json").write_text(json.dumps(audit, indent=2), encoding="utf8")
    d.to_csv(OUT/"sales_clean.csv", index=False)
    dates = pd.DataFrame({"Date": pd.date_range(d[DATE].min(), d[DATE].max())})
    dates["Month"] = dates.Date.dt.strftime("%Y-%m")
    dates["FullMonth"] = dates.Month.isin(periods(d,"M").query("Full").Period)
    dates.to_csv(OUT/"calendar.csv", index=False)
    tables = {"Monthly": periods(d,"M"), "Categories": summarize(d,CATEGORY),
              "Products": products(d), "Payments": summarize(d,PAY)}
    for name, t in {**tables, "Daily": periods(d,"D"), "Weekly": periods(d,"W"),
                    "Quarterly": periods(d,"Q")}.items():
        t.to_csv(OUT/f"{name.lower()}.csv", index=False, float_format="%.8f")
    for method in ("pearson", "spearman"):
        d[NUM].corr(method=method).to_csv(REPORT/f"{method}.csv")
    d[NUM].describe().to_csv(REPORT/"statistics.csv")
    logging.info("Executed %d queries", build_db(d))
    message, test = forecast(d)
    test.to_csv(REPORT/"backtest.csv",index=False)
    report = "# Flipkart sales review\n\n" + "\n".join("- "+s for s in insights(d))
    report += "\n\n## Weekly revenue test\n\n" + message + "\n\n## Limits\n\n" + LIMITS
    (REPORT/"business_insights.md").write_text(report,encoding="utf8")
    excel(d,tables)
    logging.info("Generated reports for %s orders", kpis(d)["Orders"])


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    try:
        main()
    except Exception:
        logging.exception("Report generation failed")
        raise
