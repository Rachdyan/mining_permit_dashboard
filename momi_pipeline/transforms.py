from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from .config import OUT_FIELDS
from .models import IngestionContext


def _json_dumps(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def daily_snapshot_date(fetched_at_utc: datetime, timezone_name: str) -> str:
    return fetched_at_utc.astimezone(ZoneInfo(timezone_name)).date().isoformat()


def geometry_geojson_text(feature: dict[str, Any]) -> str | None:
    geometry = feature.get("geometry")
    if geometry is None:
        return None
    return _json_dumps(geometry)


def compute_attribute_hash(properties: dict[str, Any]) -> str:
    return hashlib.sha256(_json_dumps(properties).encode("utf-8")).hexdigest()


def compute_geometry_hash(geometry: dict[str, Any] | None) -> str | None:
    if geometry is None:
        return None
    return hashlib.sha256(_json_dumps(geometry).encode("utf-8")).hexdigest()


def build_feature_row(feature: dict[str, Any], *, context: IngestionContext) -> dict[str, Any]:
    properties = dict(feature.get("properties", {}))
    geometry = feature.get("geometry")
    license_key = properties.get("kode_wiup")
    if not license_key:
        raise ValueError("Feature is missing required kode_wiup")

    attr_hash = compute_attribute_hash(properties)
    geom_hash = compute_geometry_hash(geometry)
    record_hash = hashlib.sha256(
        f"{attr_hash}|{geom_hash or ''}".encode("utf-8")
    ).hexdigest()

    row = {
        "run_id": context.run_id,
        "fetched_at_utc": context.fetched_at_utc.isoformat(),
        "snapshot_date": context.snapshot_date,
        "source_url": context.source_url,
        "license_key": license_key,
        "source_objectid": properties.get("objectid"),
        "source_crs": feature.get("crs", "EPSG:4326"),
        "geometry_geojson": geometry_geojson_text(feature),
        "attribute_hash": attr_hash,
        "geometry_hash": geom_hash,
        "record_hash": record_hash,
        "properties_json": _json_dumps(properties),
        "properties": properties,
    }
    for field_name in OUT_FIELDS:
        row[field_name] = properties.get(field_name)
    return row
