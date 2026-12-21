"""One-page CFO memo (Markdown + PDF) from computed outputs."""
import pandas as pd
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph
from data_cleaning import CLEAN, PROC, REPORTS

def facts():
    o = pd.read_csv(CLEAN/"orders_clean.csv"); o = o[o.since_launch==1]; n = o[o.is_night==1]
    sn = pd.read_csv(PROC/"store_night_costs.csv")
    city = (n.groupby("city").variable_cm.sum() - sn.groupby("city").store_cost.sum())/n.groupby("city").size()
    fixed = sn.store_cost.sum()
    return dict(n=len(n), stores_n=len(sn), zero=int((sn.orders==0).sum()), fixed=fixed, total=n.variable_cm.sum()-fixed,
        rev=n.net_revenue.mean(), rider=n.rider_cost.mean(), pack=n.packaging.mean(), store=fixed/len(n),
        day=o[o.is_night==0].variable_cm.mean(), city=city.sort_values(ascending=False))

def run():
    f = facts(); r = pd.read_csv(REPORTS/"experiment_results.csv").set_index("metric")
    w = pd.read_csv(REPORTS/"experiment_weekly.csv"); ret = pd.read_csv(REPORTS/"experiment_retention.csv").set_index("group")
    s = pd.read_csv(REPORTS/"experiment_secondary.csv").set_index("experiment_group")
    p = r.loc["Night orders per assigned customer"]; cm = r.loc["Total variable CM per assigned, day+night (INR)"]
    ncm = r.loc["Night variable CM per assigned (INR)"]
    cm_per = f["total"]/f["n"]
    rec = "REDESIGN: end blanket free night delivery and restrict night operations while testing fixes" if cm_per < 0 else "EXPAND cautiously"
    sig = lambda lo,hi: "statistically clear" if lo*hi > 0 else "not statistically distinguishable from zero"
    cities = ", ".join(f"{c} {v:.2f}" for c,v in f["city"].items())
    sections = [
     ("Recommendation", rec + "."),
     ("Is night delivery profitable?", f"{'No' if cm_per<0 else 'Yes'}. Contribution since launch is INR {f['total']:,.0f}, or INR {cm_per:.2f} per night order, against INR {f['day']:.2f} per day order."),
     ("Cost drivers (per night order)", f"Net revenue INR {f['rev']:.2f}; rider INR {f['rider']:.2f}; packaging INR {f['pack']:.2f}; store INR {f['store']:.2f}. Store cost totals INR {f['fixed']:,.0f} over {f['stores_n']} store-nights ({f['zero']} with no orders)."),
     ("Cities (contribution per night order, best to worst, INR)", cities + "."),
     ("Does free delivery add demand?", f"Night orders per assigned customer rose {p.lift_pct:.1f}% (95% CI {p.lift_lo:.1f}% to {p.lift_hi:.1f}%). Average night fee was INR {s.loc['free_delivery','avg_delivery_fee']:.0f} against INR {s.loc['control','avg_delivery_fee']:.0f}."),
     ("What does it cost?", f"Night variable contribution per assigned customer changed by INR {ncm['diff']:.2f} (CI {ncm.diff_lo:.2f} to {ncm.diff_hi:.2f}). Day plus night changed by INR {cm['diff']:.2f} (CI {cm.diff_lo:.2f} to {cm.diff_hi:.2f}), {sig(cm.diff_lo,cm.diff_hi)}. Fixed store cost is excluded here."),
     ("Is it sustained?", f"Weekly lift went from {w.lift_pct.iloc[0]:.1f}% in week 1 to {w.lift_pct.iloc[-1]:.1f}% in week 8 (CI {w.lift_lo.iloc[-1]:.1f}% to {w.lift_hi.iloc[-1]:.1f}%). Early night buyers active again in weeks 7-8: free {ret.loc['free_delivery','retained_wk7_8_pct']:.1f}%, control {ret.loc['control','retained_wk7_8_pct']:.1f}%."),
     ("Next steps", "1) Stop blanket free night delivery, keeping a holdout for any new offer. 2) Test a fee waiver with a minimum basket. 3) Review each night store's orders per night against its INR 2,300 cost and consolidate the weakest, starting in the worst city. 4) Re-decide after 4-6 weeks; discontinue if contribution stays negative."),
     ("Assumptions and risks", "Margin is 22% of GMV less discount, plus fee. Refunds reduce net GMV and refund rate but, following the official formula, not contribution margin, so losses may be understated. Closing stores may lose orders or slow delivery. Only 8 post-launch weeks; no session data, so conversion is unknown. The minimum-basket test is a hypothesis, not a measured result.")]
    title = "CFO decision memo: Zippto Night Owl (28 Sep to 22 Nov 2026)"
    (REPORTS/"cfo_decision_memo.md").write_text(f"# {title}\n\n" + "\n\n".join(f"**{h.rstrip('?')}{'?' if h.endswith('?') else '.'}** {b}" for h,b in sections) + "\n")
    st = getSampleStyleSheet()
    SimpleDocTemplate(str(REPORTS/"cfo_decision_memo.pdf"), topMargin=40, bottomMargin=40).build(
        [Paragraph(title, st["Title"])] + [x for h,b in sections for x in (Paragraph(h, st["Heading4"]), Paragraph(b, st["BodyText"]))])
