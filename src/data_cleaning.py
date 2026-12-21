"""Reproducible cleaning: raw CSVs -> cleaned tables + audit."""
from pathlib import Path
import json
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, CLEAN, PROC, REPORTS = ROOT/"data/raw", ROOT/"data/cleaned", ROOT/"data/processed", ROOT/"reports"
LAUNCH = pd.Timestamp("2026-09-28")
CITY = {"bengaluru":"Bengaluru","bangalore":"Bengaluru","blr":"Bengaluru","mumbai":"Mumbai","bombay":"Mumbai",
        "gurugram":"Gurugram","gurgaon":"Gurugram","hyderabad":"Hyderabad","hyd":"Hyderabad"}
FILES = ["orders.csv","customers.csv","stores.csv","riders.csv","experiment_assignment.csv","cost_sheet.json","cost_rider_by_hour.csv"]

def normalize_city(s):
    out = s.str.strip().str.lower().map(CITY)
    if out.isna().any():
        raise ValueError(f"Unmapped city: {sorted(s[out.isna()].astype(str).unique())}")
    return out

def to_ist(created, source):
    """legacy_pos is UTC (+5:30 to IST); app is already naive IST."""
    t = pd.to_datetime(created.str.rstrip("Z"), format="mixed", errors="coerce")
    return t + pd.to_timedelta((source == "legacy_pos").astype(int) * 330, unit="min")

def is_night(t):
    return t.dt.hour < 4

def dedupe(o):
    """One row per order_id; prefer the app record (native IST)."""
    order = o.assign(_p=(o.source_system != "app").astype(int)).sort_values(["order_id","_p"], kind="stable")
    return order.drop_duplicates("order_id").drop(columns="_p")

def store_night_grid(night_orders, stores, nights, cost):
    ids = stores.loc[stores.night_enabled, "store_id"]
    grid = pd.MultiIndex.from_product([ids, nights], names=["store_id","night_date"]).to_frame(index=False)
    n = night_orders.groupby(["store_id","night_date"]).size().rename("orders").reset_index()
    grid = grid.merge(n, how="left").fillna({"orders":0}).merge(stores[["store_id","city"]])
    grid["store_cost"] = cost
    return grid

