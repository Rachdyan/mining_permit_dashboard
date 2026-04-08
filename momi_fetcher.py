from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from momi_pipeline.config import DBT_PROJECT_DIR, DUCKDB_PATH
from momi_pipeline.fetching import fetch_snapshot
from momi_pipeline.pipeline import run_pipeline


async def fetch_all(
    cookies: dict | None = None,
    output_path: str | None = None,
) -> dict:
    features, _stats = await fetch_snapshot(cookies=cookies)
    collection = {
        "type": "FeatureCollection",
        "features": features,
    }
    if output_path:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as fh:
            json.dump(collection, fh)
    return collection


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch MOMI data into DuckDB + GeoParquet.")
    parser.add_argument("--db-path", default=str(DUCKDB_PATH))
    parser.add_argument("--geojson-out", default=None)
    parser.add_argument("--skip-dbt", action="store_true")
    parser.add_argument("--export-geoparquet", action="store_true")
    return parser.parse_args()


async def main() -> None:
    args = parse_args()
    if args.geojson_out:
        await fetch_all(output_path=args.geojson_out)
        return

    await run_pipeline(
        db_path=args.db_path,
        run_dbt=not args.skip_dbt,
        export_geoparquet=args.export_geoparquet,
        project_dir=DBT_PROJECT_DIR,
    )


if __name__ == "__main__":
    asyncio.run(main())
