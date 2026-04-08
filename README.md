# MOMI Spatial History Pipeline

This project is a batch data pipeline and Streamlit dashboard for Indonesian mining permit data from the ESDM geoportal. It collects weekly snapshots of IUP records, stores historical data in DuckDB, builds analytics-ready models with dbt, and exposes the results in a dashboard for exploration.

The goal is simple: make Indonesian mining permit data easier to analyze while also keeping historical snapshots so the data can be explored over time, not just as a one-time extract.

## Live Demo

The dashboard is currently deployed in the cloud and can be accessed here:

- https://iup.rachdyan.xyz/

## Background

Indonesia mining permits change over time: new permits appear, existing permits are updated, and some permits disappear from the source system. It is also difficult to analyze the data from the official website because it mainly presents the permits as points and polygons on a map, without giving an easy way to explore distributions, comparisons, and trends.

Because of that, it is hard to answer questions such as:

- how many permits exist by commodity or province
- how permit counts change over time
- which permits were added, updated, or removed between snapshots

This project solves that by building a historical pipeline around the MOMI / ESDM geoportal dataset. Each pipeline run creates a dated snapshot, stores append-only raw history, transforms the history into analytics tables, and serves the results through a dashboard. In particular, the Analytics tab makes the dataset easier to understand by showing permit distributions across commodity, license type, activity, province, area, and time.

## Dataset

- Source: ESDM / MOMI ArcGIS geoportal
- Domain: Indonesian mining permits (`IUP`)
- Grain:
  - raw ingestion: one record per permit per snapshot run
  - warehouse mart: latest record per permit, plus daily change events

## Pipeline Overview

This is a batch pipeline.

1. `momi_fetcher.py` downloads the latest nationwide snapshot from the ArcGIS endpoint.
2. `momi_pipeline.transforms` normalizes the payload and computes record hashes.
3. `momi_pipeline.storage` writes append-only history into DuckDB raw tables.
4. The pipeline can optionally export snapshot files as GeoParquet under `data/exports/`.
5. `dbt build` creates warehouse-ready models for current-state analysis and change tracking.
6. `dashboard.py` reads the marts from DuckDB and renders the Streamlit dashboard.
7. `momi_prefect.py` wraps the ingestion flow for scheduled execution with Prefect.

## Data Pipeline

This project uses a batch pipeline, not a streaming pipeline.

- Batch: the data is fetched and processed on a schedule instead of in real time
- Workflow orchestration: Prefect
- Why Prefect: the project is written in Python, and Prefect fits well because the pipeline and scheduling logic can stay in native Python instead of being rewritten into another orchestration style
- Schedule: the Prefect deployment is configured to run weekly
- Current schedule: every Monday at 01:00 in `Asia/Jakarta`, as defined in `prefect.yaml`

## Data Warehouse and Data Model

DuckDB was chosen because it is lightweight, easy to run on a single machine or VPS, easily reproducible and works well with dbt.

This project uses DuckDB as the data warehouse, with dbt building analytical layers on top of the raw history:

- `raw.iup_runs`
- `raw.iup_features`
- `staging.stg_iup_features`
- `intermediate.int_iup_daily_snapshot`
- `marts.mart_iup_current`
- `marts.mart_iup_changes`

The warehouse is organized around the main query patterns used by the dashboard:

- `snapshot_date` supports historical and time-based analysis
- `mart_iup_current` supports the latest-state dashboard views
- `mart_iup_changes` supports change tracking across snapshots

The warehouse design is optimized for the main dashboard queries by separating raw, intermediate, and mart layers in dbt, and by organizing the historical data around `snapshot_date` for time-based analysis and change tracking.

## Transformations

Transformations in this project are defined with dbt.

The dbt models are used to turn raw ingested permit history into analytics-ready tables for the dashboard:

- `stg_iup_features`: cleans and standardizes the raw feature records
- `int_iup_daily_snapshot`: keeps the latest record for each `license_key` on each `snapshot_date`
- `mart_iup_current`: provides the latest known state of each permit
- `mart_iup_changes`: tracks daily `new`, `updated`, and `deleted` events between snapshots

Using dbt makes the transformation layer easier to maintain, test, and explain because the logic is defined as versioned SQL models instead of being embedded only inside the dashboard code.

## Dashboard

The Streamlit app includes:

- overview KPI cards and recent pipeline runs
- an interactive map of permit polygons
- categorical charts such as commodity, license type, activity, and province
- temporal charts such as permit expiry by year
- a change log showing new, updated, and deleted permits across snapshots

## Dashboard Pages

| Page | What it shows |
|---|---|
| Overview | KPI cards and latest pipeline runs |
| Map | Interactive permit polygons |
| Analytics | Distribution charts by commodity, license type, activity, province, area, and year |
| Changes | Daily change events and timeline |
| Data | Tabular exploration of current and historical records |

## How To Reproduce The Project

### 1. Create the virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Install the DuckDB spatial extension once

