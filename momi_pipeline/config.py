from __future__ import annotations

from pathlib import Path

BASE_URL = (
    "https://geoportal.esdm.go.id/monaresia/sharing/servers/"
    "48852a855c014a63acfd78bf06c2689a/rest/services/Pusat/"
    "WIUP_Publish/MapServer/0/query"
)

BOUNDS = {
    "xmin": 10_573_000.0,
    "xmax": 15_698_000.0,
    "ymin": -1_274_000.0,
    "ymax": 672_000.0,
}

TILE_DEGREES = 0.5
TILE_SIZE = 111_320 * TILE_DEGREES
MAX_RECORDS_PER_PAGE = 1000
CONCURRENCY = 5
MAX_RETRIES = 3
RETRY_BACKOFF = 2.0
REQUEST_TIMEOUT = 30
TIMEZONE_NAME = "Asia/Jakarta"

OUT_FIELDS = [
    "objectid",
    "id_kab",
    "id_prov",
    "badan_usaha",
    "jenis_izin",
    "kode_jnskom",
    "kode_golongan",
    "kode_wil",
    "komoditas",
    "lokasi",
    "luas_sk",
    "nama_kab",
    "nama_usaha",
    "nama_prov",
    "sk_iup",
    "pejabat",
    "pulau",
    "generasi",
    "kode_wiup",
    "cnc",
    "kegiatan",
    "tgl_akhir",
    "tgl_berlaku",
]

OUT_FIELDS_CSV = ",".join(OUT_FIELDS)

DATA_DIR = Path("data")
DUCKDB_PATH = DATA_DIR / "momi.duckdb"
EXPORT_DIR = DATA_DIR / "exports" / "iup"
DBT_PROJECT_DIR = Path("dbt")
DBT_PROFILES_DIR = DBT_PROJECT_DIR / "profiles"
