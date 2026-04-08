from __future__ import annotations

import asyncio
import json
import logging
import math
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import AsyncIterator

from curl_cffi.requests import AsyncSession

from .config import (
    BASE_URL,
    BOUNDS,
    CONCURRENCY,
    MAX_RECORDS_PER_PAGE,
    MAX_RETRIES,
    OUT_FIELDS_CSV,
    REQUEST_TIMEOUT,
    RETRY_BACKOFF,
    TILE_SIZE,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)
DEFAULT_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"


def read_env_file(env_path: str | Path = DEFAULT_ENV_PATH) -> dict[str, str]:
    path = Path(env_path)
    if not path.exists():
        return {}

    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        cleaned = value.strip().strip('"').strip("'")
        values[key.strip()] = cleaned
    return values


def resolve_runtime_env(
    *,
    env_path: str | Path = DEFAULT_ENV_PATH,
    environ: dict[str, str] | None = None,
) -> dict[str, str]:
    runtime_env = read_env_file(env_path)
    runtime_env.update(dict(os.environ if environ is None else environ))
    return runtime_env


def resolve_proxies(
    *,
    env_path: str | Path = DEFAULT_ENV_PATH,
    environ: dict[str, str] | None = None,
) -> dict[str, str]:
    runtime_env = resolve_runtime_env(env_path=env_path, environ=environ)

    proxy_user = runtime_env.get("PROXY_USER", "").strip()
    proxy_password = runtime_env.get("PROXY_PASSWORD", "").strip()
    proxy_host = runtime_env.get("PROXY_HOST", "").strip()
    proxy_port = runtime_env.get("PROXY_PORT", "").strip()
    proxy_scheme = runtime_env.get("PROXY_SCHEME", "http").strip() or "http"

    if proxy_user and proxy_password and proxy_host and proxy_port:
        proxy_url = f"{proxy_scheme}://{proxy_host}:{proxy_port}"
        return {"http": proxy_url, "https": proxy_url}

    http_proxy = runtime_env.get("HTTP_PROXY", runtime_env.get("http_proxy", "")).strip()
    https_proxy = runtime_env.get("HTTPS_PROXY", runtime_env.get("https_proxy", "")).strip()
    all_proxy = runtime_env.get("ALL_PROXY", runtime_env.get("all_proxy", "")).strip()

    proxies: dict[str, str] = {}
    if http_proxy:
        proxies["http"] = http_proxy
    if https_proxy:
        proxies["https"] = https_proxy
    if all_proxy:
        proxies.setdefault("http", all_proxy)
        proxies.setdefault("https", all_proxy)
    return proxies


def resolve_proxy_auth(
    *,
    env_path: str | Path = DEFAULT_ENV_PATH,
    environ: dict[str, str] | None = None,
) -> tuple[str, str] | None:
    runtime_env = resolve_runtime_env(env_path=env_path, environ=environ)
    proxy_user = runtime_env.get("PROXY_USER", "").strip()
    proxy_password = runtime_env.get("PROXY_PASSWORD", "").strip()
    if proxy_user and proxy_password:
        return (proxy_user, proxy_password)
    return None


def build_session_kwargs(
    *,
    env_path: str | Path = DEFAULT_ENV_PATH,
    environ: dict[str, str] | None = None,
) -> dict[str, object]:
    session_kwargs: dict[str, object] = {"impersonate": "chrome"}
    proxies = resolve_proxies(env_path=env_path, environ=environ)
    proxy_auth = resolve_proxy_auth(env_path=env_path, environ=environ)
    if proxies:
        session_kwargs["proxies"] = proxies
    if proxy_auth:
        session_kwargs["proxy_auth"] = proxy_auth
    return session_kwargs


@dataclass(frozen=True)
class Tile:
    xmin: float
    ymin: float
    xmax: float
    ymax: float
    col: int
    row: int

    def __str__(self) -> str:
        return f"tile({self.col},{self.row})"


@dataclass
class FetchStats:
    tiles_total: int = 0
    tiles_done: int = 0
    tiles_empty: int = 0
    tiles_failed: int = 0
    features_raw: int = 0
    features_unique: int = 0
    pages_fetched: int = 0
    started_at: float = field(default_factory=time.time)

    def elapsed(self) -> str:
        seconds = int(time.time() - self.started_at)
        return f"{seconds // 60}m {seconds % 60}s"

    def log_progress(self) -> None:
        pct = 100 * self.tiles_done / max(self.tiles_total, 1)
        log.info(
            "[%5.1f%%] tiles %d/%d features %d pages %d failed %d elapsed %s",
            pct,
            self.tiles_done,
            self.tiles_total,
            self.features_raw,
            self.pages_fetched,
            self.tiles_failed,
            self.elapsed(),
        )


