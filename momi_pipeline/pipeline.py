from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from .config import BASE_URL, DBT_PROFILES_DIR, DBT_PROJECT_DIR, DUCKDB_PATH, EXPORT_DIR, TIMEZONE_NAME
from .dbt_runner import run_dbt_build
from .fetching import fetch_snapshot
from .models import IngestionContext, RunSummary
from .storage import DuckDBStorage
from .transforms import build_feature_row, daily_snapshot_date


@dataclass
class IngestionPipeline:
    storage: DuckDBStorage
    source_url: str
    timezone_name: str = TIMEZONE_NAME

    async def run(
        self,
        *,
        cookies: dict | None = None,
        run_dbt: bool = True,
        export_geoparquet: bool = False,
        project_dir: str | Path = DBT_PROJECT_DIR,
    ) -> RunSummary:
        run_id = uuid4().hex
        fetched_at_utc = datetime.now(timezone.utc)
        snapshot_date = daily_snapshot_date(fetched_at_utc, self.timezone_name)
        context = IngestionContext(
            run_id=run_id,
            fetched_at_utc=fetched_at_utc,
            snapshot_date=snapshot_date,
            source_url=self.source_url,
        )

        features, stats = await fetch_snapshot(cookies=cookies)
        rows = [
            build_feature_row({**feature, "crs": "EPSG:3857"}, context=context)
            for feature in features
        ]

        self.storage.initialize()
        self.storage.insert_features(rows)

        export_path = None
        if export_geoparquet:
            export_path = self.storage.export_latest_snapshot_geoparquet(
                snapshot_date=snapshot_date,
                output_path=EXPORT_DIR / f"snapshot_date={snapshot_date}" / f"{run_id}.parquet",
            )

        if run_dbt:
            run_dbt_build(
                project_dir=project_dir,
                profiles_dir=DBT_PROFILES_DIR,
                db_path=self.storage.db_path,
            )

        summary = RunSummary(
            run_id=run_id,
            fetched_at_utc=fetched_at_utc,
            snapshot_date=snapshot_date,
            status="success",
            source_url=self.source_url,
            tiles_total=stats.tiles_total,
            tiles_failed=stats.tiles_failed,
            features_raw=stats.features_raw,
            features_unique=stats.features_unique,
            artifact_path=str(export_path) if export_path else None,
            export_path=str(export_path) if export_path else None,
        )
        self.storage.record_run(summary)
        return summary


def build_default_pipeline(db_path: str | Path = DUCKDB_PATH) -> IngestionPipeline:
    return IngestionPipeline(storage=DuckDBStorage(db_path=db_path), source_url=BASE_URL)


async def run_pipeline(
    *,
    cookies: dict | None = None,
    db_path: str | Path = DUCKDB_PATH,
    run_dbt: bool = True,
    export_geoparquet: bool = False,
    project_dir: str | Path = DBT_PROJECT_DIR,
) -> RunSummary:
    pipeline = build_default_pipeline(db_path=db_path)
    return await pipeline.run(
        cookies=cookies,
        run_dbt=run_dbt,
        export_geoparquet=export_geoparquet,
        project_dir=project_dir,
    )
