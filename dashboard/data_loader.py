from __future__ import annotations

import pathlib
import duckdb
import pandas as pd
import streamlit as st

_DEFAULT_DB = str(pathlib.Path(__file__).parent.parent / "data" / "momi.duckdb")


def _connect(db_path: str) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(db_path, read_only=True)
    ext_dir = str(pathlib.Path(db_path).parent / ".duckdb_extensions")
    safe_ext_dir = ext_dir.replace("'", "''")
    con.execute(f"SET extension_directory='{safe_ext_dir}'")
    try:
        con.execute("LOAD spatial")
    except Exception:
        pass
    return con


def _db_cache_token(db_path: str) -> tuple[int | str, int]:
    path = pathlib.Path(db_path)
    if not path.exists():
        return ("missing", 0)
    stat = path.stat()
    return (stat.st_mtime_ns, stat.st_size)


@st.cache_data(ttl=300)
def _load_current_cached(db_path: str, _cache_token: tuple[int | str, int]) -> pd.DataFrame:
    con = _connect(db_path)
    try:
        df = con.execute(
            """
            SELECT
                license_key,
                snapshot_date,
                nama_usaha,
                badan_usaha,
                jenis_izin,
                komoditas,
                kegiatan,
                luas_sk,
                nama_prov,
                nama_kab,
                pulau,
                pejabat,
                tgl_berlaku,
                tgl_akhir,
                tgl_akhir_date,
                tgl_berlaku_date,
                is_active,
                cnc,
                geometry_geojson
            FROM marts.mart_iup_current
            """
        ).df()
    finally:
        con.close()
    return df


def load_current(db_path: str = _DEFAULT_DB) -> pd.DataFrame:
    return _load_current_cached(db_path, _db_cache_token(db_path))


@st.cache_data(ttl=300)
def _load_changes_cached(db_path: str, _cache_token: tuple[int | str, int]) -> pd.DataFrame:
    con = _connect(db_path)
    try:
        df = con.execute(
            """
            WITH change_events AS (
                SELECT
                    snapshot_date,
                    license_key,
                    nama_usaha,
                    kegiatan,
                    change_type,
                    attribute_changed,
                    geometry_changed
                FROM marts.mart_iup_changes
            )
            SELECT
                c.snapshot_date,
                c.license_key,
                c.nama_usaha,
                c.change_type,
                c.attribute_changed,
                c.geometry_changed,
                attrs.jenis_izin,
                attrs.komoditas,
                coalesce(attrs.kegiatan, c.kegiatan) AS kegiatan,
                attrs.nama_prov,
                attrs.nama_kab,
                attrs.pulau,
                attrs.luas_sk,
                attrs.tgl_berlaku_date,
                attrs.tgl_akhir_date
            FROM change_events c
            LEFT JOIN LATERAL (
                SELECT
                    jenis_izin,
                    komoditas,
                    kegiatan,
                    nama_prov,
                    nama_kab,
                    pulau,
                    luas_sk,
                    tgl_berlaku_date,
                    tgl_akhir_date
                FROM intermediate.int_iup_daily_snapshot s
                WHERE s.license_key = c.license_key
                  AND s.snapshot_date <= c.snapshot_date
                ORDER BY s.snapshot_date DESC
                LIMIT 1
            ) attrs ON TRUE
            ORDER BY c.snapshot_date DESC, c.change_type, c.license_key
            """
        ).df()
    finally:
        con.close()
    return df


def load_changes(db_path: str = _DEFAULT_DB) -> pd.DataFrame:
    return _load_changes_cached(db_path, _db_cache_token(db_path))


@st.cache_data(ttl=300)
def _load_runs_cached(db_path: str, _cache_token: tuple[int | str, int]) -> pd.DataFrame:
    con = _connect(db_path)
    try:
        df = con.execute(
            """
            SELECT
                run_id,
                snapshot_date,
                status,
                features_unique,
                tiles_total,
                tiles_failed,
                created_at_utc
            FROM raw.iup_runs
            ORDER BY snapshot_date DESC
            """
        ).df()
    finally:
        con.close()
    return df


def load_runs(db_path: str = _DEFAULT_DB) -> pd.DataFrame:
    return _load_runs_cached(db_path, _db_cache_token(db_path))


def clear_data_caches() -> None:
    _load_current_cached.clear()
    _load_changes_cached.clear()
    _load_runs_cached.clear()
