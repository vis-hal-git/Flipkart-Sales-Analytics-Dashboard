import logging
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from src.preprocessing import RAW, DATE, PRODUCT, CATEGORY, PRICE, PAY, RATING, SALES, NUM, clean
from src.analytics import products, summarize, periods, insights, kpis, LIMITS
from src.forecasting import forecast

st.set_page_config(page_title="Flipkart | Sales", page_icon="📊", layout="wide")
st.markdown("""<style>

.stApp, [data-testid="stHeader"] {background:#fff; color:#172b49}
.block-container {padding-top:3.6rem; max-width:1500px}
[data-testid="stSidebar"] {background:#f5f8ff; border-right:1px solid #dfe8f5}
[data-testid="stSidebar"] h3 {color:#2356c7}
[data-testid="stDownloadButton"] button:not(:disabled) {
    background:#2259d4; border-color:#2259d4; color:white; font-weight:600;
}
[data-testid="stDownloadButton"] button:hover:not(:disabled) {background:#1843a6}
h1,h2,h3 {letter-spacing:-.035em; color:#172b49}
[data-testid="stColumn"]:nth-child(1) {--accent:#2864e9; --tint:#eff5ff}
[data-testid="stColumn"]:nth-child(2) {--accent:#8054d7; --tint:#f6f1ff}
[data-testid="stColumn"]:nth-child(3) {--accent:#009482; --tint:#ecfaf6}
[data-testid="stColumn"]:nth-child(4) {--accent:#eb981c; --tint:#fff8e9}
[data-testid="stColumn"]:nth-child(5) {--accent:#de5074; --tint:#fff2f5}
[data-testid="stMetric"] {
    background:linear-gradient(120deg,var(--tint,#eff5ff),#fff);
    border:1px solid #e1e8f1; border-top:3px solid var(--accent,#2864e9);
    border-radius:14px; padding:14px; box-shadow:0 3px 9px #19396608;
}
[data-testid="stMetricLabel"] p {color:#475b76; font-weight:500}
[data-testid="stMetricValue"] {font-size:clamp(17px,1.5vw,26px); font-weight:650; color:#142947}
[data-testid="stMetricValue"] > div {white-space:normal; overflow-wrap:anywhere}
[data-testid="stPlotlyChart"] {
    background:#fff; border:1px solid #e1e8f1; border-radius:16px;
    box-shadow:0 4px 14px #19396608;
}
</style>""", unsafe_allow_html=True)
colors = ["#2563eb","#0d9488","#e99b21","#8662d6","#da5977","#388da9"]
px.defaults.template = "plotly_white"
px.defaults.color_discrete_sequence = colors
pages = ["Executive Overview","Sales Analytics","Product Analytics","Customer Ratings",
         "Payment Analytics","Business Insights"]


@st.cache_data
def load(stamp: int) -> pd.DataFrame:
    return clean(pd.read_csv(RAW))[0]


def reset() -> None:
    for key in list(st.session_state):
        if key.startswith("filter_"):
            del st.session_state[key]


def chart(fig: go.Figure, title: str, axis: str = "") -> None:
    fig.update_layout(template="plotly_white", paper_bgcolor="#ffffff", plot_bgcolor="#ffffff",
                      font=dict(color="#354965"), title=dict(text=title, font_size=16,
                      font_color="#172b49", x=.04, xanchor="left"), height=360,
                      barcornerradius=5,
                      margin=dict(l=10,r=12,b=15,t=60), legend_title_text="")
    fig.update_xaxes(showgrid=False, automargin=True)
    fig.update_yaxes(gridcolor="#edf1f7", automargin=True)
    if axis:
        fig.update_layout(**{axis+"axis_tickprefix":"₹"})
    st.plotly_chart(fig, theme=None, use_container_width=True, config={"displaylogo":False})


def table(frame: pd.DataFrame) -> None:
    formats = {c:"₹{:,.2f}" for c in ("Price","Revenue","AOV") if c in frame}
    formats.update({c:"{:.1%}" for c in ("Share","Cumulative","MoM") if c in frame})
    st.dataframe(frame.style.format(formats, precision=2, na_rep="—"),
                 use_container_width=True, hide_index=True)


try:
    all_orders = load(RAW.stat().st_mtime_ns)
except (OSError, ValueError) as error:
    logging.exception("Input error")
    st.error(f"Cannot load the order ledger. {error}")
    st.stop()

