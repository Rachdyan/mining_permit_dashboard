from __future__ import annotations

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st


def _point_selection(field: str, name: str) -> alt.Parameter:
    return alt.selection_point(fields=[field], name=name, on="click", clear="dblclick", empty=True)


def _bar_chart(
    data: pd.DataFrame,
    y_field: str,
    title: str,
    color: str,
    y_title: str,
    height: int = 420,
) -> alt.Chart:
    selection = _point_selection(y_field, f"{y_field}_select")
    return (
        alt.Chart(data)
        .mark_bar()
        .encode(
            x=alt.X("count:Q", title="Number of Permits"),
            y=alt.Y(f"{y_field}:N", sort="-x", title=y_title),
            color=alt.condition(selection, alt.value(color), alt.value("#d9d9d9")),
            opacity=alt.condition(selection, alt.value(1.0), alt.value(0.45)),
            tooltip=[alt.Tooltip(f"{y_field}:N", title=y_title), alt.Tooltip("count:Q", title="Permits")],
        )
        .properties(title=title, height=height)
        .add_params(selection)
        .interactive()
    )


def chart_by_commodity(df: pd.DataFrame) -> alt.Chart:
    counts = df["komoditas"].value_counts().rename_axis("komoditas").reset_index(name="count")
    total = len(counts)
    top_n = 20
    counts = counts.head(top_n)
    title = f"Permits by Commodity (Top {top_n} of {total})" if total > top_n else "Permits by Commodity"
    # 28px per bar so labels are never cramped; cap at 700
    height = max(320, min(len(counts) * 28, 700))
    return _bar_chart(
        counts,
        y_field="komoditas",
        title=title,
        color="#0e7490",
        y_title="Commodity",
        height=height,
    )


def chart_by_license_type(df: pd.DataFrame) -> alt.Chart:
    counts = df["jenis_izin"].value_counts().rename_axis("jenis_izin").reset_index(name="count")
    return _bar_chart(
        counts,
        y_field="jenis_izin",
        title="Permits by License Type",
        color="#155e75",
        y_title="License Type",
    )


def chart_by_activity(df: pd.DataFrame) -> alt.Chart:
    counts = df["kegiatan"].value_counts().rename_axis("kegiatan").reset_index(name="count")
    return _bar_chart(
        counts,
        y_field="kegiatan",
        title="Permits by Activity",
        color="#b45309",
        y_title="Activity",
    )


def chart_by_province(df: pd.DataFrame) -> alt.Chart:
    counts = df["nama_prov"].value_counts().rename_axis("nama_prov").reset_index(name="count")
    height = max(320, min(len(counts) * 32, 900))
    return _bar_chart(
        counts,
        y_field="nama_prov",
        title="Permits by Province",
        color="#64748b",
        y_title="Province",
        height=height,
    )


def chart_by_area(df: pd.DataFrame) -> alt.Chart:
    area = df["luas_sk"].dropna()
    area = area[area > 0]
    if area.empty:
        return (
            alt.Chart(pd.DataFrame({"message": ["No positive area data available"]}))
            .mark_text(size=16)
            .encode(text="message:N")
            .properties(title="Permit Size Distribution (Area in ha, log scale)", height=420)
        )

    area_df = pd.DataFrame({"luas_sk": area})
    min_area = float(area_df["luas_sk"].min())
    max_area = float(area_df["luas_sk"].max())

    if min_area == max_area:
        bins = np.array([min_area, min_area * 1.1])
    else:
        bins = np.geomspace(min_area, max_area, num=31)

    area_df["bin"] = pd.cut(area_df["luas_sk"], bins=bins, include_lowest=True, duplicates="drop")
    hist = (
        area_df.dropna(subset=["bin"])
        .groupby("bin", observed=False)
        .size()
        .reset_index(name="count")
    )
    hist["bin_start"] = hist["bin"].apply(lambda interval: float(interval.left))
    hist["bin_end"] = hist["bin"].apply(lambda interval: float(interval.right))
    hist["label"] = hist["bin"].apply(lambda interval: f"{interval.left:,.2f} - {interval.right:,.2f}")

    return (
        alt.Chart(hist)
        .mark_bar(color="#475569")
        .encode(
            x=alt.X("bin_start:Q", scale=alt.Scale(type="log"), title="Area (ha)"),
            x2="bin_end:Q",
            y=alt.Y("count:Q", title="Number of Permits"),
            tooltip=[
                alt.Tooltip("label:N", title="Area Range"),
                alt.Tooltip("count:Q", title="Permits"),
            ],
        )
        .properties(title="Permit Size Distribution (Area in ha, log scale)", height=420)
        .interactive()
    )


