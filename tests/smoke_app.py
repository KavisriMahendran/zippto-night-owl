"""python tests/smoke_app.py : renders every page under several filters."""
from pathlib import Path
from streamlit.testing.v1 import AppTest
at = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"), default_timeout=300).run()
pages = at.sidebar.radio[0].options
for period, group, hours in [("All","All",(0,23)),("Night","control",(0,23)),("Day","All",(0,23)),("Night","All",(1,2))]:
    for p in pages:
        at.sidebar.radio[0].set_value(p); at.sidebar.radio[1].set_value(period)
        at.sidebar.selectbox[0].set_value(group); at.sidebar.slider[0].set_value(hours); at.run()
        assert not at.exception and not at.error, (p, period, group, hours, at.exception, at.error)
    print("OK", period, group, hours)
at.sidebar.multiselect[0].set_value([]); at.sidebar.radio[0].set_value(pages[0]); at.run()
assert not at.exception; print("OK empty selection")
