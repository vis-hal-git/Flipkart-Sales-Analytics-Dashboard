import sqlite3
from contextlib import closing
import pandas as pd
from .preprocessing import ROOT, OUT, COLS


def build_db(d: pd.DataFrame) -> int:
    fact = d[COLS + ["Month", "Quarter", "Weekend", "Day of Week"]].copy()
    fact.columns = "order_id product category price units revenue ordered payment rating month quarter weekend weekday".split()
    fact["ordered"] = fact.ordered.dt.strftime("%Y-%m-%d")
    with closing(sqlite3.connect(OUT / "sales.sqlite")) as db:
        fact.to_sql("sales", db, index=False, if_exists="replace")
        db.execute("CREATE UNIQUE INDEX order_key ON sales(order_id)")
        db.execute("CREATE INDEX timeline ON sales(ordered)")
        queries = (ROOT / "sql/business_queries.sql").read_text(encoding="utf8").split(";")
        queries = [q for q in queries if q.strip()]
        for query in queries:
            db.execute(query).fetchall()
        return len(queries)
