from __future__ import annotations

import pathlib
import html
import pandas as pd
import streamlit as st

from dashboard.data_loader import clear_data_caches, load_current, load_changes, load_runs
from dashboard.layout import inject_global_css, render_top_nav
from dashboard.sidebar import render_filters, apply_filters
from dashboard.pages import overview, map_view, analytics, changes, data_table

DB_PATH = str(pathlib.Path(__file__).parent / "data" / "momi.duckdb")

st.set_page_config(
    page_title="Indonesia Mining Permit Dashboard",
    page_icon=str(pathlib.Path(__file__).parent / "dashboard" / "static" / "favicon.svg"),
    layout="wide",
)

inject_global_css()

# Load data
df_current = load_current(DB_PATH)
df_changes = load_changes(DB_PATH)
df_runs = load_runs(DB_PATH)
if df_runs.empty or "snapshot_date" not in df_runs.columns:
    last_run = None
else:
    last_run_value = df_runs["snapshot_date"].dropna().max()
    last_run = None if pd.isna(last_run_value) else str(last_run_value)[:10]

st.markdown(
    f"""
    <section class="app-masthead">
        <div style="display: grid; gap: 0.45rem;">
            <div style="display: grid; gap: 0.25rem;">
                <h1 style="
                    margin: 0;
                    font-size: clamp(1.75rem, 3vw, 2.5rem);
                    line-height: 1.15;
                    color: #0f172a;
                ">Indonesia Mining Permit Dashboard</h1>
                <p style="
                    margin: 0;
                    max-width: 72ch;
                    color: #475569;
                    font-size: 1rem;
                ">An interactive dashboard for exploring Indonesian mining permit (IUP) data — permit status, spatial coverage, commodity distribution, and daily change history.</p>
            </div>
            <div style="
                display: inline-flex;
                align-items: center;
                gap: 0.4rem;
                padding: 0;
                background: transparent;
                color: #64748b;
                font-size: 0.82rem;
                font-weight: 600;
                width: fit-content;
            ">Last pipeline run: {html.escape(last_run) if last_run else "not available"}</div>
        </div>
    </section>
    """,
    unsafe_allow_html=True,
)
page = render_top_nav(st.session_state.get("top_nav", "Overview"))

filters = render_filters(df_current)
if st.sidebar.button("Clear data cache"):
    clear_data_caches()
    st.rerun()

df_filtered = apply_filters(df_current, **filters)

if page == "Overview":
    overview.render(df_filtered, df_runs)
elif page == "Analytics":
    analytics.render(df_filtered)
elif page == "Map":
    map_view.render(df_filtered)
elif page == "Changes":
    changes.render(df_changes)
elif page == "Data":
    data_table.render(df_filtered, df_changes)
