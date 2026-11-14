"""Shared Streamlit helpers (path setup, cached loaders, sidebar status)."""
from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import json
import pandas as pd
import streamlit as st
from src.database import db
from src.llm.llm_client import LLMClient
from src.utils.config import PROCESSED, REPORTS, SNAPSHOT_DATE

NETFLIX_RED = "#E50914"


def setup(title: str, icon: str = "🎬"):
    st.set_page_config(page_title=f"{title} · Netflix CI", page_icon=icon, layout="wide")
    client = get_client()
    with st.sidebar:
        st.markdown("### 🎬 Netflix Customer Intelligence")
        st.caption(f"Data snapshot: **{SNAPSHOT_DATE}**")
        st.caption(f"DB: `{'SQLite (local)' if db.IS_SQLITE else 'PostgreSQL'}`")
        st.caption(f"LLM: `{client.label}`")
        if not client.is_live:
            st.info("No LLM key set → the copilot runs in **offline template mode** (still fully functional for built-in question types). "
                    "Set `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` for free-form questions.")
    st.title(f"{icon} {title}")
    return client


@st.cache_resource
def get_client() -> LLMClient:
    return LLMClient()


@st.cache_data(show_spinner=False)
def sql(query: str) -> pd.DataFrame:
    return db.read_df(query)


@st.cache_data(show_spinner=False)
def features() -> pd.DataFrame:
    return pd.read_csv(PROCESSED / "customer_features.csv")


@st.cache_data(show_spinner=False)
def scores() -> pd.DataFrame:
    s = pd.read_csv(PROCESSED / "churn_scores.csv")
    seg = pd.read_csv(PROCESSED / "customer_segments.csv")[["customer_id", "segment_name"]]
    clv = pd.read_csv(PROCESSED / "clv_predictions.csv")
    return features().merge(s, on="customer_id").merge(seg, on="customer_id").merge(clv, on="customer_id")


@st.cache_data(show_spinner=False)
def metrics(name: str) -> dict:
    return json.loads((REPORTS / name).read_text())
