from __future__ import annotations

import html

import altair as alt
import pandas as pd
import streamlit as st


_CHANGE_TYPE_ORDER = ["New", "Updated", "Deleted"]
_CHANGE_TYPE_COLOURS = ["#0e7490", "#b45309", "#b91c1c"]


def _point_selection(field: str, name: str) -> alt.Parameter:
    return alt.selection_point(fields=[field], name=name, on="click", clear="dblclick", empty=True)


def summarise_changes_by_date(df: pd.DataFrame) -> pd.DataFrame:
    pivot = (
        df.groupby(["snapshot_date", "change_type"])
        .size()
        .unstack(fill_value=0)
        .reset_index()
    )
    for col in ["new", "updated", "deleted"]:
        if col not in pivot.columns:
            pivot[col] = 0
    return pivot[["snapshot_date", "new", "updated", "deleted"]]


def _long_change_counts(df: pd.DataFrame, field: str, top_n: int | None = None) -> pd.DataFrame:
    subset = df.copy()
    subset[field] = subset[field].fillna("Unknown").astype(str)

    if top_n is not None:
        top_values = subset[field].value_counts().head(top_n).index.tolist()
        subset[field] = subset[field].where(subset[field].isin(top_values), other="Others")

    summary = (
        subset.groupby([field, "change_type"], dropna=False)
        .size()
        .reset_index(name="count")
    )
    summary["change_type"] = summary["change_type"].str.capitalize()
    return summary


def _stacked_change_bar(
    summary: pd.DataFrame,
    field: str,
    title: str,
    y_title: str,
    selection_name: str,
) -> alt.Chart:
    totals = (
        summary.groupby(field)["count"]
        .sum()
        .sort_values(ascending=False)
        .index.tolist()
    )
    height = max(320, min(len(totals) * 28, 760))
    selection = _point_selection(field, selection_name)
    colour_scale = alt.Scale(domain=_CHANGE_TYPE_ORDER, range=_CHANGE_TYPE_COLOURS)

    return (
        alt.Chart(summary)
        .mark_bar()
        .encode(
            x=alt.X("count:Q", title="Number of Change Events"),
            y=alt.Y(f"{field}:N", sort=totals, title=y_title),
            color=alt.Color("change_type:N", scale=colour_scale, sort=_CHANGE_TYPE_ORDER, title="Change Type"),
            opacity=alt.condition(selection, alt.value(1.0), alt.value(0.45)),
            tooltip=[
                alt.Tooltip(f"{field}:N", title=y_title),
                alt.Tooltip("change_type:N", title="Change"),
                alt.Tooltip("count:Q", title="Events"),
            ],
        )
        .properties(title=title, height=height)
        .add_params(selection)
        .interactive()
    )


def chart_changes_over_time(df: pd.DataFrame) -> alt.Chart:
    summary = summarise_changes_by_date(df)
    long = summary.melt(
        id_vars="snapshot_date",
        value_vars=["new", "updated", "deleted"],
        var_name="change_type",
        value_name="count",
    )
    long["change_type"] = long["change_type"].str.capitalize()
    long["snapshot_date"] = pd.to_datetime(long["snapshot_date"]).dt.strftime("%Y-%m-%d")

    return (
        alt.Chart(long)
        .mark_bar()
        .encode(
            x=alt.X(
                "snapshot_date:O",
                title="Date",
                axis=alt.Axis(labelAngle=-45),
            ),
            y=alt.Y("count:Q", title="Number of Change Events", stack="zero"),
            color=alt.Color(
                "change_type:N",
                scale=alt.Scale(domain=_CHANGE_TYPE_ORDER, range=_CHANGE_TYPE_COLOURS),
                sort=_CHANGE_TYPE_ORDER,
                title="Change Type",
            ),
            order=alt.Order("change_type:N", sort="ascending"),
            tooltip=[
                alt.Tooltip("snapshot_date:O", title="Date"),
                alt.Tooltip("change_type:N", title="Change"),
                alt.Tooltip("count:Q", title="Events"),
            ],
        )
        .properties(height=320)
        .interactive()
    )


def chart_changes_by_commodity(df: pd.DataFrame) -> alt.Chart:
    summary = _long_change_counts(df, "komoditas", top_n=20)
    return _stacked_change_bar(summary, "komoditas", "Changed Licenses by Commodity", "Commodity", "changes_commodity")


def chart_changes_by_license_type(df: pd.DataFrame) -> alt.Chart:
    summary = _long_change_counts(df, "jenis_izin")
    return _stacked_change_bar(summary, "jenis_izin", "Changed Licenses by License Type", "License Type", "changes_license")


def chart_changes_by_activity(df: pd.DataFrame) -> alt.Chart:
    summary = _long_change_counts(df, "kegiatan")
    return _stacked_change_bar(summary, "kegiatan", "Changed Licenses by Activity", "Activity", "changes_activity")


def chart_changes_by_province(df: pd.DataFrame) -> alt.Chart:
    summary = _long_change_counts(df, "nama_prov")
    return _stacked_change_bar(summary, "nama_prov", "Changed Licenses by Province", "Province", "changes_province")


def chart_changes_by_license_type_and_activity(df: pd.DataFrame) -> alt.Chart:
    combo = df.copy()
    combo["license_activity"] = (
        combo["jenis_izin"].fillna("Unknown").astype(str)
        + " | "
        + combo["kegiatan"].fillna("Unknown").astype(str)
    )
    summary = _long_change_counts(combo, "license_activity", top_n=20)
    return _stacked_change_bar(
        summary,
        "license_activity",
        "Changed Licenses by License Type and Activity",
        "License Type | Activity",
        "changes_license_activity",
    )


