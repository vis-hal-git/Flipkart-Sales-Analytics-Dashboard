"""Rebuild the portable Power BI project from the processed CSV exports."""
import base64
import csv
import gzip
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "powerbi"
REPORT = OUT / "Flipkart.Report"
MODEL = OUT / "Flipkart.SemanticModel"
DEF = REPORT / "definition"
BASE = "https://developer.microsoft.com/json-schemas/fabric/"
ITEM = BASE + "item/"
R = ITEM + "report/definition/"


def save(path, content, schema=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    if schema:
        content = {"$schema": schema + "/schema.json", **content}
    path.write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")


save(OUT/"Flipkart.pbip", {"version":"1.0","artifacts":[{"report":{"path":REPORT.name}}],
     "settings":{"enableAutoRecovery":True}}, BASE+"pbip/pbipProperties/1.0.0")
save(REPORT/"definition.pbir", {"version":"4.0","datasetReference":{"byPath":{"path":"../"+MODEL.name}}},
     ITEM+"report/definitionProperties/2.0.0")
save(MODEL/"definition.pbism", {"version":"1.0","settings":{}}, ITEM+"semanticModel/definitionProperties/1.0.0")
save(DEF/"version.json", {"version":"2.0.0"}, R+"versionMetadata/1.0.0")
theme = json.loads((ROOT/"reports/flipkart_white.json").read_text(encoding="utf-8-sig"))
resource = "RegisteredResources"
filename = "FlipkartWhite.json"
save(REPORT/"StaticResources"/resource/filename, theme)
save(DEF/"report.json", {
    "themeCollection":{"customTheme":{"name":filename,"reportVersionAtImport":"5.55","type":resource}},
    "resourcePackages":[{"name":resource,"type":resource,"items":[
        {"name":filename,"path":filename,"type":"CustomTheme"}]}],
    "settings":{"useStylableVisualContainerHeader":True,"exportDataMode":"AllowSummarized"}},
    R+"report/2.0.0")

money = '"₹"#,##0.00'
measures = {}
def add(name, dax, fmt="#,##0"):
    measures[name] = dict(name=name,expression=dax.splitlines(),formatString=fmt)


add("Revenue","SUM(Sales[Total Sales (INR)])",money)
add("Orders","DISTINCTCOUNT(Sales[Order ID])")
add("Units","SUM(Sales[Quantity Sold])")
add("AOV","DIVIDE([Revenue], [Orders])",money)
add("Average Price","AVERAGE(Sales[Price (INR)])",money)
add("Rating","AVERAGE(Sales[Customer Rating])","0.00")
add("Rated Orders","COUNT(Sales[Customer Rating])")
add("Revenue Share","DIVIDE([Revenue], CALCULATE([Revenue], ALLSELECTED(Sales[Category])))","0.0%")
add("Product Rank","IF(NOT ISBLANK([Revenue]), RANKX(ALLSELECTED(Sales[Product Name]), [Revenue], , DESC, DENSE))")
add("Top 10 Revenue","IF([Product Rank] <= 10, [Revenue])",money)
add("Revenue per Day","DIVIDE([Revenue], COUNTROWS('Calendar'))",money)
add("Running Revenue","""VAR Cutoff = MAX('Calendar'[Date])
RETURN CALCULATE([Revenue], FILTER(ALLSELECTED('Calendar'), 'Calendar'[Date] <= Cutoff))""",money)
add("Monthly Growth","""VAR EndDate = EOMONTH(MAX('Calendar'[Date]), 0)
VAR FirstDate = EOMONTH(EndDate, -2) + 1
VAR ThisStart = EOMONTH(EndDate, -1) + 1
VAR SelectedWindow = FILTER(ALLSELECTED('Calendar'), 'Calendar'[Date] >= FirstDate && 'Calendar'[Date] <= EndDate)
VAR PreviousSales = CALCULATE([Revenue], REMOVEFILTERS('Calendar'), FILTER(SelectedWindow, 'Calendar'[Date] < ThisStart))
RETURN IF(HASONEVALUE('Calendar'[Month]) && COUNTROWS(SelectedWindow) = EndDate - FirstDate + 1,
    DIVIDE(COALESCE([Revenue], 0) - PreviousSales, PreviousSales))""","0.00%;-0.00%;0.00%")
add("Full Month Revenue","IF(SELECTEDVALUE('Calendar'[FullMonth], FALSE()), [Revenue])",money)
add("Partial Month Revenue","IF(SELECTEDVALUE('Calendar'[FullMonth], TRUE()) = FALSE(), [Revenue])",money)

types = {"dateTime":"type date","string":"type text","int64":"Int64.Type",
         "decimal":"Currency.Type","double":"type number","boolean":"type logical"}


def table(name, source):
    path = ROOT/"data/processed"/source
    with path.open(encoding="utf-8-sig") as f:
        headers = next(csv.reader(f))
    columns, convert = [], []
    for col in headers:
        kind = "string"
        if col in ("Date","Order Date"):
            kind = "dateTime"
        elif col in ("Price (INR)","Total Sales (INR)"):
            kind = "decimal"
        elif col in ("FullMonth","Weekend") or col.endswith(" outlier"):
            kind = "boolean"
        elif col in ("Year","Day","Quantity Sold"):
            kind = "int64"
        elif col == "Customer Rating":
            kind = "double"
        info = dict(name=col,sourceColumn=col,dataType=kind,summarizeBy="none")
        if kind == "dateTime":
            info["formatString"] = "dd mmm yyyy"
        if col == "Date":
            info["isKey"] = True
        if kind == "decimal":
            info["formatString"] = money
        columns.append(info)
        convert.append('{"'+col+'", '+types[kind]+'}')
    encoded = base64.b64encode(gzip.compress(path.read_bytes(),mtime=0)).decode()
    chunks = [encoded[i:i+12000] for i in range(0,len(encoded),12000)]
    expr = ["let","    Payload = Text.Combine({"+",".join(map(json.dumps,chunks))+"}),",
            "    Bytes = Binary.Decompress(Binary.FromText(Payload, BinaryEncoding.Base64), Compression.GZip),",
            '    Rows = Csv.Document(Bytes, [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
            '    Headers = Table.PromoteHeaders(Rows, [PromoteAllScalars=true]),',
            '    Typed = Table.TransformColumnTypes(Headers, {'+', '.join(convert)+'}, "en-US")',
            "in","    Typed"]
    t = dict(name=name,columns=columns,partitions=[dict(name=name,mode="import",source=dict(type="m",expression=expr))])
    if name == "Calendar":
        t["dataCategory"] = "Time"
    else:
        t["measures"] = list(measures.values())
    return t


tables = [table("Sales","sales_clean.csv"),table("Calendar","calendar.csv")]
save(MODEL/"model.bim",{"name":"Flipkart","compatibilityLevel":1600,"model":{
    "culture":"en-US","defaultPowerBIDataSourceVersion":"powerBI_V3","sourceQueryCulture":"en-US",
    "tables":tables,"relationships":[dict(name="OrderCalendar",fromTable="Sales",fromColumn="Order Date",
    toTable="Calendar",toColumn="Date",fromCardinality="many",toCardinality="one",crossFilteringBehavior="oneDirection")],
    "annotations":[{"name":"PBI_QueryOrder","value":'["Sales","Calendar"]'}]}})

def literal(value):
    if isinstance(value,str):
        value = "'" + value.replace("'","''") + "'"
    else:
        value = str(value).lower()
    return {"expr":{"Literal":{"Value":value}}}


def color(hexcode):
    return {"solid":{"color":literal(hexcode)}}


def props(**kwargs):
    return [{"properties":kwargs}]


def projection(key):
    is_measure = key in measures
    table_name = "Calendar" if key in ("Month","Date") else "Sales"
    field = {"Measure" if is_measure else "Column":{
        "Expression":{"SourceRef":{"Entity":table_name}},"Property":key}}
    return dict(field=field,queryRef=table_name+"."+key,nativeQueryRef=key)


def visual(kind, rect, title, roles=None, accent="#172B49", sort=None):
    global counter
    counter += 1
    vid = f"{counter:020x}"
    x,y,w,h = rect
    obj = {"visualType":kind,"drillFilterOtherVisuals":True}
    if kind=="textbox":
        obj["objects"]={"general":props(paragraphs=[{"textRuns":[{"value":title,
            "textStyle":{"fontSize":"22pt","fontWeight":"bold","color":"#172B49"}}]}])}
    else:
        container = {"title":props(show=literal(True),text=literal(title),fontColor=color(accent)),
                     "background":props(show=literal(True),color=color("#FFFFFF")),
                     "border":props(show=literal(True),color=color("#DBE5F3"))}
        obj["visualContainerObjects"]=container
        q = {"queryState":{role:{"projections":[projection(k) for k in keys]} for role,keys in roles.items()}}
        if sort:
            q["sortDefinition"]={"sort":[{"field":projection(sort)["field"],
                                 "direction":"Ascending" if sort=="Month" else "Descending"}]}
        obj["query"]=q
        if kind=="card":
            obj["objects"]={"categoryLabels":props(show=literal(False)),
                            "labels":props(color=color(accent))}
            container["title"]=props(show=literal(True),text=literal(title),alignment=literal("center"),
                                     fontColor=color("#425673"))
        if kind=="slicer":
            key=roles["Values"][0]
            obj["syncGroup"]=dict(groupName=key,fieldChanges=True,filterChanges=True)
            obj["objects"]={"data":props(mode=literal("Between" if key=="Date" else "Dropdown")),
                            "header":props(show=literal(False))}
    save(page/"visuals"/vid/"visual.json",{"name":vid,"position":dict(x=x,y=y,width=w,height=h,
         z=counter,tabOrder=counter),"visual":obj},R+"visualContainer/2.1.0")


counter=0
ids=["a10b20c30d40e50f6001","a10b20c30d40e50f6002"]
save(DEF/"pages/pages.json",dict(pageOrder=ids,activePageName=ids[0]),R+"pagesMetadata/1.0.0")
for idx, label in enumerate(["Sales overview","Products and growth"]):
    page = DEF/"pages"/ids[idx]
    save(page/"page.json",dict(name=ids[idx],displayName=label,displayOption="FitToPage",
         height=900,width=1440,objects={"background":props(color=color("#FFFFFF"))}),R+"page/2.0.0")
    visual("textbox",(20,8,1400,56),"Flipkart    /    "+label)
    for i,key in enumerate(["Date","Category","Product Name","Payment Method"]):
        visual("slicer",(20+353*i,70,341,94),"Order dates" if i==0 else key,{"Values":[key]})
    if idx==0:
        for i,(title,metric) in enumerate([("Revenue","Revenue"),("Orders","Orders"),("Units sold","Units"),
                                          ("Average order value","AOV"),("Rating out of 5","Rating")]):
            visual("card",(20+282*i,178,272,112),title,{"Values":[metric]},
                   ["#2059CA","#7444BC","#007669","#A75C00","#B53154"][i])
        visual("lineChart",(20,304,820,276),"Monthly revenue (INR)",
               {"Category":["Month"],"Y":["Revenue"]},sort="Month")
        visual("clusteredColumnChart",(854,304,566,276),"Revenue by category (INR)",
               {"Category":["Category"],"Y":["Revenue"]},sort="Revenue")
        visual("clusteredBarChart",(20,594,820,288),"Top 10 products by revenue (INR)",
               {"Category":["Product Name"],"Y":["Top 10 Revenue"]},sort="Top 10 Revenue")
        visual("donutChart",(854,594,566,288),"Orders by payment method",
               {"Category":["Payment Method"],"Y":["Orders"]})
    else:
        visual("columnChart",(20,180,692,290),"Monthly revenue by source coverage (INR)",
               {"Category":["Month"],"Y":["Full Month Revenue","Partial Month Revenue"]},sort="Month")
        visual("clusteredColumnChart",(728,180,692,290),"Revenue change between full months",
               {"Category":["Month"],"Y":["Monthly Growth"]},sort="Month")
        visual("tableEx",(20,486,918,396),"Product performance",{"Values":["Product Name","Revenue",
               "Product Rank","Orders","Units","Average Price","Rating"]},sort="Revenue")
        visual("clusteredBarChart",(952,486,468,396),"Average order value by payment (INR)",
               {"Category":["Payment Method"],"Y":["AOV"]},sort="AOV")

(OUT/".gitignore").write_text("**/.pbi/\n",encoding="utf8")
(OUT/"OPEN.txt").write_text("""Open Flipkart.pbip in a current Windows Power BI Desktop installation.
Keep the Report and SemanticModel folders beside the project file.
If Desktop prompts for a preview feature, enable Power BI Project and PBIR
in Options > Preview features and restart Desktop.
Select Home > Refresh to populate the imported tables on first open.
The embedded snapshot requires no network access or local CSV paths.
With filters cleared, check 1,000 orders, 3,097 units and INR 75,213,112.74.
Page two distinguishes partial source months from complete months.
The four filters are shared across the two pages.
Choose File > Save As and select Power BI file (.pbix) for a single file.

The model contains a snapshot. Refresh reads that snapshot again.
To update it from new processed CSVs, run python -m src.powerbi in the
original analytics repository. Back up any manual report edits first
because that command regenerates the report definitions.
""", encoding="utf8")
with zipfile.ZipFile(ROOT/"reports/Flipkart-PowerBI.zip","w",zipfile.ZIP_DEFLATED) as z:
    for path in OUT.rglob("*"):
        if path.is_file() and ".pbi" not in path.parts and path.name!=".gitignore":
            z.write(path,path.relative_to(OUT))

