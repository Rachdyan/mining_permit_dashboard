from __future__ import annotations

import asyncio
import os
from pathlib import Path

from momi_pipeline.config import BASE_URL, DBT_PROJECT_DIR, DUCKDB_PATH
from momi_pipeline.pipeline import build_default_pipeline

try:
    from prefect import flow, get_run_logger, task
except ModuleNotFoundError:  # pragma: no cover - optional until prefect is installed
    def task(*args, **kwargs):  # type: ignore[misc]
        def decorator(fn):
            return fn

        return decorator

    def flow(*args, **kwargs):  # type: ignore[misc]
        def decorator(fn):
            return fn

        return decorator

    def get_run_logger():  # type: ignore[misc]
        class _Logger:
            def info(self, *args, **kwargs) -> None:
                return None

        return _Logger()


@task(retries=3, retry_delay_seconds=30)
def run_ingestion_task(
    db_path: str = str(DUCKDB_PATH),
    run_dbt: bool = True,
    export_geoparquet: bool = False,
) -> dict:
    summary = asyncio.run(
        build_default_pipeline(db_path=Path(db_path)).run(
            cookies=None,
            run_dbt=run_dbt,
            export_geoparquet=export_geoparquet,
            project_dir=DBT_PROJECT_DIR,
        )
    )
    return {
        "run_id": summary.run_id,
        "snapshot_date": summary.snapshot_date,
        "artifact_path": summary.artifact_path,
        "features_unique": summary.features_unique,
    }


@flow(name="momi-daily-history")
def momi_daily_history_flow(
    db_path: str = str(DUCKDB_PATH),
    run_dbt: bool = True,
    export_geoparquet: bool = False,
) -> dict:
    logger = get_run_logger()
    logger.info("Starting MOMI ingestion against %s", BASE_URL)
    result = run_ingestion_task(db_path=db_path, run_dbt=run_dbt, export_geoparquet=export_geoparquet)
    logger.info("Completed run %s for snapshot %s", result["run_id"], result["snapshot_date"])
    return result


if __name__ == "__main__":
    momi_daily_history_flow(
        db_path=os.getenv("MOMI_DUCKDB_PATH", str(DUCKDB_PATH)),
        run_dbt=os.getenv("MOMI_RUN_DBT", "true").lower() == "true",
        export_geoparquet=os.getenv("MOMI_EXPORT_GEOPARQUET", "false").lower() == "true",
    )
