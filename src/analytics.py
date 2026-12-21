"""SQLite database + the 12 business answers (all computed by SQL)."""
import re, sqlite3
import pandas as pd
from data_cleaning import ROOT, RAW, CLEAN, PROC, REPORTS

DB = PROC/"zippto.db"
NOTES = ["Cleaned, delivered, non-test orders.","Refunds attributed to the original order's city and date.",
 "Delivered orders only.","Simple mean of GMV before discount.","Delivered within promised minutes.",
 "Night carries every store-night, including empty ones; day carries no store cost.","First row is the worst city.",
 "Among night customers since launch.","Denominator is delivered GMV.","Excess rows over unique order IDs (all statuses).",
 "legacy_pos rows ending in Z.","Denominator is all assigned customers."]

def build_db():
    DB.unlink(missing_ok=True)
    with sqlite3.connect(DB) as c:
        pd.read_csv(RAW/"orders.csv", usecols=["order_id","created_at"]).to_sql("raw_orders", c, index=False)
        for p in CLEAN.glob("*.csv"):
            name = {"orders_clean":"orders","refunds_clean":"refunds"}.get(p.stem, p.stem)
            pd.read_csv(p).to_sql(name, c, index=False)
        pd.read_csv(PROC/"store_night_costs.csv").to_sql("store_night_costs", c, index=False)
        c.executescript((ROOT/"sql/schema.sql").read_text())

def queries():
    text = (ROOT/"sql/business_questions.sql").read_text()
    return [(int(n), t.strip(), q.strip()) for n,t,q in re.findall(r"-- Q(\d+): (.*?)\n(.*?)(?=\n-- Q|\Z)", text, re.S)]

def answers():
    rows = []
    with sqlite3.connect(DB) as c:
        for n, title, q in queries():
            res = pd.read_sql(q, c)
            ans = "; ".join(", ".join(f"{k}={v}" for k,v in r.items()) for r in res.to_dict("records"))
            rows.append((n, title, ans, q, NOTES[n-1]))
    out = pd.DataFrame(rows, columns=["question","business_question","answer","sql","interpretation"])
    out.to_csv(REPORTS/"business_answers.csv", index=False)
    return out
