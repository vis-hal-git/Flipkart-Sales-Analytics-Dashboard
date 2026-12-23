# Build the Power BI report

Import `data/processed/sales_clean.csv` as **Sales** and `calendar.csv` as **Calendar**. In Power Query, set Order ID and Month to text, both date fields to Date, FullMonth and Weekend to True/False, Quantity Sold to Whole number, Customer Rating to Decimal number and the two INR fields to Fixed decimal number. Set the locale to English (India).

Mark Calendar as a date table using Date. Connect Calendar[Date] (one) to Sales[Order Date] (many) with single-direction filtering. Keep pre-aggregated exports separate for reconciliation. Joining them to orders would duplicate values.

## Apply the white theme

In Power BI Desktop, choose **View > Themes > Browse for themes** and open [flipkart_white.json](flipkart_white.json). The theme sets the canvas, wallpaper and visual backgrounds to opaque white. If an existing visual keeps its old colors, reset its custom color settings to the theme defaults.

Use blue for revenue, teal for units, amber for order value and violet for ratings. Keep KPI numbers dark navy. Use labels alongside colors so the measures stay clear in print.

## Measures

Create each definition as a separate measure. Format amounts in ₹ with two decimals, shares and growth as percentages, and counts as integers.

```dax
Revenue = SUM(Sales[Total Sales (INR)])

Orders = DISTINCTCOUNT(Sales[Order ID])

Units = SUM(Sales[Quantity Sold])

AOV = DIVIDE([Revenue], [Orders])

Average Price = AVERAGE(Sales[Price (INR)])

Rating = AVERAGE(Sales[Customer Rating])

Rated Orders = COUNT(Sales[Customer Rating])

Revenue Share = DIVIDE([Revenue], CALCULATE([Revenue], ALLSELECTED(Sales[Category])))

Product Rank = RANKX(ALLSELECTED(Sales[Product Name]), [Revenue], , DESC, DENSE)

Revenue per Day = DIVIDE([Revenue], COUNTROWS('Calendar'))

Monthly Growth =
VAR LastDateInScope = MAX('Calendar'[Date])
VAR CurrentStart = EOMONTH(LastDateInScope, -1) + 1
VAR PreviousStart = EOMONTH(LastDateInScope, -2) + 1
VAR CurrentEnd = EOMONTH(LastDateInScope, 0)
VAR SelectedDates = ALLSELECTED('Calendar')
VAR WindowDates = FILTER(SelectedDates, 'Calendar'[Date] >= PreviousStart && 'Calendar'[Date] <= CurrentEnd)
VAR Prior = CALCULATE([Revenue], REMOVEFILTERS('Calendar'), FILTER(WindowDates, 'Calendar'[Date] < CurrentStart))
RETURN
IF(HASONEVALUE('Calendar'[Month]) && COUNTROWS(WindowDates) = CurrentEnd - PreviousStart + 1,
    DIVIDE(COALESCE([Revenue], 0) - Prior, Prior))

Running Revenue =
VAR Cutoff = MAX('Calendar'[Date])
RETURN CALCULATE([Revenue], FILTER(ALLSELECTED('Calendar'), 'Calendar'[Date] <= Cutoff))
```

## Layout and checks

1. Place Revenue, Orders, Units, AOV and Rating on cards. Use Calendar[Month] for a column chart with Monthly Growth on the secondary axis. Use the growth measure on month rows. Partial months and missing prior periods show blank.
2. Add a category matrix with Revenue Share, Units and Rating. Put Product Name on a horizontal bar chart, sort by Revenue and filter Product Rank to 10 or less.
3. Compare payment methods by Orders and AOV. Add a scatter chart by Order ID for price versus rating.
4. Sync Calendar[Date], Category, Product Name, Payment Method, Customer Rating and Price slicers across pages. Save a bookmark with all slicers cleared and assign it to a reset button.
5. Reconcile the unsliced cards to the Excel Overview. January 2025 should show approximately 10.31% monthly growth with December in scope. Refresh after running the Python pipeline.
