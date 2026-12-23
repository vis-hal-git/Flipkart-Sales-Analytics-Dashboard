"""OpenPyXL report with pandas-calculated caches for viewers without Excel."""
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from xml.etree import ElementTree as ET
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter as letter
from openpyxl.worksheet.page import PageMargins
from .preprocessing import REPORT, PRICE, SALES, DATE
from .analytics import kpis

MONEY = '"₹"#,##0.00'


def excel(d: pd.DataFrame, tables: dict) -> None:
    book = Workbook()
    book.remove(book.active)
    book._named_styles["Normal"].font = Font(name="Helvetica Neue", size=10)
    book.calculation.calcMode = "autoNoTable"
    book.calculation.iterate = True
    cache = {}
    k = kpis(d)
    summary = pd.DataFrame(k.items(), columns=["Measure", "Value"])
    last = len(d) + 5
    ranges = {c: f"Orders!${c}$6:${c}${last}" for c in "BCDEFGHIJKL"}
    formulas = [f"SUM({ranges['G']})", f"COUNTA({ranges['B']})", f"SUM({ranges['F']})",
                "C6/C7", f"AVERAGE({ranges['E']})", f"AVERAGE({ranges['J']})"]
    for tab, col in [("Products", "E"), ("Categories", "C"), ("Payments", "D")]:
        stop = 5 + len(tables[tab])
        target = f"{tab}!{col}6:{col}{stop}"
        formulas.append(f"INDEX({tab}!B6:B{stop},MATCH(MAX({target}),{target},0))")
    months = tables["Monthly"]
    if pd.notna(k["MoM"]):
        formulas.append(f"Monthly!H{6 + months[months.Full].index[-1]}")
    for i, (name, frame) in enumerate({"Overview": summary, **tables, "Orders": d}.items(), 1):
        ws = book.create_sheet(name)
        cache[i] = {}
        ws.sheet_view.showGridLines = False
        ws.column_dimensions["A"].width = 2
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_margins = PageMargins(left=.25, right=.25, top=.25, bottom=.25)
        ws["B2"] = f"Flipkart sales   /   {d[DATE].min():%d %b %Y} to {d[DATE].max():%d %b %Y}"
        ws["B3"] = name
        if name == "Orders":
            ws["C3"] = "Source: flipkart_sales.csv"
            ws.print_area = "A1"
        if name != "Overview":
            ws.freeze_panes = "C6"
            ws.print_title_rows = "1:5"
            ws.auto_filter.ref = f"B5:{letter(len(frame.columns)+1)}{len(frame)+5}"
        for j, key in enumerate(frame, 2):
            ws.column_dimensions[letter(j)].width = max(30 if j == 2 or name=="Overview" else 19, len(key)+7)
            ws.cell(2,j).border = Border(bottom=Side(style="thin", color="99B8CB"))
            ws.cell(5,j,key)
        for r, row in enumerate(frame.itertuples(index=False, name=None), 6):
            for j, val in enumerate(row, 2):
                field = row[0] if name == "Overview" and j == 3 else frame.columns[j-2]
                cell = ws.cell(r,j)
                if pd.isna(val):
                    continue
                formula = None
                if name == "Overview" and j == 3 and r-6 < len(formulas):
                    formula = formulas[r-6]
                elif name in tables:
                    dim = ranges[dict(Monthly="L", Categories="D", Products="C", Payments="I")[name]]
                    targets = dict(Revenue="G", Units="F", Rating="J", Price="E")
                    if field in targets:
                        fn = "AVERAGEIFS" if field in ("Rating","Price") else "SUMIFS"
                        formula = f"{fn}({ranges[targets[field]]},{dim},$B{r})"
                    elif field == "Orders":
                        formula = f"COUNTIFS({dim},$B{r})"
                    elif field == "Rated":
                        formula = f'COUNTIFS({dim},$B{r},{ranges["J"]},">0")'
                    elif field == "Share":
                        formula = f'IFERROR(C{r}/SUM(C$6:C${len(frame)+5}),"n.a.")'
                    elif field == "Cumulative":
                        formula = f"SUM(J$6:J{r})"
                    elif field == "ABC":
                        formula = f'IF(K{r}-J{r}<0.8,"A",IF(K{r}-J{r}<0.95,"B","C"))'
                    elif field == "Review":
                        formula = f'AND(C{r}>=PERCENTILE(C$6:C${len(frame)+5},0.75),G{r}<3,G{r}<>"")'
                    elif field == "AOV":
                        formula = f"C{r}/D{r}"
                    elif field == "MoM":
                        formula = f'IFERROR(C{r}/C{r-1}-1,"n.a.")'
                if formula:
                    cache[i][cell.coordinate] = val
                    cell.value = "=" + formula
                else:
                    cell.value = val
                if field in [PRICE, SALES, "Revenue", "AOV", "Price"]:
                    cell.number_format = MONEY
                elif field in ("MoM", "Share", "Cumulative"):
                    cell.number_format = "0.0%"
                elif field == DATE:
                    cell.number_format = "dd mmm yyyy"
                elif isinstance(val, float):
                    cell.number_format = "#,##0.00"
        for row in ws.iter_rows(min_row=2, min_col=2):
            n = row[0].row
            ws.row_dimensions[n].height = 22 if n==2 else 14
            for cell in row:
                cell.font = Font(name="Helvetica Neue", size=14 if n==2 else 10,
                                 bold=n in (2,5), color="233B50")
                cell.alignment = Alignment(vertical="center", horizontal="center" if n==5 else "general")
                if n==5 or n>=6 and n%2==0:
                    cell.fill = PatternFill("solid", fgColor="F2F2F2" if n==5 else "EDF5F9")
    buffer = BytesIO()
    book.save(buffer)
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    with ZipFile(buffer) as source, ZipFile(REPORT/"excel_report.xlsx","w",ZIP_DEFLATED) as out:
        for path in source.namelist():
            data = source.read(path)
            if path == "xl/theme/theme1.xml":
                data = data.replace(b'typeface="Calibri"', b'typeface="Helvetica Neue"').replace(b'typeface="Cambria"', b'typeface="Helvetica Neue"')
            if path.startswith("xl/worksheets/sheet") and path.endswith(".xml"):
                values = cache[int(path.split("sheet")[-1][:-4])]
                if values:
                    root = ET.fromstring(data)
                    for c in root.iter(ns+"c"):
                        if c.get("r") in values:
                            value = values[c.get("r")]
                            if isinstance(value, bool):
                                c.set("t","b")
                                value = int(value)
                            elif isinstance(value, str):
                                c.set("t","str")
                            c.find(ns+"v").text = str(value)
                    data = ET.tostring(root, encoding="utf-8")
            out.writestr(path,data)
