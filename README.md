# Flipkart sales analytics

A reproducible review of order value, product demand, satisfaction and checkout mix. The dashboard helps a merchandising team decide where to check availability, which products warrant a quality review and whether recent growth came from more orders or larger baskets.

## What the data shows

| Measure | Result |
|---|---:|
| Recorded sales | ₹7,52,13,112.74 |
| Orders | 1,000 |
| Units sold | 3,097 |
| Average order value | ₹75,213.11 |
| Mean listed unit price across orders | ₹24,520.26 |
| Mean rating | 3.01 / 5 |

- **January 2025 revenue rose 10.31%** from December despite orders falling from 81 to 77. Units rose from 248 to 267. Check which products drove larger baskets before expanding acquisition spend. February 2025 only covers nine days.
- **Electronics** contributed 23.0% of sales. Educational Book led both volume (188 units) and revenue (₹45,22,055.35). Confirm prices and check supply across the assortment. Reaching 80% of revenue took 19 of 25 products.
- **Laptop** generated ₹41,32,783.72 with a 2.88/5 mean across 48 ratings. Collect review text and check listings for Laptop, Table Lamp, Headphones and Jeans. Price and rating barely moved together across orders (Pearson r ≈ 0.008).
- **UPI** led frequency with 176 orders. Wallet led sales at ₹1,34,46,764.16. Test both payment flows. Payment counts alone cannot reveal failed checkouts.
- July 2024 was the largest complete month at ₹76,37,324.95. Compare another year before making recurring seasonal commitments.

## Run locally

Use Python 3.12. From this directory in PowerShell, create an isolated environment for a new installation.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m src.pipeline
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m streamlit run app.py
```

In the original workspace the prepared environment is one directory above this project. Run `..\.venv\Scripts\python -m streamlit run app.py` here. On macOS or Linux use `.venv/bin/python`. Open [the local dashboard](http://localhost:8501). Stop the process with Ctrl+C.

For Docker, run `docker build -t flipkart-sales .` and `docker run --rm -p 8501:8501 flipkart-sales` with a running Docker engine.

## Explore and reproduce

- The source is a byte-for-byte copy at [data/raw/flipkart_sales.csv](data/raw/flipkart_sales.csv). The supplied file covers 12 February 2024 through 9 February 2025 with 346 active dates, five categories and six payment methods. Each unique order has a product name, category, unit price, quantity, total sales, date, payment method and rating. Product names are labels, not SKU identifiers.
- [Preprocessing](src/preprocessing.py) uses Pandas and NumPy. It removes exact duplicates, rejects invalid dates, missing IDs, nonpositive prices and invalid quantities, and stops on conflicting order IDs. Missing labels become Unknown. Ratings outside 1–5 become missing. Invalid totals are recalculated to paise. The [audit](reports/audit.json) records counts. No corrections or exclusions were needed. All nine sales outliers beyond 1.5 IQR fences remain included.
- [Analysis](src/analytics.py) uses calendar quarters and Monday–Sunday weeks. Unrecorded dates within the selected window count as zero sales. Growth requires successive full calendar months and positive prior revenue. Average price weights each order equally. Leaders use alphabetical order for ties. ABC includes the product crossing each 80% and 95% cumulative revenue cutoff in the earlier group. Review flags require revenue at or above the product 75th percentile and a mean below 3/5. These are screening rules.
- Open the [executed notebook](notebooks/exploratory_data_analysis.ipynb) in VS Code or Jupyter with the project interpreter. Run all cells for Matplotlib, Seaborn and Plotly charts, rankings, Pearson and Spearman correlations, outlier exposure and calendar comparisons.
- The pipeline rebuilds [clean orders](data/processed/sales_clean.csv), period and group exports, [SQLite](data/processed/sales.sqlite), [Excel](reports/excel_report.xlsx), statistics and [findings](reports/business_insights.md). Open the database in a SQLite client and run [28 commented queries](sql/business_queries.sql) individually. Every query also runs during the build. The SQLite table uses short names such as ordered, units and revenue.
- The OpenPyXL workbook contains six sheets. Overview and grouped metrics use formulas with cached Python results. Rebuild from the raw file to refresh date coverage, product ordering and groups. Avoid sorting the product rows before reading cumulative shares. See the [Power BI guide](reports/powerbi_dax.md) for the model, measures and report layout.
- Streamlit caches cleaned data by source modification time. Select a page in the sidebar. Empty category, product and payment selections include all values. The rating slider includes unrated orders only at full range. Reset restores the original scope. Download exports the selected cleaned rows. For portfolio screenshots, maximize the window, reset filters and capture Executive Overview, Product Analytics and Customer Ratings with Win+Shift+S. Keep dates, units and filters visible.

## Forecasting and limitations

[Weekly evaluation](src/forecasting.py) requires at least 32 complete weeks, no empty weeks and five orders per week on average. These conservative minimums leave room for a holdout and suppress sparse selections. The supplied series spans 52 full weeks. Statsmodels simple exponential smoothing trained on 41 weeks and predicted the final 11 from a fixed origin. It matched the historical training mean to the paise on MAE (₹2,24,542.39) and RMSE (₹2,96,202.31). See the [holdout](reports/backtest.csv). The refitted next-week estimate refers to February 2025. There is no demonstrated advantage over the mean or evidence for annual seasonality.

This is an unverified extract with unusually broad price ranges even within product labels. Confirm pricing and completeness before operational decisions. Revenue is recorded order value. The data lacks customer identifiers, costs, returns, discounts, geography and campaign exposure. It cannot support profit, churn, retention, RFM or causal claims. Small filtered samples can produce unstable ranks.

## Interview walkthrough

“I checked the order grain before defining AOV, reconciled sales to unit price times quantity and retained legitimate large orders. I separated incomplete months so February would not look like a collapse. January revenue increased on fewer orders, so I looked at basket size and product mix. I cross-checked the exports against the ledger and benchmarked smoothing against a simple average. The holdout gave me no reason to prefer the more complex model.”