def chart_by_expiry_year(df: pd.DataFrame) -> alt.Chart:
    expiry_source = "tgl_akhir_date" if "tgl_akhir_date" in df.columns else "tgl_akhir"
    expiry = pd.to_datetime(df[expiry_source], errors="coerce")
    by_year = expiry.dt.year.dropna().astype(int).value_counts().sort_index().reset_index()
    by_year.columns = ["year", "count"]
    by_year["year"] = by_year["year"].astype(str)
    return (
        alt.Chart(by_year)
        .mark_bar(color="#b45309")
        .encode(
            x=alt.X("year:N", title="Expiry Year", sort=None),
            y=alt.Y("count:Q", title="Number of Permits"),
            tooltip=[alt.Tooltip("year:N", title="Expiry Year"), alt.Tooltip("count:Q", title="Permits")],
        )
        .properties(title="Permits Expiring by Year", height=420)
        .interactive()
    )


def chart_by_start_year(df: pd.DataFrame) -> alt.Chart:
    start_source = "tgl_berlaku_date" if "tgl_berlaku_date" in df.columns else "tgl_berlaku"
    start = pd.to_datetime(df[start_source], errors="coerce")
    by_year = start.dt.year.dropna().astype(int).value_counts().sort_index().reset_index()
    by_year.columns = ["year", "count"]
    by_year["year"] = by_year["year"].astype(str)
    return (
        alt.Chart(by_year)
        .mark_bar(color="#0e7490")
        .encode(
            x=alt.X("year:N", title="Start Year", sort=None),
            y=alt.Y("count:Q", title="Number of Permits"),
            tooltip=[alt.Tooltip("year:N", title="Start Year"), alt.Tooltip("count:Q", title="Permits")],
        )
        .properties(title="Permits by Start Year", height=420)
        .interactive()
    )


def chart_by_province_and_commodity(df: pd.DataFrame) -> alt.Chart:
    top_n = 10
    top_commodities = df["komoditas"].value_counts().head(top_n).index.tolist()
    labeled = df.copy()
    labeled["komoditas"] = labeled["komoditas"].where(
        labeled["komoditas"].isin(top_commodities), other="Others"
    )
    summary = (
        labeled.groupby(["nama_prov", "komoditas"])
        .size()
        .reset_index(name="count")
    )
    provinces = (
        summary.groupby("nama_prov")["count"].sum()
        .sort_values(ascending=False)
        .index.tolist()
    )
    # Ordered domain: top commodities by frequency, "Others" always last
    domain = top_commodities + (["Others"] if "Others" in summary["komoditas"].values else [])
    # Teal → slate arc (8 steps) + neutral slate for Others
    # Anchored to dashboard palette: teal-900 → teal-800 → mid → amber-600
    _palette = [
        "#155e75",  # teal-900
        "#0e7490",  # teal-800
        "#0891b2",  # cyan-600
        "#0284c7",  # sky-600
        "#2563eb",  # blue-600
        "#7c3aed",  # violet-600
        "#c2410c",  # orange-700
        "#b45309",  # amber-600
        "#059669",  # emerald-600
        "#ef4444",  # red-500
        "#94a3b8",  # slate-400 — Others
    ]
    colour_range = _palette[: len(domain) - 1] + (["#94a3b8"] if "Others" in domain else [])
    height = max(320, min(len(provinces) * 32, 900))
    return (
        alt.Chart(summary)
        .mark_bar()
        .encode(
            x=alt.X("count:Q", title="Number of Permits"),
            y=alt.Y("nama_prov:N", sort=provinces, title="Province"),
            color=alt.Color(
                "komoditas:N",
                title="Commodity",
                scale=alt.Scale(domain=domain, range=colour_range),
                sort=domain,
            ),
            order=alt.Order("komoditas:N", sort="ascending"),
            tooltip=[
                alt.Tooltip("nama_prov:N", title="Province"),
                alt.Tooltip("komoditas:N", title="Commodity"),
                alt.Tooltip("count:Q", title="Permits"),
            ],
        )
        .properties(
            title=f"Permits by Province and Commodity (Top {top_n} + Others)",
            height=height,
        )
    )


_ACTIVITY_COLOURS: dict[str, str] = {
    "eksplorasi": "#0e7490",
    "operasi produksi": "#b45309",
}


