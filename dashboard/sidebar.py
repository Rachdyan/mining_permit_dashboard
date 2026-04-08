from __future__ import annotations

import pandas as pd
import streamlit as st


_FILTER_KEYS = [
    "f_company",
    "f_provinsi", "f_komoditas", "f_status",
    "f_jenis_izin", "f_kegiatan",
    "f_luas", "f_berlaku_years", "f_akhir_years",
]


def render_filters(df: pd.DataFrame) -> dict:
    """Render sidebar filter widgets and return selected values."""
    st.sidebar.header("Filters")
    st.sidebar.caption(
        "Refine the current permit view by company, location, commodity, license type, activity, and timing."
    )

    def _reset_all_filters():
        for key in _FILTER_KEYS:
            st.session_state.pop(key, None)

    st.sidebar.button(
        "Reset all filters",
        key="sidebar_reset",
        on_click=_reset_all_filters,
        width="stretch",
        type="secondary",
    )

    provinsi_options = sorted(df["nama_prov"].dropna().unique().tolist())
    komoditas_options = sorted(df["komoditas"].dropna().unique().tolist())
    jenis_izin_options = sorted(df["jenis_izin"].dropna().unique().tolist())
    kegiatan_options = sorted(df["kegiatan"].dropna().unique().tolist())

    # ── Always-visible: primary location and status filters ──────
    sel_provinsi = st.sidebar.multiselect(
        "Province (Provinsi)", provinsi_options, key="f_provinsi"
    )
    sel_komoditas = st.sidebar.multiselect(
        "Commodity (Komoditas)", komoditas_options, key="f_komoditas"
    )
    sel_status = st.sidebar.radio(
        "Permit Status",
        options=["All", "Active only", "Inactive only"],
        index=0,
        key="f_status",
    )

    # ── Company filter — options cascade from province/commodity only ──
    # Status is intentionally excluded from cascade: filtering by status can
    # silently drop selected companies between reruns (e.g. a company with
    # only inactive permits disappears when "Active only" is chosen).
    # The label is kept static to avoid Streamlit resetting the widget on
    # every rerun when the label string changes.
    _df_cascade = df
    if sel_provinsi:
        _df_cascade = _df_cascade[_df_cascade["nama_prov"].isin(sel_provinsi)]
    if sel_komoditas:
        _df_cascade = _df_cascade[_df_cascade["komoditas"].isin(sel_komoditas)]
    company_options = sorted(_df_cascade["nama_usaha"].dropna().unique().tolist())
    sel_company = st.sidebar.multiselect(
        "Company (Nama Usaha)",
        company_options,
        placeholder="Type to search companies…",
        key="f_company",
    )
    _company_active = len(sel_company)
    if _company_active:
        st.sidebar.caption(f"{_company_active} compan{'y' if _company_active == 1 else 'ies'} selected")

    st.sidebar.divider()

    # ── Progressive disclosure: permit type attributes ────────────
    _permit_type_active = len(st.session_state.get("f_jenis_izin") or []) + len(
        st.session_state.get("f_kegiatan") or []
    )
    _permit_type_label = f"Permit type ({_permit_type_active})" if _permit_type_active else "Permit type"
    with st.sidebar.expander(_permit_type_label, expanded=bool(_permit_type_active)):
        sel_jenis_izin = st.multiselect(
            "License Type (Jenis Izin)", jenis_izin_options, key="f_jenis_izin"
        )
        sel_kegiatan = st.multiselect("Activity (Kegiatan)", kegiatan_options, key="f_kegiatan")

    # ── Progressive disclosure: area and timing ───────────────────
    luas_min_data = max(float(df["luas_sk"].min(skipna=True)), 0.0)
    luas_max_data = float(df["luas_sk"].max(skipna=True))

    berlaku_years = (
        df["tgl_berlaku_date"]
        .dropna()
        .apply(lambda d: d.year if hasattr(d, "year") else pd.to_datetime(d).year)
    )
    by_min = int(berlaku_years.min()) if len(berlaku_years) else 1990
    by_max = int(berlaku_years.max()) if len(berlaku_years) else 2030

    akhir_years = (
        df["tgl_akhir_date"]
        .dropna()
        .apply(lambda d: d.year if hasattr(d, "year") else pd.to_datetime(d).year)
    )
    ay_min = int(akhir_years.min()) if len(akhir_years) else 2000
    ay_max = int(akhir_years.max()) if len(akhir_years) else 2060

    _luas_default = (0.0, round(luas_max_data, 0))
    _berlaku_default = (by_min, by_max)
    _akhir_default = (ay_min, ay_max)
    _area_timing_active = sum([
        (st.session_state.get("f_luas") or _luas_default) != _luas_default,
        (st.session_state.get("f_berlaku_years") or _berlaku_default) != _berlaku_default,
        (st.session_state.get("f_akhir_years") or _akhir_default) != _akhir_default,
    ])
    _area_timing_label = f"Area & timing ({_area_timing_active})" if _area_timing_active else "Area & timing"
    with st.sidebar.expander(_area_timing_label, expanded=bool(_area_timing_active)):
        sel_luas = st.slider(
            "Area Size (ha)",
            min_value=0.0,
            max_value=round(luas_max_data, 0),
            value=(0.0, round(luas_max_data, 0)),
            step=1.0,
            format="%.0f ha",
            key="f_luas",
        )
        sel_berlaku_years = st.slider(
            "Permit Start Year",
            min_value=by_min,
            max_value=by_max,
            value=(by_min, by_max),
            step=1,
            key="f_berlaku_years",
        )
        sel_akhir_years = st.slider(
            "Permit End Year",
            min_value=ay_min,
            max_value=ay_max,
            value=(ay_min, ay_max),
            step=1,
            key="f_akhir_years",
        )

    st.sidebar.divider()
    st.sidebar.markdown("#### Utilities")
    st.sidebar.caption("Administrative actions for this session.")

    return {
        "company": sel_company,
        "provinsi": sel_provinsi,
        "komoditas": sel_komoditas,
        "jenis_izin": sel_jenis_izin,
        "kegiatan": sel_kegiatan,
        "status": sel_status,
        "luas_range": sel_luas,
        "berlaku_year_range": sel_berlaku_years,
        "akhir_year_range": sel_akhir_years,
    }