def generate_tiles(bounds: dict, tile_size: float = TILE_SIZE) -> list[Tile]:
    tiles: list[Tile] = []
    xmin, xmax = bounds["xmin"], bounds["xmax"]
    ymin, ymax = bounds["ymin"], bounds["ymax"]
    n_cols = math.ceil((xmax - xmin) / tile_size)
    n_rows = math.ceil((ymax - ymin) / tile_size)

    for row in range(n_rows):
        ty_min = ymin + row * tile_size
        ty_max = min(ty_min + tile_size, ymax)
        for col in range(n_cols):
            tx_min = xmin + col * tile_size
            tx_max = min(tx_min + tile_size, xmax)
            tiles.append(
                Tile(
                    xmin=tx_min,
                    ymin=ty_min,
                    xmax=tx_max,
                    ymax=ty_max,
                    col=col,
                    row=row,
                )
            )
    return tiles


async def fetch_page(session: AsyncSession, tile: Tile, offset: int) -> dict:
    geometry = json.dumps(
        {
            "xmin": tile.xmin,
            "ymin": tile.ymin,
            "xmax": tile.xmax,
            "ymax": tile.ymax,
            "spatialReference": {"wkid": 102100},
        }
    )
    params = {
        "f": "json",
        "returnGeometry": "true",
        "spatialRel": "esriSpatialRelIntersects",
        "geometry": geometry,
        "geometryType": "esriGeometryEnvelope",
        "inSR": "102100",
        "outSR": "102100",
        "outFields": OUT_FIELDS_CSV,
        "resultOffset": str(offset),
        "resultRecordCount": str(MAX_RECORDS_PER_PAGE),
        "returnCountOnly": "false",
        "returnExceededLimitFeatures": "true",
    }
    resp = await session.get(BASE_URL, params=params, timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()
    return resp.json()


async def fetch_tile(
    session: AsyncSession,
    tile: Tile,
    semaphore: asyncio.Semaphore,
    stats: FetchStats,
) -> AsyncIterator[dict]:
    async with semaphore:
        offset = 0
        while True:
            for attempt in range(1, MAX_RETRIES + 1):
                try:
                    data = await fetch_page(session, tile, offset)
                    break
                except Exception as exc:
                    if attempt == MAX_RETRIES:
                        log.warning(
                            "%s offset=%d failed after %d attempts: %s",
                            tile,
                            offset,
                            MAX_RETRIES,
                            exc,
                        )
                        stats.tiles_failed += 1
                        return
                    await asyncio.sleep(RETRY_BACKOFF * (2 ** (attempt - 1)))

            features = data.get("features", [])
            stats.pages_fetched += 1
            stats.features_raw += len(features)
            for feature in features:
                yield feature

            if data.get("exceededTransferLimit", False):
                offset += len(features)
                await asyncio.sleep(0.2)
            else:
                break

        stats.tiles_done += 1
        if not features:
            stats.tiles_empty += 1


def esri_to_geojson_geometry(esri_feature: dict) -> dict | None:
    geom = esri_feature.get("geometry")
    if geom and "rings" in geom:
        return {"type": "Polygon", "coordinates": geom["rings"]}
    if geom and "paths" in geom:
        return {"type": "MultiLineString", "coordinates": geom["paths"]}
    if geom and "x" in geom:
        return {"type": "Point", "coordinates": [geom["x"], geom["y"]]}
    return None


def esri_to_geojson_feature(esri_feature: dict) -> dict:
    return {
        "type": "Feature",
        "id": esri_feature.get("attributes", {}).get("objectid"),
        "geometry": esri_to_geojson_geometry(esri_feature),
        "properties": esri_feature.get("attributes", {}),
    }


async def fetch_snapshot(
    cookies: dict | None = None,
    *,
    env_path: str | Path = DEFAULT_ENV_PATH,
) -> tuple[list[dict], FetchStats]:
    tiles = generate_tiles(BOUNDS, TILE_SIZE)
    stats = FetchStats(tiles_total=len(tiles))
    semaphore = asyncio.Semaphore(CONCURRENCY)
    seen: dict[int, dict] = {}

    async with AsyncSession(**build_session_kwargs(env_path=env_path)) as session:
        if cookies:
            for key, value in cookies.items():
                session.cookies.set(key, value)

        async def process_tile(tile: Tile) -> None:
            async for feature in fetch_tile(session, tile, semaphore, stats):
                objectid = feature.get("attributes", {}).get("objectid")
                if objectid is not None and objectid not in seen:
                    seen[objectid] = feature
            if stats.tiles_done % 50 == 0:
                stats.log_progress()

        await asyncio.gather(*(process_tile(tile) for tile in tiles))

    stats.features_unique = len(seen)
    stats.log_progress()
    return [esri_to_geojson_feature(feature) for feature in seen.values()], stats