with st.sidebar:
    st.markdown("### Flipkart  /  Sales")
    page = st.radio("Workspace", pages, label_visibility="collapsed")
    st.divider()
    st.button("Reset filters", on_click=reset, use_container_width=True)
    lo, hi = all_orders[DATE].min().date(), all_orders[DATE].max().date()
    dates = st.date_input("Order dates", (lo,hi), min_value=lo, max_value=hi, key="filter_dates")
    mask = pd.Series(True,index=all_orders.index)
    for col in [CATEGORY, PRODUCT, PAY]:
        values = st.multiselect(col, sorted(all_orders[col].unique()),key="filter_"+col)
        if values:
            mask &= all_orders[col].isin(values)
    stars = st.slider("Customer rating", 1.,5.,(1.,5.),.1,key="filter_stars")
    mask &= all_orders[RATING].between(*stars) | (all_orders[RATING].isna() & (stars==(1.,5.)))
    low, high = float(all_orders[PRICE].min()), float(all_orders[PRICE].max())
    if high > low:
        prices = st.slider("Unit price (₹)",low,high,(low,high),.01,key="filter_prices")
        mask &= all_orders[PRICE].between(*prices)
    if len(dates)!=2:
        st.info("Choose an end date.")
        st.stop()
    span = tuple(map(pd.Timestamp,dates))
    d = all_orders[mask & all_orders[DATE].between(*span)]
    st.download_button("Download filtered CSV",d.to_csv(index=False).encode("utf-8-sig"),
                       "orders.csv","text/csv", disabled=d.empty,use_container_width=True)

st.title(page)
st.caption(f"{dates[0]:%d %b %Y} – {dates[1]:%d %b %Y}   /   {len(d):,} of {len(all_orders):,} orders   /   INR")
if d.empty:
    st.info("No matching orders. Widen your selection or reset filters.")
    st.stop()

m = periods(d,"M",span)
p, c, pay = products(d), summarize(d,CATEGORY), summarize(d,PAY)
k = kpis(d,span)
if page == pages[0]:
    for cols in [["Revenue","Orders","Units","AOV","Rating"],
                 ["Price","Best seller","Top category","Top payment","MoM"]]:
        for box, key in zip(st.columns(5),cols):
            value = k[key]
            if pd.isna(value):
                value = "—"
            elif key in ("Revenue","Price","AOV"):
                value = f"₹{value:,.2f}"
            elif key=="Rating":
                value = f"{value:.2f} / 5"
            elif key=="MoM":
                value = f"{value:+.1%}"
            elif key in ("Orders","Units"):
                value = f"{value:,}"
            label = {"AOV":"Avg order value","Price":"Avg unit price","MoM":"MoM · "+k["Month"],
                     "Best seller":"Leader by units"}.get(key,key)
            box.metric(label,value)
    st.caption("Growth compares the last two full months. Light bars mark partial periods.")
    chart(px.bar(m,x="Period",y="Revenue",color="Full",color_discrete_map={True:colors[0],False:"#abc6f7"},
                 hover_data=["Orders","Units"]).update_layout(showlegend=False),"Monthly revenue","y")
    left,right = st.columns(2)
    with left:
        chart(px.pie(c,names=CATEGORY,values="Revenue",hole=.64),"Revenue mix")
    with right:
        chart(px.bar(p.nlargest(7,"Units").sort_values("Units"),x="Units",y=PRODUCT,
                     orientation="h",text="Units",color_discrete_sequence=[colors[1]]),"Top products by units")
elif page == pages[1]:
    interval = st.selectbox("Revenue interval",["Monthly","Quarterly","Weekly","Daily"])
    t = periods(d,interval[0],span)
    chart(px.bar(t,x="Period",y="Revenue",color="Full",color_discrete_map={True:colors[0],False:"#abc6f7"},hover_data=["Orders","Units"]),
          interval+" revenue · full period flag","y")
    peak = t[t.Full & t.Revenue.gt(0)]
    if len(peak):
        best = peak.loc[peak.Revenue.idxmax()]
        st.caption(f"Highest complete period  {best.Period}  /  ₹{best.Revenue:,.2f}")
    chart(px.bar(m.assign(Growth=m.MoM*100),x="Period",y="Growth")
          .update_traces(marker_color=[colors[4] if rate < 0 else colors[1] for rate in m.MoM])
          .update_yaxes(ticksuffix="%"),
          "Monthly change · full months only")
    day = summarize(d,"Weekend")
    calendar = pd.date_range(*span)
    day["Days"] = day.Weekend.map(pd.Series(calendar.weekday>=5).value_counts())
    day["Revenue per day"] = day.Revenue/day.Days
    day["Weekend"] = day.Weekend.map({True:"Weekend",False:"Weekday"})
    chart(px.bar(day,x="Weekend",y="Revenue per day",color="Weekend",color_discrete_sequence=[colors[0], colors[3]]).update_layout(showlegend=False),"Revenue per calendar day","y")
    table(day)
    st.subheader("Weekly forecast evaluation")
    note, test = forecast(d,span)
    st.info(note)
    if len(test):
        chart(px.line(test,x="Week",y=["Actual","Smoothing","Mean"],markers=True),
              "Held-out weeks · overlapping estimates may coincide","y")