def run():
    missing = [f for f in FILES if not (RAW/f).exists()]
    if missing:
        raise FileNotFoundError(f"Missing in data/raw: {', '.join(missing)}")
    for d in (CLEAN, PROC, REPORTS): d.mkdir(parents=True, exist_ok=True)
    o = pd.read_csv(RAW/"orders.csv")
    stores, cust, riders, exp = (pd.read_csv(RAW/f"{n}.csv") for n in ("stores","customers","riders","experiment_assignment"))
    sheet = json.loads((RAW/"cost_sheet.json").read_text())
    rider = pd.read_csv(RAW/"cost_rider_by_hour.csv")
    raw_city = o.city.copy()
    for d in (o, cust, stores, riders): d["city"] = normalize_city(d.city)
    o["created_ist"] = to_ist(o.created_at, o.source_system)
    if o.created_ist.isna().any(): bad = int(o.created_ist.isna().sum()); raise ValueError(f"{bad} unparseable timestamps")

    dup = o[o.order_id.duplicated(keep=False)].copy()
    conflicts = {c:int((dup.groupby("order_id")[c].nunique(dropna=False) > 1).sum())
                 for c in ["customer_id","store_id","status","gmv","discount","delivery_fee","created_ist","city"]}
    u = dedupe(o)
    dup["kept"] = dup.index.isin(u.index)
    dup.sort_values("order_id").to_csv(REPORTS/"duplicate_audit.csv", index=False)

    valid = u[~(u.is_test | u.customer_id.eq("C_TEST_QA"))].copy()
    d = valid[valid.status == "DELIVERED"].copy()
    d["is_night"] = is_night(d.created_ist).astype(int)
    d["hour"] = d.created_ist.dt.hour
    d["night_date"] = d.created_ist.dt.strftime("%Y-%m-%d")
    d["week"] = (d.created_ist.dt.normalize() - pd.to_timedelta(d.created_ist.dt.weekday, unit="D")).dt.strftime("%Y-%m-%d")
    d["since_launch"] = (d.created_ist >= LAUNCH).astype(int)

    r = valid[valid.status == "REFUNDED"].copy()
    r["original_order_id"] = r.order_id.str.replace(r"-R$", "", regex=True)
    linked = r.original_order_id.isin(d.order_id)

    last = d.created_ist.max().normalize()
    nights = pd.date_range(LAUNCH, last).strftime("%Y-%m-%d")
    nightly = d[(d.since_launch == 1) & (d.is_night == 1)]
    off = int((~nightly.store_id.isin(stores[stores.night_enabled].store_id)).sum())
    if off: raise ValueError(f"{off} night orders at non-night-enabled stores")
    grid = store_night_grid(nightly, stores, nights, sheet["night_store_cost_per_store_per_night_inr"])

    d = d.merge(rider.rename(columns={"rider_cost_per_order":"rider_cost"}), on="hour", how="left", validate="m:1")
    d["net_revenue"] = sheet["gross_margin_on_goods"] * (d.gmv - d.discount) + d.delivery_fee
    d["packaging"] = sheet["packaging_cost_per_order"]
    d["variable_cm"] = d.net_revenue - d.rider_cost - d.packaging
    d = d.merge(grid.assign(store_alloc=grid.store_cost/grid.orders.where(grid.orders > 0))[["store_id","night_date","store_alloc"]],
                on=["store_id","night_date"], how="left")
    d["store_alloc"] = d.store_alloc.where((d.is_night == 1) & (d.since_launch == 1), 0).fillna(0)
    d = d.merge(exp[["customer_id","experiment_group"]], on="customer_id", how="left", validate="m:1")
    d["refund_amount"] = d.order_id.map((-r.groupby("original_order_id").gmv.sum())).fillna(0)

    d.to_csv(CLEAN/"orders_clean.csv", index=False); r.to_csv(CLEAN/"refunds_clean.csv", index=False)
    for n, t in [("customers",cust),("stores",stores),("riders",riders),("experiment_assignment",exp),("cost_rider_by_hour",rider)]:
        t.to_csv(CLEAN/f"{n}.csv", index=False)
    grid.to_csv(PROC/"store_night_costs.csv", index=False)

    n = len(o); q = []
    def add(section, metric, value, base=None):
        q.append((section, metric, value, round(100*value/base, 3) if base else None))
    add("rows","raw rows",n); add("rows","unique order IDs",o.order_id.nunique(),n)
    add("duplicates","excess rows removed",n-len(u),n); add("duplicates","fully identical excess rows",int(pd.read_csv(RAW/"orders.csv").duplicated().sum()),n)
    add("duplicates","rows in duplicate groups",len(dup),n); add("duplicates","duplicate groups",dup.order_id.nunique())
    for k,v in conflicts.items(): add("duplicates",f"groups disagreeing on {k}",v)
    add("test","test rows (raw)",int(o.is_test.sum()),n); add("test","test unique orders removed",len(u)-len(valid),len(u))
    for k,v in o.status.value_counts().items(): add("status (raw)",k,int(v),n)
    add("refunds","clean refund rows",len(r)); add("refunds","refunded amount INR",round(float(-r.gmv.sum()),2))
    add("refunds","unlinked to a delivered order",int((~linked).sum()),len(r))
    add("time","UTC rows (ending Z)",int(o.created_at.str.endswith("Z").sum()),n)
    add("time","naive IST rows",int((~o.created_at.str.endswith("Z")).sum()),n); add("time","unparseable",0,n)
    for k,v in raw_city.value_counts().items(): add("raw city spelling",f"{k} -> {CITY[k.strip().lower()]}",int(v),n)
    for k,v in o.drop(columns="created_ist").isna().sum().items():
        if v: add("missing",k,int(v),n)
    add("missing","delivered_minutes among clean delivered",int(d.delivered_minutes.isna().sum()),len(d))
    for col, ref in [("customer_id",cust.customer_id),("store_id",stores.store_id),("rider_id",riders.rider_id)]:
        add("foreign keys",f"unmatched {col} (non-test)",int((~valid[col].isin(ref)).sum()),len(valid))
    add("foreign keys","clean orders without experiment group",int(d.experiment_group.isna().sum()),len(d))
    add("suspicious","delivered with GMV <= 0",int((d.gmv<=0).sum()),len(d)); add("suspicious","discount > GMV",int((d.discount>d.gmv).sum()),len(d))
    add("store nights","total",len(grid)); add("store nights","zero-order",int((grid.orders==0).sum()),len(grid))
    pd.DataFrame(q, columns=["section","metric","value","pct"]).to_csv(REPORTS/"data_quality_report.csv", index=False)

if __name__ == "__main__":
    run()