def chart_by_license_type_and_activity(df: pd.DataFrame) -> alt.Chart:
    summary = (
        df.groupby(["jenis_izin", "kegiatan"], dropna=True)
        .size()
        .reset_index(name="count")
    )
    # Build domain + range from actual data so hardcoded strings never silently mismatch
    activities = sorted(summary["kegiatan"].dropna().unique().tolist())
    colour_range = [_ACTIVITY_COLOURS.get(a.lower(), "#64748b") for a in activities]

    selection = _point_selection("jenis_izin", "jenis_izin_activity_select")
    return (
        alt.Chart(summary)
        .mark_bar()
        .encode(
            x=alt.X("count:Q", title="Number of Permits"),
            y=alt.Y("jenis_izin:N", sort="-x", title="License Type"),
            color=alt.Color(
                "kegiatan:N",
                title="Activity",
                scale=alt.Scale(domain=activities, range=colour_range),
            ),
            opacity=alt.condition(selection, alt.value(1.0), alt.value(0.45)),
            tooltip=[
                alt.Tooltip("jenis_izin:N", title="License Type"),
                alt.Tooltip("kegiatan:N", title="Activity"),
                alt.Tooltip("count:Q", title="Permits"),
            ],
        )
        .properties(title="Permits by License Type and Activity", height=420)
        .add_params(selection)
        .interactive()
    )


def chart_active_by_license_type(df: pd.DataFrame) -> alt.Chart | None:
    if "is_active" not in df.columns:
        return None
    summary = (
        df.assign(status=df["is_active"].map({True: "Active", False: "Inactive"}))
        .groupby(["jenis_izin", "status"])
        .size()
        .reset_index(name="count")
    )
    if summary.empty:
        return None
    return (
        alt.Chart(summary)
        .mark_bar()
        .encode(
            x=alt.X("count:Q", title="Number of Permits", stack="normalize",
                    axis=alt.Axis(format="%")),
            y=alt.Y("jenis_izin:N", sort="-x", title="License Type"),
            color=alt.Color(
                "status:N",
                title="Status",
                scale=alt.Scale(domain=["Active", "Inactive"], range=["#0e7490", "#d9d9d9"]),
            ),
            tooltip=[
                alt.Tooltip("jenis_izin:N", title="License Type"),
                alt.Tooltip("status:N", title="Status"),
                alt.Tooltip("count:Q", title="Permits"),
            ],
        )
        .properties(title="Active vs Inactive by License Type (% share)", height=320)
    )


def chart_active_by_commodity(df: pd.DataFrame) -> alt.Chart | None:
    if "is_active" not in df.columns:
        return None
    top_n = 20
    top_commodities = df["komoditas"].value_counts().head(top_n).index
    sub = df[df["komoditas"].isin(top_commodities)]
    summary = (
        sub.assign(status=sub["is_active"].map({True: "Active", False: "Inactive"}))
        .groupby(["komoditas", "status"])
        .size()
        .reset_index(name="count")
    )
    if summary.empty:
        return None
    n_commodities = summary["komoditas"].nunique()
    height = max(320, min(n_commodities * 40, 800))
    return (
        alt.Chart(summary)
        .mark_bar()
        .encode(
            x=alt.X("count:Q", title="Number of Permits", stack="normalize",
                    axis=alt.Axis(format="%")),
            y=alt.Y("komoditas:N", sort="-x", title="Commodity"),
            color=alt.Color(
                "status:N",
                title="Status",
                scale=alt.Scale(domain=["Active", "Inactive"], range=["#0e7490", "#d9d9d9"]),
            ),
            tooltip=[
                alt.Tooltip("komoditas:N", title="Commodity"),
                alt.Tooltip("status:N", title="Status"),
                alt.Tooltip("count:Q", title="Permits"),
            ],
        )
        .properties(title=f"Active vs Inactive by Commodity — Top {top_n} (% share)", height=height)
    )


def chart_cnc_status(df: pd.DataFrame) -> alt.Chart | None:
    if "cnc" not in df.columns:
        return None
    counts = df["cnc"].fillna("Unknown").astype(str).value_counts().reset_index()
    counts.columns = ["cnc", "count"]
    if len(counts) <= 1:
        return None
    height = max(160, min(len(counts) * 80, 800))
    return (
        alt.Chart(counts)
        .mark_bar(color="#475569")
        .encode(
            x=alt.X("count:Q", title="Number of Permits"),
            y=alt.Y("cnc:N", sort="-x", title="CnC Status"),
            tooltip=[
                alt.Tooltip("cnc:N", title="CnC Status"),
                alt.Tooltip("count:Q", title="Permits"),
            ],
        )
        .properties(title="Permits by CnC Status", height=height)
    )


