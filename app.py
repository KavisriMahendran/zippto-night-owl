import io, sys, zipfile
from pathlib import Path
import pandas as pd
import streamlit as st

try:
    px = __import__("plotly.express", fromlist=["express"])
except ImportError:
    st.error("Missing required package: plotly. Add `plotly` to the app requirements and restart.")
    st.stop()
sys.path.insert(0, str(Path(__file__).parent/"src"))
from data_cleaning import RAW, CLEAN, PROC, REPORTS, FILES
import pipeline

st.set_page_config(page_title="Zippto Night Owl", page_icon="🌙", layout="wide")
DONE = PROC/".complete"

@st.cache_resource(show_spinner="Preparing data (about a minute on first run)...")
def prepare():
    if not DONE.exists():
        pipeline.run(); DONE.touch()
    return True

if not DONE.exists() and not all((RAW/f).exists() for f in FILES):
    st.title("Dataset required")
    st.info("Upload the challenge ZIP (zippto_night_owl_v1.1.zip). It stays on this app server, and every visitor to this app then sees the results.")
    up = st.file_uploader("Dataset ZIP", type="zip")
    if up:
        z = zipfile.ZipFile(io.BytesIO(up.getvalue()))
        missing = set(FILES) - set(z.namelist())
        if missing: st.error(f"ZIP is missing: {', '.join(sorted(missing))}")
        else:
            RAW.mkdir(parents=True, exist_ok=True)
            for f in FILES: (RAW/f).write_bytes(z.read(f))
            st.rerun()
    st.stop()
try: prepare()
except Exception as e:
    st.error(f"Data preparation failed: {e}"); st.stop()

@st.cache_data
def load():
    return (pd.read_csv(CLEAN/"orders_clean.csv", parse_dates=["created_ist"]), pd.read_csv(PROC/"store_night_costs.csv"),
            pd.read_csv(CLEAN/"experiment_assignment.csv"))
@st.cache_data
def rep(name): return pd.read_csv(REPORTS/f"{name}.csv")

def inr(v):
    if pd.isna(v): return "–"
    s = f"{abs(v):.2f}"; whole, frac = s.split(".")
    head, tail = whole[:-3], whole[-3:]
    while len(head) > 2: tail = head[-2:]+","+tail; head = head[:-2]
    return ("-" if v<0 else "")+"₹"+(head+","+tail if head else tail)+"."+frac

o, sn, exp = load()
page = st.sidebar.radio("Page", ["Executive Overview","Night vs Day Economics","Customer Behaviour","Experiment Results","Data Quality"])
cities = st.sidebar.multiselect("City", sorted(o.city.unique()), sorted(o.city.unique()))
lo, hi = pd.Timestamp("2026-09-28").date(), o.created_ist.max().date()
dates = st.sidebar.date_input("Dates (default: since launch)", (lo,hi), min_value=o.created_ist.min().date(), max_value=hi)
start, end = dates if len(dates)==2 else (dates[0], dates[0])
hours = st.sidebar.slider("Hour (IST)", 0, 23, (0,23))
period = st.sidebar.radio("Period", ["All","Night","Day"], horizontal=True)
group = st.sidebar.selectbox("Experiment group", ["All","free_delivery","control"])

day = o.created_ist.dt.date
f = o[o.city.isin(cities) & (day>=start) & (day<=end) & o.hour.between(*hours)]
if period != "All": f = f[f.is_night == int(period=="Night")]
if group != "All": f = f[f.experiment_group==group]
night, dayo = f[f.is_night==1], f[f.is_night==0]

# Fixed cost: empty store-nights count only when every night hour and both groups are in view
grid = sn[sn.city.isin(cities) & (sn.night_date>=str(start)) & (sn.night_date<=str(end))]
full = group=="All" and hours[0]==0 and hours[1]>=3 and period!="Day"
fixed = grid.store_cost.sum() if full else night.store_alloc.sum()
if group!="All": fixed = 0.0
night_cm = (night.variable_cm.sum()-fixed)/len(night) if len(night) else float("nan")

st.title(page)
if group!="All": st.caption("Group filter on: contribution is shown before fixed store costs, which are not split between groups.")
elif not full and period!="Day": st.caption("Partial night hours: fixed cost is each selected order's share of its store-night.")
if page!="Data Quality" and f.empty: st.warning("No orders match these filters."); st.stop()

def chart(fig): st.plotly_chart(fig)
def drill(df):
    with st.expander(f"Drill down: {len(df):,} orders (first 1,000 shown)"):
        st.dataframe(df[["order_id","customer_id","created_ist","city","store_id","gmv","delivery_fee","variable_cm","experiment_group"]].head(1000), hide_index=True)

if page=="Executive Overview":
    k = st.columns(4)
    k[0].metric("Delivered orders", f"{len(f):,}"); k[1].metric("Net GMV", inr((f.gmv-f.refund_amount).sum()))
    k[2].metric("Night share", f"{100*f.is_night.mean():.2f}%"); k[3].metric("Night CM / order", inr(night_cm))
    n = night.groupby("customer_id").size()
    k = st.columns(3)
    k[0].metric("Day CM / order", inr(dayo.variable_cm.mean())); k[1].metric("Night repeat rate", f"{100*(n>=2).mean():.2f}%" if len(n) else "–")
    p = rep("experiment_results").iloc[0]; k[2].metric("Experiment lift (full period, all cities)", f"{p.lift_pct:.2f}%")
    st.subheader("Verdict (full post-launch period, unfiltered)")
    st.markdown((REPORTS/"cfo_decision_memo.md").read_text().split("\n",1)[1])
    st.download_button("Download CFO memo (PDF)", (REPORTS/"cfo_decision_memo.pdf").read_bytes(), "cfo_decision_memo.pdf")
    chart(px.line(f.groupby(["week","is_night"]).size().rename("orders").reset_index().astype({"is_night":str}), x="week", y="orders", color="is_night", title="Weekly orders (1 = night)"))
    with st.expander("12 official answers (fixed definitions, ignore filters)"):
        st.dataframe(rep("business_answers")[["question","business_question","answer","interpretation"]], hide_index=True)