def chart_changes_by_province_and_commodity(df: pd.DataFrame) -> alt.Chart:
    combo = df.copy()
    combo["province_commodity"] = (
        combo["nama_prov"].fillna("Unknown").astype(str)
        + " | "
        + combo["komoditas"].fillna("Unknown").astype(str)
    )
    summary = _long_change_counts(combo, "province_commodity", top_n=20)
    return _stacked_change_bar(
        summary,
        "province_commodity",
        "Changed Licenses by Province and Commodity",
        "Province | Commodity",
        "changes_province_commodity",
    )


def _format_snapshot_date(value) -> str:
    if value is None or pd.isna(value):
        return "No snapshot date available"
    return html.escape(str(value))


def _fmt_bool(val) -> str:
    if pd.isna(val):
        return "—"
    return "Yes" if bool(val) else "No"


_EVENT_COL_LABELS = {
    "snapshot_date": "Date",
    "license_key": "License Key",
    "nama_usaha": "Company",
    "change_type": "Change",
    "jenis_izin": "License Type",
    "komoditas": "Commodity",
    "kegiatan": "Activity",
    "nama_prov": "Province",
    "nama_kab": "Regency",
    "pulau": "Island",
    "luas_sk": "Area (ha)",
    "tgl_berlaku_date": "Start Date",
    "tgl_akhir_date": "End Date",
    "attribute_changed": "Attribute Changed",
    "geometry_changed": "Boundary Changed",
}

_EVENT_COL_ORDER = [
    "snapshot_date",
    "license_key",
    "nama_usaha",
    "change_type",
    "jenis_izin",
    "komoditas",
    "kegiatan",
    "nama_prov",
    "nama_kab",
    "pulau",
    "luas_sk",
    "tgl_berlaku_date",
    "tgl_akhir_date",
    "attribute_changed",
    "geometry_changed",
]


def _prepare_change_table(df: pd.DataFrame) -> pd.DataFrame:
    cols = [col for col in _EVENT_COL_ORDER if col in df.columns]
    out = df[cols].copy()
    if "luas_sk" in out.columns:
        out["luas_sk"] = out["luas_sk"].round(2)
    if "attribute_changed" in out.columns:
        out["attribute_changed"] = out["attribute_changed"].apply(_fmt_bool)
    if "geometry_changed" in out.columns:
        out["geometry_changed"] = out["geometry_changed"].apply(_fmt_bool)
    if "change_type" in out.columns:
        out["change_type"] = out["change_type"].str.capitalize()
    return out.rename(columns=_EVENT_COL_LABELS)


def render(df_changes: pd.DataFrame) -> None:
    if df_changes.empty:
        st.info("No change data available yet. Changes appear after at least 2 pipeline runs.")
        return

    latest_date = df_changes["snapshot_date"].max()
    latest = df_changes[df_changes["snapshot_date"] == latest_date]

    st.caption(f"Snapshot date: {_format_snapshot_date(latest_date)}")
    st.caption(f"Events in latest snapshot: {len(latest):,}")

    st.markdown("#### Most recent change set")
    st.caption("Summary counts for the newest observed snapshot.")

    col1, col2, col3 = st.columns(3)
    col1.metric("New permits", int((latest["change_type"] == "new").sum()))
    col2.metric("Updated permits", int((latest["change_type"] == "updated").sum()))
    col3.metric("Deleted permits", int((latest["change_type"] == "deleted").sum()))

    st.markdown("#### Change activity over time")
    st.caption("Permit additions, updates, and removals across all recorded snapshots.")
    st.altair_chart(chart_changes_over_time(df_changes), width="stretch")

    st.markdown("#### Change breakdowns")

    _ALL_DATES = "All dates"
    snapshot_dates = sorted(
        df_changes["snapshot_date"].dropna().unique().tolist(), reverse=True
    )
    date_options = [_ALL_DATES] + [str(d)[:10] for d in snapshot_dates]
    selected_date = st.selectbox(
        "Snapshot date",
        options=date_options,
        index=0,
        help="Filter the breakdown charts to a specific snapshot, or view all changes combined.",
        key="changes_breakdown_date",
    )

    if selected_date == _ALL_DATES:
        df_breakdown = df_changes
        st.caption("Showing breakdowns across **all recorded snapshots**.")
    else:
        df_breakdown = df_changes[
            df_changes["snapshot_date"].astype(str).str[:10] == selected_date
        ]
        st.caption(f"Showing breakdowns for snapshot **{selected_date}** ({len(df_breakdown):,} events).")

    col4, col5 = st.columns(2)
    col4.altair_chart(chart_changes_by_commodity(df_breakdown), width="stretch")
    col5.altair_chart(chart_changes_by_license_type(df_breakdown), width="stretch")

    col6, col7 = st.columns(2)
    col6.altair_chart(chart_changes_by_activity(df_breakdown), width="stretch")
    col7.altair_chart(chart_changes_by_province(df_breakdown), width="stretch")

    col8, col9 = st.columns(2)
    col8.altair_chart(chart_changes_by_license_type_and_activity(df_breakdown), width="stretch")
    col9.altair_chart(chart_changes_by_province_and_commodity(df_breakdown), width="stretch")

    st.markdown("#### Change event log")
    st.caption("Search the change history across company names, license keys, locations, and permit attributes.")

    table_df = _prepare_change_table(df_changes)
    search = st.text_input(
        "Search the change log",
        placeholder="Company, license key, province, commodity, or activity",
    )
    display_df = table_df.copy()
    if search:
        mask = display_df.apply(
            lambda col: col.astype(str).str.contains(search, case=False, na=False)
        ).any(axis=1)
        display_df = display_df[mask]

    st.dataframe(display_df, width="stretch", hide_index=True)
