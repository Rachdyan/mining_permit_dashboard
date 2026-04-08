from __future__ import annotations

from pathlib import Path
from typing import Iterable

import duckdb

from .config import OUT_FIELDS
from .models import RunSummary


class DuckDBStorage:
    def __init__(self, db_path: str | Path, extension_directory: str | Path | None = None):
        self.db_path = Path(db_path)
        self.extension_directory = (
            Path(extension_directory)
            if extension_directory is not None
            else self.db_path.parent / ".duckdb_extensions"
        )

    def connect(self) -> duckdb.DuckDBPyConnection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.extension_directory.mkdir(parents=True, exist_ok=True)
        con = duckdb.connect(str(self.db_path))
        con.execute(f"SET extension_directory='{self.extension_directory.as_posix()}'")
        try:
            con.execute("LOAD spatial")
        except duckdb.IOException:
            con.execute("INSTALL spatial; LOAD spatial;")
        return con

    def initialize(self) -> None:
        con = self.connect()
        con.execute("CREATE SCHEMA IF NOT EXISTS raw")
        con.execute("CREATE SCHEMA IF NOT EXISTS staging")
        con.execute("CREATE SCHEMA IF NOT EXISTS intermediate")
        con.execute("CREATE SCHEMA IF NOT EXISTS marts")
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS raw.iup_runs (
                run_id VARCHAR PRIMARY KEY,
                fetched_at_utc TIMESTAMPTZ,
                snapshot_date DATE,
                status VARCHAR,
                source_url VARCHAR,
                tiles_total INTEGER,
                tiles_failed INTEGER,
                features_raw INTEGER,
                features_unique INTEGER,
                artifact_path VARCHAR,
                export_path VARCHAR,
                error_message VARCHAR,
                created_at_utc TIMESTAMP
            )
            """
        )
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS raw.iup_features (
                run_id VARCHAR,
                fetched_at_utc TIMESTAMPTZ,
                snapshot_date DATE,
                source_url VARCHAR,
                license_key VARCHAR,
                source_objectid BIGINT,
                source_crs VARCHAR,
                attribute_hash VARCHAR,
                geometry_hash VARCHAR,
                record_hash VARCHAR,
                properties_json JSON,
                geometry_geojson JSON,
                geom GEOMETRY,
                bbox GEOMETRY,
                centroid GEOMETRY,
                objectid BIGINT,
                id_kab VARCHAR,
                id_prov VARCHAR,
                badan_usaha VARCHAR,
                jenis_izin VARCHAR,
                kode_jnskom VARCHAR,
                kode_golongan VARCHAR,
                kode_wil VARCHAR,
                komoditas VARCHAR,
                lokasi VARCHAR,
                luas_sk DOUBLE,
                nama_kab VARCHAR,
                nama_usaha VARCHAR,
                nama_prov VARCHAR,
                sk_iup VARCHAR,
                pejabat VARCHAR,
                pulau VARCHAR,
                generasi VARCHAR,
                kode_wiup VARCHAR,
                cnc VARCHAR,
                kegiatan VARCHAR,
                tgl_akhir VARCHAR,
                tgl_berlaku VARCHAR
            )
            """
        )
        self._migrate_legacy_raw_schema(con)
        con.close()

    def _migrate_legacy_raw_schema(self, con: duckdb.DuckDBPyConnection) -> None:
        con.execute("ALTER TABLE raw.iup_features ALTER COLUMN id_kab SET DATA TYPE VARCHAR")
        con.execute("ALTER TABLE raw.iup_features ALTER COLUMN id_prov SET DATA TYPE VARCHAR")

    def record_run(self, summary: RunSummary) -> None:
        con = self.connect()
        con.execute(
            """
            INSERT OR REPLACE INTO raw.iup_runs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                summary.run_id,
                summary.fetched_at_utc.isoformat(),
                summary.snapshot_date,
                summary.status,
                summary.source_url,
                summary.tiles_total,
                summary.tiles_failed,
                summary.features_raw,
                summary.features_unique,
                summary.artifact_path,
                summary.export_path,
                summary.error_message,
                summary.created_at_utc.isoformat(sep=" "),
            ],
        )
        con.close()

    def insert_features(self, rows: Iterable[dict]) -> None:
        materialized_rows = list(rows)
        if not materialized_rows:
            return

        con = self.connect()
        value_columns = ", ".join(OUT_FIELDS)
        placeholders = ", ".join("?" for _ in OUT_FIELDS)

        for row in materialized_rows:
            con.execute(
                f"""
                INSERT INTO raw.iup_features (
                    run_id,
                    fetched_at_utc,
                    snapshot_date,
                    source_url,
                    license_key,
                    source_objectid,
                    source_crs,
                    attribute_hash,
                    geometry_hash,
                    record_hash,
                    properties_json,
                    geometry_geojson,
                    geom,
                    bbox,
                    centroid,
                    {value_columns}
                )
                VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?::JSON, ?::JSON,
                    CASE
                        WHEN ? IS NULL THEN NULL
                        WHEN ? = 'EPSG:3857' THEN ST_Transform(ST_GeomFromGeoJSON(?), 'EPSG:3857', 'EPSG:4326', true)
                        ELSE ST_GeomFromGeoJSON(?)
                    END,
                    CASE
                        WHEN ? IS NULL THEN NULL
                        WHEN ? = 'EPSG:3857' THEN ST_Envelope(ST_Transform(ST_GeomFromGeoJSON(?), 'EPSG:3857', 'EPSG:4326', true))
                        ELSE ST_Envelope(ST_GeomFromGeoJSON(?))
                    END,
                    CASE
                        WHEN ? IS NULL THEN NULL
                        WHEN ? = 'EPSG:3857' THEN ST_Centroid(ST_Transform(ST_GeomFromGeoJSON(?), 'EPSG:3857', 'EPSG:4326', true))
                        ELSE ST_Centroid(ST_GeomFromGeoJSON(?))
                    END,
                    {placeholders}
                )
                """,
                [
                    row["run_id"],
                    row["fetched_at_utc"],
                    row["snapshot_date"],
                    row["source_url"],
                    row["license_key"],
                    row["source_objectid"],
                    row["source_crs"],
                    row["attribute_hash"],
                    row["geometry_hash"],
                    row["record_hash"],
                    row["properties_json"],
                    row["geometry_geojson"],
                    row["geometry_geojson"],
                    row["source_crs"],
                    row["geometry_geojson"],
                    row["geometry_geojson"],
                    row["geometry_geojson"],
                    row["source_crs"],
                    row["geometry_geojson"],
                    row["geometry_geojson"],
                    row["geometry_geojson"],
                    row["source_crs"],
                    row["geometry_geojson"],
                    row["geometry_geojson"],
                    *(row.get(column) for column in OUT_FIELDS),
                ],
            )
        con.close()

    def export_latest_snapshot_geoparquet(self, snapshot_date: str, output_path: str | Path) -> Path:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        con = self.connect()
        con.execute(
            f"""
            COPY (
                SELECT *
                FROM raw.iup_features
                WHERE snapshot_date = ?
            ) TO '{output_path.as_posix()}' (FORMAT PARQUET)
            """,
            [snapshot_date],
        )
        con.close()
        return output_path