elif page=="Night vs Day Economics":
    rows = []
    for name, d, fx in [("Night",night,fixed),("Day",dayo,0)]:
        if len(d): rows.append(dict(period=name, revenue=d.net_revenue.mean(), rider=-d.rider_cost.mean(), packaging=-d.packaging.mean(), store=-fx/len(d)))
    b = pd.DataFrame(rows); b["contribution"] = b[["revenue","rider","packaging","store"]].sum(axis=1)
    chart(px.bar(b.melt("period"), x="variable", y="value", color="period", barmode="group", title="Per order (INR)"))
    st.dataframe(b.style.format({c:inr for c in b.columns[1:]}), hide_index=True)
    c = st.columns(3)
    c[0].metric("Night fixed cost", inr(fixed)); c[1].metric("Store-nights in city/date view", f"{len(grid):,}"); c[2].metric("Zero-order store-nights", int((grid.orders==0).sum()))
    city = f.assign(cm=f.variable_cm-(f.store_alloc if group=="All" else 0)).groupby(["city","is_night"]).agg(v=("cm","sum"), n=("cm","size")).reset_index()
    if full:
        empty = grid[grid.orders==0].groupby("city").store_cost.sum()
        city.loc[city.is_night==1,"v"] -= city.city.map(empty).fillna(0)
    city["cm"] = city.v/city.n; city["period"] = city.is_night.map({1:"Night",0:"Day"})
    chart(px.bar(city, x="city", y="cm", color="period", barmode="group", title="Contribution per order by city"))
    h = f.assign(cm=f.variable_cm-(f.store_alloc if group=="All" else 0)).groupby("hour").cm.mean().reset_index()
    chart(px.bar(h, x="hour", y="cm", title="Contribution per order by hour"))
    if len(grid): chart(px.histogram(grid, x="orders", title="Orders per store-night (all hours and groups)"))
    drill(f)
elif page=="Customer Behaviour":
    n = night.groupby("customer_id").size()
    users = exp if group=="All" else exp[exp.experiment_group==group]
    users = users.merge(pd.read_csv(CLEAN/"customers.csv")[["customer_id","city"]]); users = users[users.city.isin(cities)]
    k = st.columns(3)
    k[0].metric("Night participation (of assigned, home city)", f"{100*users.customer_id.isin(n.index).mean():.2f}%" if len(users) else "–")
    k[1].metric("Repeat rate", f"{100*(n>=2).mean():.2f}%" if len(n) else "–"); k[2].metric("Night orders per assigned", f"{users.customer_id.map(n).fillna(0).mean():.3f}")
    w = night.groupby(["week","experiment_group"]).agg(orders=("order_id","size"), customers=("customer_id","nunique")).reset_index()
    if len(w):
        chart(px.line(w, x="week", y="customers", color="experiment_group", title="Weekly night customers"))
        w["freq"] = w.orders/w.customers
        chart(px.line(w, x="week", y="freq", color="experiment_group", title="Night orders per active customer"))
    else: st.info("No night orders in this view.")
    drill(f)
elif page=="Experiment Results":
    st.info("Official statistics below use all assigned customers since launch and ignore the sidebar. The last chart follows the filters.")
    r = rep("experiment_results"); st.dataframe(r.round(4), hide_index=True)
    st.caption("5,000 customer-level bootstrap resamples, seed 42; 95% percentile intervals; Welch t-test p-values, not corrected for multiple tests.")
    w = rep("experiment_weekly")
    chart(px.line(w.assign(up=w.lift_hi-w.lift_pct, down=w.lift_pct-w.lift_lo), x="week", y="lift_pct", error_y="up", error_y_minus="down", title="Weekly lift in night orders (%)"))
    st.subheader("Retention: early night buyers active in weeks 7-8"); st.dataframe(rep("experiment_retention"), hide_index=True)
    st.subheader("Secondary metrics"); st.dataframe(rep("experiment_secondary"), hide_index=True)
    st.subheader("Baseline balance"); st.dataframe(rep("experiment_balance"), hide_index=True)
    st.markdown("**Limitations.** Tenure differs slightly between groups (see balance table). Only 8 weeks. No session or visitor data, so no conversion rate. Retention cohorts form after assignment, so compare them descriptively. Fixed store cost is a platform cost shared by both groups, so it is not split.")
    if len(night):
        chart(px.bar(night.groupby(["week","experiment_group"]).size().rename("orders").reset_index(), x="week", y="orders", color="experiment_group", barmode="group", title="Filtered night orders"))
    drill(night)
else:
    st.caption("Whole-dataset audit; sidebar filters do not apply.")
    q = rep("data_quality_report"); st.dataframe(q, hide_index=True)
    chart(px.bar(q[q.section=="raw city spelling"], x="value", y="metric", orientation="h", title="City mapping"))
    st.markdown("**Decisions.** Keep the app copy of duplicates (copies agree after IST and city normalisation). Only legacy_pos is shifted +5:30. Test orders excluded. Refunds kept separately. Missing promo codes retained.")
    st.subheader("Duplicate sample"); st.dataframe(rep("duplicate_audit").head(500), hide_index=True)
    st.subheader("Refund sample"); st.dataframe(pd.read_csv(CLEAN/"refunds_clean.csv").head(500), hide_index=True)
