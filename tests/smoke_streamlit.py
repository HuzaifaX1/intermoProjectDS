"""Run every Streamlit page against a stub `streamlit` module to catch NameErrors / import / logic bugs
without a browser.  (It cannot verify real widget rendering - do `streamlit run app/dashboard.py` for that.)"""
import sys, types, runpy
from pathlib import Path
from unittest.mock import MagicMock
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "app"))

class Any(MagicMock):
    def __iter__(self): return iter([Any(), Any(), Any(), Any(), Any(), Any()])
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def __bool__(self): return False        # buttons "not pressed" by default
st = types.ModuleType("streamlit")
def passthrough(f=None, **k): return f if f else (lambda g: g)
st.cache_data = passthrough; st.cache_resource = passthrough
import os
class SS(dict):
    __getattr__ = dict.get
    def __setattr__(self, k, v): self[k] = v
st.session_state = SS()
PRESS = os.getenv("PRESS") == "1"
st.button = lambda *a, **k: PRESS
QUESTION = os.getenv("Q")
def sel(label, options=None, *a, **k):
    if k.get("default") is not None: return k["default"]
    return options[0] if options else None
st.selectbox = sel; st.radio = lambda l, o, **k: o[k.get("index", 0)]
st.multiselect = lambda l, o, default=None, **k: default or []
st.text_input = lambda l, v="", **k: v
st.columns = lambda n, **k: [Any() for _ in range(n if isinstance(n, int) else len(n))]
st.tabs = lambda t: [Any() for _ in t]
st.chat_input = lambda *a, **k: QUESTION
sys.modules["streamlit"] = st
def __getattr__(n): return Any()
for name in ("set_page_config title markdown caption info warning error success subheader dataframe line_chart bar_chart image json code metric "
             "divider download_button sidebar chat_message expander write").split():
    setattr(st, name, Any())
ok = True
only = os.getenv("ONLY")
for f in [ROOT / "app/dashboard.py"] + sorted((ROOT / "app/pages").glob("*.py")):
    if only and only not in f.name: continue
    try:
        runpy.run_path(str(f), run_name="__main__"); print("OK  ", f.name)
    except Exception as e:
        ok = False; import traceback; print("FAIL", f.name, repr(e)); traceback.print_exc()
sys.exit(0 if ok else 1)
