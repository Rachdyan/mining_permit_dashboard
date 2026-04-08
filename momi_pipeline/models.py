from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class IngestionContext:
    run_id: str
    fetched_at_utc: datetime
    snapshot_date: str
    source_url: str


@dataclass(frozen=True)
class RunSummary:
    run_id: str
    fetched_at_utc: datetime
    snapshot_date: str
    status: str
    source_url: str
    tiles_total: int
    tiles_failed: int
    features_raw: int
    features_unique: int
    artifact_path: str | None = None
    export_path: str | None = None
    error_message: str | None = None
    created_at_utc: datetime = field(default_factory=datetime.utcnow)