def _to_year(val) -> int | None:
    if val is None or (isinstance(val, float)):
        return None
    if hasattr(val, "year"):
        return val.year
    try:
        return pd.to_datetime(val).year
    except Exception:
        return None


def apply_filters(
    df: pd.DataFrame,
    provinsi: list[str],
    komoditas: list[str],
    jenis_izin: list[str],
    kegiatan: list[str],
    status: str = "All",
    luas_range: tuple[float, float] | None = None,
    berlaku_year_range: tuple[int, int] | None = None,
    akhir_year_range: tuple[int, int] | None = None,
    company: list[str] | None = None,
) -> pd.DataFrame:
    mask = pd.Series(True, index=df.index)

    if company and "nama_usaha" in df.columns:
        mask &= df["nama_usaha"].isin(company)

    if provinsi:
        mask &= df["nama_prov"].isin(provinsi) | df["nama_prov"].isna()
    if komoditas:
        mask &= df["komoditas"].isin(komoditas) | df["komoditas"].isna()
    if jenis_izin:
        mask &= df["jenis_izin"].isin(jenis_izin) | df["jenis_izin"].isna()
    if kegiatan:
        mask &= df["kegiatan"].isin(kegiatan) | df["kegiatan"].isna()
    if status == "Active only" and "is_active" in df.columns:
        mask &= df["is_active"] == True
    elif status == "Inactive only" and "is_active" in df.columns:
        mask &= df["is_active"] != True

    if luas_range is not None:
        lo, hi = luas_range
        luas = df["luas_sk"].fillna(0.0)
        mask &= (luas >= lo) & (luas <= hi)

    if berlaku_year_range is not None and "tgl_berlaku_date" in df.columns:
        lo, hi = berlaku_year_range
        years = df["tgl_berlaku_date"].apply(_to_year)
        # rows with null tgl_berlaku are kept (not excluded by this filter)
        mask &= years.isna() | ((years >= lo) & (years <= hi))

    if akhir_year_range is not None and "tgl_akhir_date" in df.columns:
        lo, hi = akhir_year_range
        years = df["tgl_akhir_date"].apply(_to_year)
        # rows with null tgl_akhir are kept (not excluded by this filter)
        mask &= years.isna() | ((years >= lo) & (years <= hi))

    return df[mask].reset_index(drop=True)
