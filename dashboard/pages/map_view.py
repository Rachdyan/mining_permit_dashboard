from __future__ import annotations

import json

import folium
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from folium.plugins import Search
from pyproj import Transformer

# Reproject EPSG:3857 (Web Mercator) → EPSG:4326 (WGS84 lon/lat)
_to_wgs84 = Transformer.from_crs("EPSG:3857", "EPSG:4326", always_xy=True)


def _reproject_coords(coords) -> list:
    """Recursively reproject coordinate arrays from EPSG:3857 to WGS84."""
    if not coords:
        return coords
    if isinstance(coords[0], (int, float)):
        lon, lat = _to_wgs84.transform(coords[0], coords[1])
        return [lon, lat]
    return [_reproject_coords(c) for c in coords]


def _reproject_geometry(geom: dict) -> dict:
    return {**geom, "coordinates": _reproject_coords(geom["coordinates"])}

# Human-readable labels for the map legend
_LEGEND_LABELS: dict[str, str] = {
    "WIUP":  "WIUP – Area License",
    "IUP":   "IUP – Mining License",
    "IUPK":  "IUPK – Special License",
    "WIUPK": "WIUPK – Special Area",
    "PKP2B": "PKP2B – Coal Contract",
    "KK":    "KK – Work Contract",
    "IPR":   "IPR – Community Permit",
}

# Colour palette keyed by actual jenis_izin values from the DB
_COLOUR_MAP: dict[str, str] = {
    "WIUP":   "#0e7490",  # teal-800 (primary)
    "IUP":    "#b45309",  # amber-600 (accent)
    "IUPK":   "#0369a1",  # sky-700
    "WIUPK":  "#c2410c",  # orange-700
    "PKP2B":  "#065f46",  # green-800
    "KK":     "#7c2d12",  # brown-900
    "IPR":    "#4338ca",  # indigo-700
}
_DEFAULT_COLOUR = "#94a3b8"  # slate-400


def _permit_colour(jenis_izin: str | None) -> str:
    if not jenis_izin:
        return _DEFAULT_COLOUR
    return _COLOUR_MAP.get(jenis_izin.strip(), _DEFAULT_COLOUR)


def _fmt_date(val) -> str:
    """Format a date/datetime/str value to YYYY-MM-DD, or '—' if missing."""
    if val is None or (isinstance(val, float)):
        return "—"
    s = str(val)
    # Already an ISO date string or datetime string — take first 10 chars
    if len(s) >= 10 and s[4] == "-":
        return s[:10]
    return s

def build_feature_collection(df: pd.DataFrame) -> dict:
    features = []
    for _, row in df.iterrows():
        raw_geom = row.get("geometry_geojson")
        if raw_geom is None or (isinstance(raw_geom, float)):
            continue
        try:
            geom = json.loads(raw_geom) if isinstance(raw_geom, str) else raw_geom
            geom = _reproject_geometry(geom)
        except (json.JSONDecodeError, TypeError, Exception):
            continue
        features.append({
            "type": "Feature",
            "geometry": geom,
            "properties": {
                "license_key": row.get("license_key"),
                "nama_usaha": row.get("nama_usaha"),
                "badan_usaha": row.get("badan_usaha") or "—",
                "komoditas": row.get("komoditas"),
                "jenis_izin": row.get("jenis_izin"),
                "kegiatan": row.get("kegiatan") or "—",
                "luas_sk": row.get("luas_sk"),
                "nama_prov": row.get("nama_prov") or "—",
                "nama_kab": row.get("nama_kab") or "—",
                "pejabat": row.get("pejabat") or "—",
                "tgl_berlaku": _fmt_date(row.get("tgl_berlaku_date")),
                "tgl_akhir": _fmt_date(row.get("tgl_akhir_date")),
                "is_active": bool(row.get("is_active")),
                "colour": _permit_colour(row.get("jenis_izin")),
            },
        })
    return {"type": "FeatureCollection", "features": features}


