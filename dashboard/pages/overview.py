from __future__ import annotations

import html
from datetime import date, timedelta

import pandas as pd
import streamlit as st


def compute_kpis(df: pd.DataFrame) -> dict:
    active_permits = int(df["is_active"].sum()) if "is_active" in df.columns else len(df)
    total_area_ha = df["luas_sk"].sum()

    today = pd.Timestamp(date.today())
    cutoff = today + timedelta(days=90)

    if "tgl_akhir_date" in df.columns:
        expiry_dates = pd.to_datetime(df["tgl_akhir_date"], errors="coerce")
    else:
        expiry_dates = pd.to_datetime(df["tgl_akhir"], errors="coerce")
    expiring_soon = int(((expiry_dates >= today) & (expiry_dates <= cutoff)).sum())

    return {
        "total_permits": active_permits,
        "total_area_ha": round(total_area_ha, 2),
        "expiring_soon": expiring_soon,
    }


def _format_last_run(df_runs: pd.DataFrame) -> str | None:
    if df_runs.empty or "snapshot_date" not in df_runs.columns:
        return None

    last_run = df_runs["snapshot_date"].dropna().max()
    if pd.isna(last_run):
        return None
    return str(last_run)[:10]


def render(df_current: pd.DataFrame, df_runs: pd.DataFrame) -> None:
    kpis = compute_kpis(df_current)
    last_run = _format_last_run(df_runs)

    freshness_text = html.escape(last_run) if last_run else "No pipeline run data available yet."
    st.markdown(
        f'<p class="data-caption">Latest pipeline snapshot: {freshness_text}</p>',
        unsafe_allow_html=True,
    )

    col1, col2, col3 = st.columns([1.2, 1, 1])
    col1.metric("Active permits", f"{kpis['total_permits']:,}")
    col2.metric("Total licensed area (ha)", f"{kpis['total_area_ha']:,.0f}")
    col3.metric("Total permits", f"{len(df_current):,}")

    st.markdown(
        """
        <p class="page-kicker">Recent runs</p>
        <h3>Recent pipeline runs</h3>
        <p class="page-intro" style="margin-bottom: 0.75rem;">
            The ten latest pipeline runs and their processing status.
        </p>
        """,
        unsafe_allow_html=True,
    )

    if df_runs.empty:
        st.info("No pipeline run data available.")
        return

    if "snapshot_date" in df_runs.columns:
        df_runs = df_runs.copy()
        df_runs["snapshot_date"] = df_runs["snapshot_date"].astype(str).str[:10]

    run_columns = [
        col
        for col in ["snapshot_date", "status", "features_unique", "tiles_failed"]
        if col in df_runs.columns
    ]
    _run_labels = {
        "snapshot_date": "Date",
        "status": "Status",
        "features_unique": "Permits processed",
        "tiles_failed": "Tile errors",
    }
    st.dataframe(
        df_runs.head(10)[run_columns].rename(columns=_run_labels),
        width="stretch",
    )

    with st.expander("Glossary — permit types & terms"):
        st.markdown(
            """
            | Code | Full name | Description |
            |------|-----------|-------------|
            | **IUP** | Izin Usaha Pertambangan | Standard mining business license |
            | **WIUP** | Wilayah IUP | Designated area for IUP activities |
            | **IUPK** | IUP Khusus | Special mining license for state-priority minerals |
            | **WIUPK** | Wilayah IUPK | Designated area for IUPK activities |
            | **PKP2B** | Perjanjian Karya Pengusahaan Pertambangan Batubara | Coal mining work agreement (legacy) |
            | **KK** | Kontrak Karya | Work contract for precious/base metals (legacy) |
            | **IPR** | Izin Pertambangan Rakyat | Community/artisanal mining permit |
            | **Komoditas** | — | Mineral commodity (e.g. Batubara = coal, Nikel = nickel, Emas = gold) |
            | **Kegiatan** | — | Permit activity stage: Eksplorasi (exploration) or Operasi Produksi (production) |
            """
        )
