from __future__ import annotations

import pandas as pd
import streamlit as st

_PAGE_SIZE = 100

# Human-readable column labels for the current permits table
_CURRENT_LABELS: dict[str, str] = {
    "license_key": "License Key",
    "nama_usaha": "Company",
    "jenis_izin": "License Type",
    "kegiatan": "Activity",
    "komoditas": "Commodity",
    "nama_prov": "Province",
    "nama_kab": "Regency",
    "pulau": "Island",
    "luas_sk": "Area (ha)",
    "tgl_berlaku_date": "Start Date",
    "tgl_akhir_date": "End Date",
    "is_active": "Active",
    "badan_usaha": "Entity Type",
    "cnc": "CnC Status",
    "sk_iup": "Decree No.",
}

# Preferred column order (missing columns are silently skipped)
_CURRENT_COL_ORDER = [
    "license_key", "nama_usaha", "jenis_izin", "kegiatan", "komoditas",
    "nama_prov", "nama_kab", "pulau", "luas_sk",
    "tgl_berlaku_date", "tgl_akhir_date", "is_active",
    "badan_usaha", "cnc", "sk_iup",
]

_CHANGES_LABELS: dict[str, str] = {
    "snapshot_date": "Date",
    "license_key": "License Key",
    "nama_usaha": "Company",
    "change_type": "Change",
    "attribute_changed": "Fields Changed",
    "geometry_changed": "Boundary Changed",
}

_CHANGES_COL_ORDER = [
    "snapshot_date", "license_key", "nama_usaha",
    "change_type", "attribute_changed", "geometry_changed",
]


def _paginate(df: pd.DataFrame, key: str) -> pd.DataFrame:
    total = len(df)
    n_pages = max(1, (total + _PAGE_SIZE - 1) // _PAGE_SIZE)
    # Clamp stale page number when the dataset shrinks after a filter change
    _cur = st.session_state.get(key, 1)
    if isinstance(_cur, (int, float)) and int(_cur) > n_pages:
        st.session_state[key] = 1
    col_info, col_nav = st.columns([3, 1])
    col_info.caption(f"{total:,} rows · {_PAGE_SIZE} per page · {n_pages} pages")
    page = col_nav.number_input(
        "Page",
        min_value=1,
        max_value=n_pages,
        step=1,
        key=key,
        label_visibility="collapsed",
    )
    start = (page - 1) * _PAGE_SIZE
    return df.iloc[start: start + _PAGE_SIZE]


def _prep_current(df: pd.DataFrame) -> pd.DataFrame:
    cols = [c for c in _CURRENT_COL_ORDER if c in df.columns]
    out = df[cols].copy()
    if "is_active" in out.columns:
        out["is_active"] = out["is_active"].map({True: "Yes", False: "No"})
    if "luas_sk" in out.columns:
        out["luas_sk"] = out["luas_sk"].round(2)
    return out.rename(columns=_CURRENT_LABELS)


def _prep_changes(df: pd.DataFrame) -> pd.DataFrame:
    cols = [c for c in _CHANGES_COL_ORDER if c in df.columns]
    return df[cols].rename(columns=_CHANGES_LABELS)


def render(df_current: pd.DataFrame, df_changes: pd.DataFrame) -> None:
    # Narrow changes to companies present in the filtered permit set
    if "nama_usaha" in df_current.columns and "nama_usaha" in df_changes.columns:
        _active_cos = set(df_current["nama_usaha"].dropna().unique())
        df_changes = df_changes[df_changes["nama_usaha"].isin(_active_cos)]

    tab_permits, tab_changes = st.tabs(["Current permits", "Change log"])

    with tab_permits:
        st.caption(
            f"Full permit register — {len(df_current):,} records after active filters."
        )
        search = st.text_input(
            "Search",
            placeholder="License key, province, or any other field…",
            key="dt_current_search",
        )
        display = _prep_current(df_current)
        if search:
            mask = display.apply(
                lambda col: col.astype(str).str.contains(search, case=False, na=False)
            ).any(axis=1)
            display = display[mask]
        if display.empty:
            st.info("No permits match the current filters.")
        else:
            page_df = _paginate(display, key="dt_current_page")
            st.dataframe(page_df, width="stretch", hide_index=True, height=800)

    with tab_changes:
        st.caption(
            f"Change events for currently filtered permits — {len(df_changes):,} records."
        )
        search_c = st.text_input(
            "Search",
            placeholder="License key, change type…",
            key="dt_changes_search",
        )
        display_c = _prep_changes(df_changes)
        if search_c:
            mask_c = display_c.apply(
                lambda col: col.astype(str).str.contains(search_c, case=False, na=False)
            ).any(axis=1)
            display_c = display_c[mask_c]
        if display_c.empty:
            st.info("No change events match the current filters.")
        else:
            page_c = _paginate(display_c, key="dt_changes_page")
            st.dataframe(page_c, width="stretch", hide_index=True, height=800)
