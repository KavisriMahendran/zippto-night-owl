"""Integration checks on the real pipeline outputs (skipped if not built)."""
import pandas as pd, pytest
from data_cleaning import CLEAN, PROC, REPORTS

pytestmark = pytest.mark.skipif(not (CLEAN/"orders_clean.csv").exists(), reason="run src/pipeline.py first")

def test_contribution_and_refunds():
    o = pd.read_csv(CLEAN/"orders_clean.csv"); r = pd.read_csv(CLEAN/"refunds_clean.csv")
    expected = .22*(o.gmv-o.discount)+o.delivery_fee-o.rider_cost-7
    assert (o.variable_cm-expected).abs().max() < 1e-6 and o.order_id.is_unique
    assert r.original_order_id.isin(o.order_id).all()
    assert abs(o.refund_amount.sum()+r.gmv.sum()) < 1e-3
def test_store_cost_fully_allocated():
    o = pd.read_csv(CLEAN/"orders_clean.csv"); g = pd.read_csv(PROC/"store_night_costs.csv")
    assert abs(o.store_alloc.sum()+g[g.orders==0].store_cost.sum()-g.store_cost.sum()) < 1
def test_all_answers():
    a = pd.read_csv(REPORTS/"business_answers.csv")
    assert list(a.question)==list(range(1,13)) and a.answer.notna().all()
