import pandas as pd
from data_cleaning import store_night_grid

def test_zero_order_nights_kept():
    stores = pd.DataFrame({"store_id":["s1","s2"],"city":["Mumbai"]*2,"night_enabled":[True,False]})
    orders = pd.DataFrame({"store_id":["s1"],"night_date":["d1"]})
    g = store_night_grid(orders, stores, ["d1","d2"], 2300)
    assert len(g)==2 and (g.orders==0).sum()==1 and g.store_cost.sum()==4600
