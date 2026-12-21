"""Customer-level experiment analysis (bootstrap, fixed seed)."""
import numpy as np, pandas as pd
from scipy import stats
from data_cleaning import CLEAN, REPORTS, LAUNCH

SEED, B = 42, 5000

def lift(t, c):
    return (np.mean(t)/np.mean(c) - 1)*100

def bootstrap(t, c, b=B, seed=SEED):
    rng = np.random.default_rng(seed); t, c = np.asarray(t, float), np.asarray(c, float)
    bt = np.array([[t[rng.integers(0,len(t),len(t))].mean(), c[rng.integers(0,len(c),len(c))].mean()] for _ in range(b)])
    return dict(free_delivery=t.mean(), control=c.mean(), diff=t.mean()-c.mean(),
                diff_lo=np.percentile(bt[:,0]-bt[:,1],2.5), diff_hi=np.percentile(bt[:,0]-bt[:,1],97.5),
                lift_pct=lift(t,c), lift_lo=np.percentile((bt[:,0]/bt[:,1]-1)*100,2.5),
                lift_hi=np.percentile((bt[:,0]/bt[:,1]-1)*100,97.5),
                p_value=stats.ttest_ind(t,c,equal_var=False).pvalue)

def customer_table(o, exp, cust):
    pre, post = o[o.since_launch==0], o[o.since_launch==1]
    night = post[post.is_night==1]
    x = exp.merge(cust, on="customer_id", how="left").set_index("customer_id")
    x["night_orders"] = night.groupby("customer_id").size()
    x["night_cm"] = night.groupby("customer_id").variable_cm.sum()
    x["total_cm"] = post.groupby("customer_id").variable_cm.sum()
    x["total_orders"] = post.groupby("customer_id").size()
    x["pre_orders"] = pre.groupby("customer_id").size()
    x["pre_gmv"] = pre.groupby("customer_id").gmv.sum()
    x = x.fillna({k:0 for k in ["night_orders","night_cm","total_cm","total_orders","pre_orders","pre_gmv"]})
    x["participated"] = (x.night_orders>0).astype(int)
    x["tenure_days"] = (LAUNCH - pd.to_datetime(x.signup_date)).dt.days
    return x

def run():
    o = pd.read_csv(CLEAN/"orders_clean.csv")
    x = customer_table(o, pd.read_csv(CLEAN/"experiment_assignment.csv"), pd.read_csv(CLEAN/"customers.csv"))
    t, c = x[x.experiment_group=="free_delivery"], x[x.experiment_group=="control"]
    metrics = {"Night orders per assigned customer":"night_orders","Night participation":"participated",
        "Night variable CM per assigned (INR)":"night_cm","Total variable CM per assigned, day+night (INR)":"total_cm",
        "All orders per assigned customer":"total_orders"}
    res = [dict(metric=m, **bootstrap(t[k], c[k])) for m,k in metrics.items()]
    res.append(dict(metric="Night orders per participant", **bootstrap(t[t.participated==1].night_orders, c[c.participated==1].night_orders)))
    res.append(dict(metric="Repeat rate among participants", **bootstrap(t[t.participated==1].night_orders>=2, c[c.participated==1].night_orders>=2)))
    pd.DataFrame(res).to_csv(REPORTS/"experiment_results.csv", index=False)

    bal = []
    for k in ["pre_orders","pre_gmv","tenure_days"]:
        bal.append((k, t[k].mean(), c[k].mean(), (t[k].mean()-c[k].mean())/np.sqrt((t[k].var()+c[k].var())/2), stats.ttest_ind(t[k],c[k]).pvalue))
    ct = pd.crosstab(x.city, x.experiment_group); p = stats.chi2_contingency(ct)[1]
    for city, r in (ct/ct.sum()).iterrows(): bal.append((f"share {city}", r.free_delivery, r.control, None, p))
    bal.append(("assigned customers (SRM test)", len(t), len(c), None, stats.binomtest(len(t),len(x),0.5).pvalue))
    pd.DataFrame(bal, columns=["covariate","free_delivery","control","std_diff","p_value"]).to_csv(REPORTS/"experiment_balance.csv", index=False)

    night = o[(o.since_launch==1)&(o.is_night==1)]
    weekly = []
    cnt = night.groupby(["week","customer_id"]).size()
    for w in sorted(night.week.unique()):
        v = cnt.loc[w].reindex(x.index, fill_value=0)
        a, b_ = v[x.experiment_group=="free_delivery"], v[x.experiment_group=="control"]
        se = np.sqrt(a.var()/len(a)+b_.var()/len(b_)); d = a.mean()-b_.mean()
        weekly.append((w, a.mean(), b_.mean(), lift(a,b_), 100*(d-1.96*se)/b_.mean(), 100*(d+1.96*se)/b_.mean(),
                       stats.ttest_ind(a,b_,equal_var=False).pvalue))
    pd.DataFrame(weekly, columns=["week","free_delivery","control","lift_pct","lift_lo","lift_hi","p_value"]).to_csv(REPORTS/"experiment_weekly.csv", index=False)

    # Habit: cohort first ordering at night in weeks 1-2; active again in weeks 7-8
    wk = sorted(night.week.unique()); first = night.groupby("customer_id").week.min()
    late = set(night[night.week.isin(wk[-2:])].customer_id)
    ret = []
    for g, grp in x.groupby("experiment_group"):
        cohort = first[first.isin(wk[:2]) & first.index.isin(grp.index)]
        ret.append((g, len(cohort), 100*cohort.index.isin(late).mean(), len(grp), int(grp.participated.sum()), int(grp.night_orders.sum())))
    pd.DataFrame(ret, columns=["group","early_cohort","retained_wk7_8_pct","assigned","night_customers","night_orders"]).to_csv(REPORTS/"experiment_retention.csv", index=False)
    g = night.groupby("experiment_group")
    sec = pd.DataFrame({"night_aov":g.gmv.mean(),"avg_delivery_fee":g.delivery_fee.mean(),
          "refund_rate_pct":100*g.refund_amount.sum()/g.gmv.sum(),"variable_cm_per_night_order":g.variable_cm.mean()})
    sec.to_csv(REPORTS/"experiment_secondary.csv")