elif page == pages[2]:
    left,right = st.columns(2)
    metric = left.selectbox("Rank by",["Revenue","Units"])
    side = right.radio("Show",["Top 10","Bottom 10"],horizontal=True)
    rank = p.sort_values(metric,ascending=side=="Bottom 10").head(10)
    chart(px.bar(rank.iloc[::-1],x=metric,y=PRODUCT,orientation="h",
                 color_discrete_sequence=[colors[1] if metric=="Units" else colors[0]]),side+" by "+metric,
          "x" if metric=="Revenue" else "")
    table(c)
    fig = go.Figure(go.Bar(x=p[PRODUCT],y=p.Revenue,name="Revenue",marker_color=colors[0]))
    fig.add_scatter(x=p[PRODUCT],y=p.Cumulative,name="Cumulative share",yaxis="y2",line_color=colors[2])
    fig.update_layout(yaxis2=dict(overlaying="y",side="right",tickformat=".0%",range=[0,1.05]))
    chart(fig,"Revenue concentration","y")
    st.caption("Class A includes the products needed to reach 80% of sales. B extends through 95%. C covers the remainder.")
    table(p)
    chart(px.histogram(d,x=PRICE,nbins=30),"Unit price distribution","x")
elif page == pages[3]:
    rated = d.dropna(subset=[RATING])
    if rated.empty:
        st.info("No valid ratings for this selection.")
        st.stop()
    left,right = st.columns(2)
    with left:
        chart(px.histogram(rated,x=RATING,nbins=20,color_discrete_sequence=[colors[3]]),"Ratings per order")
    with right:
        chart(px.box(rated,x=CATEGORY,y=RATING,color=CATEGORY).update_layout(showlegend=False),"Category satisfaction")
    chart(px.line(m,x="Period",y="Rating",markers=True,color_discrete_sequence=[colors[3]]),"Monthly mean rating")
    x = st.radio("Compare rating with",[PRICE,SALES],horizontal=True)
    chart(px.scatter(rated,x=x,y=RATING,color=CATEGORY,opacity=.6,hover_name=PRODUCT),
          "Rating by order","x")
    st.caption("Order-level correlations with rating")
    table(pd.DataFrame({method:rated[NUM].corr(method)[RATING] for method in ["pearson","spearman"]})
          .drop(RATING).rename_axis("Variable").reset_index())
    st.subheader("Products to review")
    st.caption("Top quartile by revenue with mean rating below 3/5.")
    if p.Review.any():
        table(p[p.Review])
    else:
        st.write("No products meet both criteria.")
    st.subheader("Product ratings · highest to lowest")
    table(p.sort_values("Rating",ascending=False))
elif page == pages[4]:
    left,right = st.columns(2)
    with left:
        chart(px.pie(pay,names=PAY,values="Orders",hole=.56),"Share of orders")
    with right:
        chart(px.bar(pay,x=PAY,y="Revenue"),"Payment revenue","y")
    chart(px.bar(pay,x=PAY,y="AOV",color_discrete_sequence=[colors[2]]),"Average order value","y")
    table(pay)
    mix = pd.crosstab(d[CATEGORY],d[PAY],normalize="index")
    chart(px.imshow(mix,text_auto=".1%",color_continuous_scale="Blues",aspect="auto"),
          "Payment share within each category")
else:
    for line in insights(d,span):
        st.markdown("- "+line)
    st.subheader("Interpretation")
    st.write(LIMITS)
    st.caption("The review list uses the upper revenue quartile and average ratings below three stars.")
