from __future__ import annotations

import html
from pathlib import Path

import streamlit as st

PAGE_ORDER = ["Overview", "Analytics", "Map", "Changes", "Data"]

PAGE_META = {
    "Overview": {
        "title": "Overview",
        "eyebrow": "Snapshot",
        "dek": "Current permit totals, area, and recent pipeline status.",
    },
    "Analytics": {
        "title": "Analytics",
        "eyebrow": "Patterns",
        "dek": "Compare permit distribution across commodities, license types, provinces, and time.",
    },
    "Map": {
        "title": "Map",
        "eyebrow": "Spatial",
        "dek": "Inspect permit geography and spatial coverage across the filtered dataset.",
    },
    "Changes": {
        "title": "Changes",
        "eyebrow": "Updates",
        "dek": "Review recently added, updated, and removed permits.",
    },
    "Data": {
        "title": "Data",
        "eyebrow": "Tables",
        "dek": "Browse and search the raw permit register and change event log.",
    },
}


def normalize_page(page: str | None) -> str:
    if page in PAGE_META:
        return page
    return "Overview"


def get_page_meta(page: str | None) -> dict:
    return dict(PAGE_META[normalize_page(page)])


def render_top_nav(active_page: str) -> str:
    # Read any button that was just pressed THIS rerun before rendering.
    # st.button keys are True for exactly one rerun after a click, so we can
    # resolve the new page here and render buttons with the correct type= in
    # the same pass — eliminating the double-click lag.
    for page_name in PAGE_ORDER:
        if st.session_state.get(f"top_nav_{page_name.lower()}"):
            st.session_state["top_nav"] = page_name
            break

    current_page = normalize_page(st.session_state.get("top_nav", active_page))

    st.markdown('<div class="top-nav-shell">', unsafe_allow_html=True)
    columns = st.columns(len(PAGE_ORDER))

    for column, page_name in zip(columns, PAGE_ORDER):
        button_type = "primary" if page_name == current_page else "secondary"
        column.button(
            page_name,
            key=f"top_nav_{page_name.lower()}",
            type=button_type,
            width="stretch",
        )

    st.markdown("</div>", unsafe_allow_html=True)
    return current_page


def render_page_intro(page: str, last_run: str | None = None) -> None:
    meta = get_page_meta(page)
    freshness = (
        f"Last pipeline run: {last_run}"
        if last_run
        else "Last pipeline run: not available"
    )

    st.markdown(
        f"""
        <section class="app-masthead">
            <span class="page-kicker">Indonesia Mining Permit Dashboard</span>
            <div style="display: grid; gap: 0.45rem;">
                <div style="display: grid; gap: 0.25rem;">
                    <span class="page-kicker">{html.escape(meta['eyebrow'])}</span>
                    <h1 class="app-title" style="font-size: clamp(1.6rem, 3vw, 2.25rem);">{html.escape(meta['title'])}</h1>
                    <p class="page-intro">{html.escape(meta['dek'])}</p>
                </div>
                <span class="data-caption">{html.escape(freshness)}</span>
            </div>
        </section>
        """,
        unsafe_allow_html=True,
    )


def inject_global_css() -> None:
    # Inject font via <link> — more reliable than @import inside a <style> block,
    # especially on VPS environments where CSS @import may be skipped.
    st.markdown(
        '<link rel="preconnect" href="https://fonts.googleapis.com">'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
        '<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">',
        unsafe_allow_html=True,
    )
    css_path = Path(__file__).parent / "static" / "css" / "dashboard.css"
    css = css_path.read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
