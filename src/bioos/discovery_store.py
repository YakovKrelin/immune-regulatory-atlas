"""SQLite persistence layer for Phase 5 Discovery Layer."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

ALLOWED_DOMAINS = (
    "publications",
    "clinical_trials",
    "patents",
    "datasets",
    "knowledge_gaps",
    "retractions",
)

DISCOVERY_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS discovery_records (
    record_id TEXT PRIMARY KEY,
    domain TEXT NOT NULL,
    provider TEXT NOT NULL,
    title TEXT NOT NULL,
    external_id TEXT NOT NULL,
    axis_tags_json TEXT NOT NULL DEFAULT '[]',
    has_perturbation INTEGER NOT NULL DEFAULT 0,
    retraction_status TEXT NOT NULL DEFAULT 'none',
    payload_json TEXT NOT NULL DEFAULT '{}',
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS discovery_saved_queries (
    query_id TEXT PRIMARY KEY,
    label TEXT NOT NULL,
    domain TEXT NOT NULL,
    filters_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS discovery_gap_snapshots (
    snapshot_id TEXT PRIMARY KEY,
    axis_id TEXT NOT NULL,
    missing_domains_json TEXT NOT NULL DEFAULT '[]',
    priority_score REAL NOT NULL DEFAULT 0.0,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS discovery_retraction_alerts (
    alert_id TEXT PRIMARY KEY,
    record_id TEXT NOT NULL,
    severity TEXT NOT NULL DEFAULT 'warning',
    summary TEXT NOT NULL,
    acknowledged INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


class DiscoveryStore:
    """Isolated SQLite store for Phase 5 discovery records and alerts."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        conn = self._connect()
        try:
            conn.executescript(DISCOVERY_SCHEMA_SQL)
            conn.commit()
        finally:
            conn.close()

    def upsert_record(self, record: Dict[str, Any]) -> Dict[str, Any]:
        domain = str(record["domain"])
        if domain not in ALLOWED_DOMAINS:
            raise ValueError(f"Unsupported discovery domain: {domain}")
        axis_tags = list(record.get("axis_tags") or [])
        payload = dict(record.get("payload") or {})
        conn = self._connect()
        try:
            conn.execute(
                """
                INSERT INTO discovery_records (
                    record_id, domain, provider, title, external_id,
                    axis_tags_json, has_perturbation, retraction_status, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(record_id) DO UPDATE SET
                    domain = excluded.domain,
                    provider = excluded.provider,
                    title = excluded.title,
                    external_id = excluded.external_id,
                    axis_tags_json = excluded.axis_tags_json,
                    has_perturbation = excluded.has_perturbation,
                    retraction_status = excluded.retraction_status,
                    payload_json = excluded.payload_json,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    str(record["record_id"]),
                    domain,
                    str(record["provider"]),
                    str(record["title"]),
                    str(record["external_id"]),
                    json.dumps(axis_tags),
                    1 if record.get("has_perturbation") else 0,
                    str(record.get("retraction_status") or "none"),
                    json.dumps(payload),
                ),
            )
            conn.commit()
        finally:
            conn.close()
        return self.get_record(str(record["record_id"])) or {}

    def get_record(self, record_id: str) -> Optional[Dict[str, Any]]:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT * FROM discovery_records WHERE record_id = ?",
                (record_id,),
            ).fetchone()
            if row is None:
                return None
            return {
                "record_id": row["record_id"],
                "domain": row["domain"],
                "provider": row["provider"],
                "title": row["title"],
                "external_id": row["external_id"],
                "axis_tags": json.loads(row["axis_tags_json"]),
                "has_perturbation": bool(row["has_perturbation"]),
                "retraction_status": row["retraction_status"],
                "payload": json.loads(row["payload_json"]),
                "updated_at": row["updated_at"],
            }
        finally:
            conn.close()

    def list_records(self, domain: Optional[str] = None) -> List[Dict[str, Any]]:
        conn = self._connect()
        try:
            if domain:
                rows = conn.execute(
                    "SELECT * FROM discovery_records WHERE domain = ? ORDER BY updated_at DESC",
                    (domain,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM discovery_records ORDER BY updated_at DESC"
                ).fetchall()
            return [
                {
                    "record_id": r["record_id"],
                    "domain": r["domain"],
                    "provider": r["provider"],
                    "title": r["title"],
                    "external_id": r["external_id"],
                    "axis_tags": json.loads(r["axis_tags_json"]),
                    "has_perturbation": bool(r["has_perturbation"]),
                    "retraction_status": r["retraction_status"],
                    "payload": json.loads(r["payload_json"]),
                    "updated_at": r["updated_at"],
                }
                for r in rows
            ]
        finally:
            conn.close()