def render(df: pd.DataFrame) -> None:
    if df.empty:
        st.warning(
            "No permits match the current filters. "
            "Try removing a province, commodity, or license type restriction from the sidebar."
        )
        return

    st.markdown("#### Indonesia Mining Permit Map")
    st.caption("Use the layer controls and tooltips to inspect permit geography.")

    m = folium.Map(
        location=[-2.5, 117.5],
        zoom_start=5,
        tiles=None,
    )
    folium.TileLayer("CartoDB Positron", name="CartoDB Positron").add_to(m)

    fc = build_feature_collection(df)

    # Two top-level layer groups togglable via LayerControl
    active_group = folium.FeatureGroup(name="Active Permits", show=True)
    inactive_group = folium.FeatureGroup(name="Inactive Permits", show=True)

    # Within each group, bucket by jenis_izin for static per-type styles
    active_by_type: dict[str, list] = {}
    inactive_by_type: dict[str, list] = {}
    for feature in fc["features"]:
        key = feature["properties"].get("jenis_izin") or "Other"
        if feature["properties"].get("is_active"):
            active_by_type.setdefault(key, []).append(feature)
        else:
            inactive_by_type.setdefault(key, []).append(feature)

    _tooltip_fields  = ["nama_usaha", "badan_usaha", "jenis_izin", "kegiatan", "komoditas", "tgl_akhir"]
    _tooltip_aliases = ["Company", "Entity Type", "License Type", "Activity", "Commodity", "Expires"]
    _popup_fields    = [
        "license_key", "nama_usaha", "badan_usaha", "jenis_izin", "kegiatan",
        "komoditas", "luas_sk", "nama_prov", "nama_kab", "pejabat",
        "tgl_berlaku", "tgl_akhir",
    ]
    _popup_aliases   = [
        "License Key", "Company", "Entity Type", "License Type", "Activity",
        "Commodity", "Area (ha)", "Province", "Regency", "Issuing Official",
        "Effective Date", "Expiry Date",
    ]

    for jenis_izin, feats in active_by_type.items():
        colour = _permit_colour(jenis_izin)
        style = {"color": colour, "weight": 1.5, "fillOpacity": 0.15, "fillColor": colour}
        folium.GeoJson(
            {"type": "FeatureCollection", "features": feats},
            style_function=lambda _, s=style: s,
            tooltip=folium.GeoJsonTooltip(fields=_tooltip_fields, aliases=_tooltip_aliases),
            popup=folium.GeoJsonPopup(fields=_popup_fields, aliases=_popup_aliases),
        ).add_to(active_group)

    for jenis_izin, feats in inactive_by_type.items():
        colour = _permit_colour(jenis_izin)
        style = {"color": colour, "weight": 2, "fillOpacity": 0.1, "fillColor": colour, "dashArray": "6 3", "opacity": 0.8}
        folium.GeoJson(
            {"type": "FeatureCollection", "features": feats},
            style_function=lambda _, s=style: s,
            tooltip=folium.GeoJsonTooltip(fields=_tooltip_fields, aliases=_tooltip_aliases),
            popup=folium.GeoJsonPopup(fields=_popup_fields, aliases=_popup_aliases),
        ).add_to(inactive_group)

    active_group.add_to(m)
    inactive_group.add_to(m)

    # ── Company search layer ───────────────────────────────────────
    # A fully transparent GeoJson layer containing all features. The Search
    # plugin attaches here and searches the `nama_usaha` property. Selecting
    # a result zooms and highlights the matching polygon without affecting the
    # visual active/inactive layers above.
    search_layer = folium.GeoJson(
        fc,
        name="Company search",
        style_function=lambda _: {
            "color": "transparent",
            "fillColor": "transparent",
            "weight": 0,
            "fillOpacity": 0,
        },
        popup=folium.GeoJsonPopup(fields=_popup_fields, aliases=_popup_aliases),
        show=False,
    )
    search_layer.add_to(m)

    Search(
        layer=search_layer,
        search_label="nama_usaha",
        placeholder="Search company name…",
        collapsed=False,
        search_zoom=9,
        position="topright",
        marker=False,
    ).add_to(m)

    folium.LayerControl(collapsed=True).add_to(m)

    # Build legend HTML and inject directly into the rendered HTML string.
    # Using get_root().html.add_child() does not reliably appear when
    # _repr_html_() is passed to components.html(); string injection does.
    legend_items = "".join(
        '<div style="display:flex;align-items:center;margin:3px 0">'
        '<span style="background:' + colour + ';width:12px;height:12px;'
        'border-radius:2px;display:inline-block;margin-right:6px"></span>'
        '<span>' + _LEGEND_LABELS.get(name, name) + '</span></div>'
        for name, colour in _COLOUR_MAP.items()
    )
    legend_html = (
        '<div style="position:fixed;bottom:30px;left:10px;z-index:9999;'
        'background:#f8fafc;padding:10px 14px;border-radius:4px;'
        'border:1px solid #cbd5e1;font-size:12px;line-height:1.5;font-family:sans-serif">'
        '<b style="display:block;margin-bottom:6px;color:#155e75;letter-spacing:0.04em;'
        'font-size:10px;text-transform:uppercase">License Type</b>'
        + legend_items
        + '</div>'
    )

    map_html = m.get_root().render()
    # render() returns a full HTML document — inject legend before closing </body>
    map_html = map_html.replace('</body>', legend_html + '</body>', 1)

    st.markdown(
        f'<p class="data-caption">Permit polygons shown: {len(fc["features"]):,}</p>',
        unsafe_allow_html=True,
    )

    with st.spinner("Rendering map…"):
        _resize_js = (
            "<script>"
            "window.onload = function() {"
            "  try {"
            "    var h = window.parent.innerHeight - 130;"
            "    window.frameElement.style.height = h + 'px';"
            "    window.frameElement.parentElement.style.height = h + 'px';"
            "  } catch(e) {}"
            "};"
            "</script>"
        )
        map_html = map_html.replace("</body>", _resize_js + "</body>", 1)
        components.html(map_html, height=800, scrolling=False)
