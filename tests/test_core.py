from decimal import Decimal
from contextlib import closing
import sqlite3
import pandas as pd
import pytest
from openpyxl import load_workbook
from src.preprocessing import RAW, OUT, REPORT, DATE, SALES, PRICE, RATING, UNITS, PRODUCT, ID, clean
from src.analytics import kpis, periods, products
from src.forecasting import forecast


@pytest.fixture
def raw():
    return pd.read_csv(RAW)


def test_cleaning(raw):
    bad = raw.head(6).copy()
    bad.loc[0, SALES] = -1
    bad.loc[1, RATING] = 6
    bad.loc[2, PRICE] = 0
    bad.loc[3, DATE] = "invalid"
    bad.loc[4, UNITS] = -2
    bad.loc[5, ID] = None
    d, audit = clean(pd.concat([bad,bad.iloc[[0]]],ignore_index=True))
    assert len(d)==2 and audit["duplicates"]==1 and audit["corrected"]==1
    assert d[RATING].isna().sum()==1 and d[SALES].sum()==pytest.approx(raw[SALES][:2].sum())
    assert (d.Weekend==(d[DATE].dt.weekday>=5)).all()
    assert pd.api.types.is_datetime64_any_dtype(d[DATE])


def test_conflicting_ids(raw):
    raw.loc[1,ID] = raw.loc[0,ID]
    with pytest.raises(ValueError):
        clean(raw)


def test_kpis(raw):
    d,_ = clean(raw)
    assert kpis(d.iloc[:0])=={}
    k = kpis(d.iloc[:2])
    assert k["Orders"]==2
    assert k["Units"]==sum(d[UNITS][:2])
    assert k["AOV"]==pytest.approx(sum(d[SALES][:2])/2)
    assert pd.isna(k["MoM"])
    k = kpis(d)
    months = raw.groupby(raw[DATE].str[:7])[SALES].sum()
    assert k["MoM"]==pytest.approx(months["2025-01"]/months["2024-12"]-1)
    assert k["Best seller"]==raw.groupby(PRODUCT)[UNITS].sum().idxmax()
    assert products(d).Cumulative.iloc[-1]==pytest.approx(1)
    for freq in ["M","Q","D","W"]:
        assert periods(d,freq).Revenue.sum()==pytest.approx(k["Revenue"])


def test_backtest(raw):
    d,_ = clean(raw)
    assert forecast(d.head(5))[1].empty
    _,test = forecast(d)
    weeks = periods(d,"W").Revenue
    n = int(len(weeks)*.8)
    assert test.Actual.tolist()==weeks.iloc[n:].tolist()
    assert test.Mean.iloc[0]==pytest.approx(weeks.iloc[:n].mean())


def test_published_outputs(raw):
    total = sum(Decimal(str(x))*int(y) for x,y in zip(raw[PRICE],raw[UNITS]))
    with closing(sqlite3.connect(OUT/"sales.sqlite")) as db:
        row = db.execute("SELECT COUNT(*),SUM(units),ROUND(SUM(revenue),2) FROM sales").fetchone()
        assert row==(len(raw),raw[UNITS].sum(),float(total))
    book = load_workbook(REPORT/"excel_report.xlsx",read_only=True,data_only=True)
    assert book["Overview"]["C6"].value==float(total)
    for tab in ["Categories","Products","Payments","Monthly","Orders"]:
        rows = list(book[tab].values)[5:]
        assert sum(r[6 if tab=="Orders" else 2] for r in rows)==pytest.approx(float(total),abs=.001)
        if tab!="Orders":
            assert sum(r[3] for r in rows)==len(raw)
            assert sum(r[4] for r in rows)==raw[UNITS].sum()
    book.close()
    assert pd.read_csv(OUT/"sales_clean.csv")[SALES].sum()==pytest.approx(float(total),abs=.001)