def chart_median_area_by_commodity(df: pd.DataFrame) -> alt.Chart:
    area = df[["komoditas", "luas_sk"]].dropna()
    area = area[area["luas_sk"] > 0]
    if area.empty:
        return (
            alt.Chart(pd.DataFrame({"message": ["No area data available"]}))
            .mark_text(size=16)
            .encode(text="message:N")
            .properties(title="Median Permit Area by Commodity (ha)", height=320)
        )
    summary = (
        area.groupby("komoditas")["luas_sk"]
        .median()
        .reset_index(name="median_area")
        .sort_values("median_area", ascending=False)
        .head(20)
    )
    height = max(320, min(len(summary) * 40, 800))
    return (
        alt.Chart(summary)
        .mark_bar(color="#b45309")
        .encode(
            x=alt.X("median_area:Q", title="Median Area (ha)"),
            y=alt.Y("komoditas:N", sort="-x", title="Commodity"),
            tooltip=[
                alt.Tooltip("komoditas:N", title="Commodity"),
                alt.Tooltip("median_area:Q", title="Median Area (ha)", format=",.0f"),
            ],
        )
        .properties(title="Median Permit Area by Commodity (ha)", height=height)
    )


def chart_permit_duration(df: pd.DataFrame) -> alt.Chart:
    start_col = "tgl_berlaku_date" if "tgl_berlaku_date" in df.columns else "tgl_berlaku"
    end_col = "tgl_akhir_date" if "tgl_akhir_date" in df.columns else "tgl_akhir"
    start = pd.to_datetime(df[start_col], errors="coerce")
    end = pd.to_datetime(df[end_col], errors="coerce")
    duration_years = ((end - start).dt.days / 365.25).dropna()
    duration_years = duration_years[(duration_years > 0) & (duration_years <= 50)]
    if duration_years.empty:
        return (
            alt.Chart(pd.DataFrame({"message": ["No duration data available"]}))
            .mark_text(size=16)
            .encode(text="message:N")
            .properties(title="Permit Duration Distribution", height=320)
        )
    max_years = int(duration_years.max()) + 1
    bins = np.arange(0, max_years + 1, 1)
    dur_df = pd.DataFrame({"years": duration_years})
    dur_df["bin"] = pd.cut(dur_df["years"], bins=bins, include_lowest=True)
    hist = (
        dur_df.dropna(subset=["bin"])
        .groupby("bin", observed=False)
        .size()
        .reset_index(name="count")
    )
    hist["bin_start"] = hist["bin"].apply(lambda i: float(i.left))
    hist["bin_end"] = hist["bin"].apply(lambda i: float(i.right))
    hist["label"] = hist["bin"].apply(lambda i: f"{i.left:.0f}–{i.right:.0f} yrs")
    return (
        alt.Chart(hist)
        .mark_bar(color="#64748b")
        .encode(
            x=alt.X("bin_start:Q", bin=False, title="Duration (years)"),
            x2="bin_end:Q",
            y=alt.Y("count:Q", title="Number of Permits"),
            tooltip=[
                alt.Tooltip("label:N", title="Duration Range"),
                alt.Tooltip("count:Q", title="Permits"),
            ],
        )
        .properties(title="Permit Duration Distribution (years)", height=320)
    )


def render(df: pd.DataFrame) -> None:
    if df.empty:
        st.warning(
            "No permits match the current filters. "
            "Try removing a province, commodity, or license type restriction from the sidebar."
        )
        return

    st.markdown("#### Licensing structure")
    st.caption("Commodity, license type, activity, and provincial concentration. Click a bar to highlight · Double-click to reset.")
    st.altair_chart(chart_by_commodity(df), width="stretch")
    st.altair_chart(chart_by_license_type(df), width="stretch")
    st.altair_chart(chart_by_activity(df), width="stretch")
    st.altair_chart(chart_by_license_type_and_activity(df), width="stretch")
    st.altair_chart(chart_by_province(df), width="stretch")
    st.altair_chart(chart_by_province_and_commodity(df), width="stretch")

    st.markdown("#### Status breakdown")
    st.caption("Share of active vs inactive permits across license types and commodities.")
    _active_license = chart_active_by_license_type(df)
    if _active_license:
        st.altair_chart(_active_license, width="stretch")
    _active_commodity = chart_active_by_commodity(df)
    if _active_commodity:
        st.altair_chart(_active_commodity, width="stretch")
    _cnc = chart_cnc_status(df)
    if _cnc:
        st.altair_chart(_cnc, width="stretch")

    st.markdown("#### Permit characteristics")
    st.caption("Typical concession size by mineral and the distribution of license terms.")
    st.altair_chart(chart_median_area_by_commodity(df), width="stretch")
    st.altair_chart(chart_permit_duration(df), width="stretch")

    st.markdown("#### Timing and scale")
    st.caption("Permit size distribution and issue/expiry year spread.")
    st.altair_chart(chart_by_area(df), width="stretch")
    col_start, col_expiry = st.columns(2)
    with col_start:
        st.altair_chart(chart_by_start_year(df), width="stretch")
    with col_expiry:
        st.altair_chart(chart_by_expiry_year(df), width="stretch")
