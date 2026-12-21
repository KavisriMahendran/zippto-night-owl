import pandas as pd
from data_cleaning import to_ist, is_night, normalize_city, dedupe

def test_timezones():
    t = to_ist(pd.Series(["2026-09-27T18:30:00Z","2026-09-28 00:00:00"]), pd.Series(["legacy_pos","app"]))
    assert list(t) == [pd.Timestamp("2026-09-28")]*2
def test_night_boundaries():
    t = pd.Series(pd.to_datetime(["2026-10-01 00:00:00","2026-10-01 03:59:59","2026-10-01 04:00:00","2026-10-01 23:59:59"]))
    assert list(is_night(t)) == [True,True,False,False]
def test_city():
    assert list(normalize_city(pd.Series([" BLR","Bombay","Gurgaon","hyderabad "]))) == ["Bengaluru","Mumbai","Gurugram","Hyderabad"]
def test_dedupe_prefers_app():
    o = pd.DataFrame({"order_id":["a","a","b"],"source_system":["legacy_pos","app","legacy_pos"]})
    assert list(dedupe(o).source_system) == ["app","legacy_pos"]