```bash
python - <<'PY'
from pathlib import Path
import duckdb

ext_dir = Path(".duckdb_extensions").resolve()
ext_dir.mkdir(exist_ok=True)

con = duckdb.connect(":memory:")
con.execute(f"SET extension_directory='{ext_dir.as_posix()}'")
con.execute("INSTALL spatial; LOAD spatial;")
print("Spatial extension ready")
PY
```

### 3. Download the prepared DuckDB file

If you want to launch the dashboard quickly, download the prepared database file and place it at:

`data/momi.duckdb`

Google Drive link:

- `https://drive.google.com/file/d/10lYBleDGRE4qqe-k8_w9yiATuOmiOjEQ/view?usp=drive_link`

There is also a short note in [data/README.md](/Users/rachdyannaufal/Documents/R PROJECT (30 Mar 2024)/momi_scrape_project/data/README.md).

### 4. Launch the dashboard

```bash
source .venv/bin/activate
python -m streamlit run dashboard.py
```

### 5. Open the dashboard

After Streamlit starts, open the local URL shown in the terminal, usually `http://localhost:8501`.

### 6. Regenerate the data from scratch (optional)

```bash
source .venv/bin/activate
python momi_fetcher.py
```

What this does:

- fetches the latest dataset
- writes raw history to `data/momi.duckdb`
- runs `dbt build`

## Useful Commands

Skip dbt:

```bash
source .venv/bin/activate
python momi_fetcher.py --skip-dbt
```

Export GeoParquet:

```bash
source .venv/bin/activate
python momi_fetcher.py --export-geoparquet
```

Export GeoJSON only:

```bash
source .venv/bin/activate
python momi_fetcher.py --geojson-out data/debug/iup.geojson
```

Use a custom DuckDB path:

```bash
source .venv/bin/activate
python momi_fetcher.py --db-path /absolute/path/to/momi.duckdb
```

Run dbt manually:

```bash
source .venv/bin/activate
export MOMI_DUCKDB_PATH="$(pwd)/data/momi.duckdb"
export DBT_PROFILES_DIR="$(pwd)/dbt/profiles"
export HOME="$(pwd)"
dbt build --project-dir dbt
```

Useful alternatives:

- `dbt run --project-dir dbt`
- `dbt test --project-dir dbt`
- `dbt run --project-dir dbt --select mart_iup_current`

Run the Prefect flow locally:

```bash
source .venv/bin/activate
python momi_prefect.py
```

## Deploy On A VPS

This project can also be deployed on a cloud VPS so the dashboard and scheduled pipeline run outside a local machine.

### 1. Clone the project on the server

```bash
git clone <your-repo-url> /home/<your-linux-user>/momi_dashboard
cd /home/<your-linux-user>/momi_dashboard
```

Replace `<your-linux-user>` with your actual VPS username. If your server path is different, update the paths in `prefect.yaml` before running the deployment.

### 2. Set up the Python environment

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Install the DuckDB spatial extension

```bash
python - <<'PY'
from pathlib import Path
import duckdb

ext_dir = Path(".duckdb_extensions").resolve()
ext_dir.mkdir(exist_ok=True)

con = duckdb.connect(":memory:")
con.execute(f"SET extension_directory='{ext_dir.as_posix()}'")
con.execute("INSTALL spatial; LOAD spatial;")
print("Spatial extension ready")
PY
```

### 4. Register the Prefect deployment

```bash
source .venv/bin/activate
prefect deploy --all
```

This uses the schedule defined in `prefect.yaml`.

### 5. Start the dashboard

```bash
source .venv/bin/activate
python -m streamlit run dashboard.py --server.address 0.0.0.0 --server.port 8501
```

### 6. Keep both services running

In production, the usual setup is:

- run the Prefect worker on the VPS for scheduled ingestion
- run Streamlit as a service
- put Nginx in front of Streamlit and point your domain to it

That is the setup used for the live deployment at `https://iup.rachdyan.xyz/`.

## Output Paths

- DuckDB database: `data/momi.duckdb`
- Optional GeoParquet export: `data/exports/iup/snapshot_date=YYYY-MM-DD/<run_id>.parquet`
- dbt artifacts: `dbt/target/`
- dbt log: `dbt/logs/dbt.log`
- local DuckDB extension cache: `.duckdb_extensions/`

## Repository Layout

```text
momi_fetcher.py              batch pipeline entrypoint
momi_prefect.py              Prefect flow for scheduled ingestion
prefect.yaml                 Prefect schedule configuration
dashboard.py                 Streamlit app entrypoint
momi_pipeline/               ingestion, transforms, storage, orchestration
dbt/                         dbt project and models
dashboard/                   dashboard pages and data loading
tests/                       automated tests
```

## Notes

- The project uses one virtual environment: `.venv`.
- If your network requires a proxy for fetching, you can define proxy variables in a local `.env`.
- `python -m streamlit` is preferred over `streamlit` directly to avoid PATH issues with older global installs.
