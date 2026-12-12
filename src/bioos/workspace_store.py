from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class WorkspaceStore:
    """SQLite persistence layer for Phase 3 analytical workspace state and annotations."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        if db_path is None:
            default_dir = Path(__file__).resolve().parent.parent.parent / "data" / "workspace"
            default_dir.mkdir(parents=True, exist_ok=True)
            resolved = default_dir / "phase3_workspace.sqlite3"
        else:
            resolved = Path(db_path)
            resolved.parent.mkdir(parents=True, exist_ok=True)
        self.db_path = resolved
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS contexts (
                    context_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS uploads (
                    upload_id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    content_sha256 TEXT NOT NULL,
                    row_count INTEGER NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS evaluation_runs (
                    run_id TEXT PRIMARY KEY,
                    context_id TEXT,
                    upload_id TEXT,
                    input_hash TEXT NOT NULL,
                    output_hash TEXT NOT NULL,
                    explanation_hash TEXT,
                    rules_bundle_hash TEXT,
                    request_json TEXT NOT NULL,
                    response_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (context_id) REFERENCES contexts(context_id) ON DELETE SET NULL,
                    FOREIGN KEY (upload_id) REFERENCES uploads(upload_id) ON DELETE SET NULL
                );

                CREATE TABLE IF NOT EXISTS annotations (
                    annotation_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    target_key TEXT NOT NULL,
                    status_tag TEXT NOT NULL DEFAULT 'reviewed',
                    note TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (run_id) REFERENCES evaluation_runs(run_id) ON DELETE CASCADE
                );
                """
            )

    def create_context(self, name: str, payload: dict[str, Any]) -> dict[str, Any]:
        ctx_id = f"ctx_{uuid.uuid4().hex[:12]}"
        now = _utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO contexts (context_id, name, payload_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (ctx_id, name, json.dumps(payload, sort_keys=True), now, now),
            )
        return {
            "context_id": ctx_id,
            "name": name,
            "payload": payload,
            "created_at": now,
            "updated_at": now,
        }

    def list_contexts(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT context_id, name, payload_json, created_at, updated_at FROM contexts ORDER BY created_at DESC"
            ).fetchall()
        return [
            {
                "context_id": r["context_id"],
                "name": r["name"],
                "payload": json.loads(r["payload_json"]),
                "created_at": r["created_at"],
                "updated_at": r["updated_at"],
            }
            for r in rows
        ]

    def get_context(self, context_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            r = conn.execute(
                "SELECT context_id, name, payload_json, created_at, updated_at FROM contexts WHERE context_id = ?",
                (context_id,),
            ).fetchone()
        if r is None:
            return None
        return {
            "context_id": r["context_id"],
            "name": r["name"],
            "payload": json.loads(r["payload_json"]),
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
        }

    def create_upload(
        self,
        filename: str,
        content_sha256: str,
        row_count: int,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        upload_id = f"upl_{uuid.uuid4().hex[:12]}"
        now = _utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO uploads (upload_id, filename, content_sha256, row_count, payload_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (upload_id, filename, content_sha256, row_count, json.dumps(payload, sort_keys=True), now),
            )
        return {
            "upload_id": upload_id,
            "filename": filename,
            "content_sha256": content_sha256,
            "row_count": row_count,
            "payload": payload,
            "created_at": now,
        }

    def list_uploads(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT upload_id, filename, content_sha256, row_count, payload_json, created_at FROM uploads ORDER BY created_at DESC"
            ).fetchall()
        return [
            {
                "upload_id": r["upload_id"],
                "filename": r["filename"],
                "content_sha256": r["content_sha256"],
                "row_count": r["row_count"],
                "payload": json.loads(r["payload_json"]),
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def get_upload(self, upload_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            r = conn.execute(
                "SELECT upload_id, filename, content_sha256, row_count, payload_json, created_at FROM uploads WHERE upload_id = ?",
                (upload_id,),
            ).fetchone()
        if r is None:
            return None
        return {
            "upload_id": r["upload_id"],
            "filename": r["filename"],
            "content_sha256": r["content_sha256"],
            "row_count": r["row_count"],
            "payload": json.loads(r["payload_json"]),
            "created_at": r["created_at"],
        }

    def create_run(
        self,
        context_id: str | None,
        upload_id: str | None,
        input_hash: str,
        output_hash: str,
        explanation_hash: str | None,
        rules_bundle_hash: str | None,
        request_payload: dict[str, Any],
        response_payload: dict[str, Any],
    ) -> dict[str, Any]:
        run_id = f"run_{uuid.uuid4().hex[:12]}"
        now = _utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO evaluation_runs (
                    run_id, context_id, upload_id, input_hash, output_hash,
                    explanation_hash, rules_bundle_hash, request_json, response_json, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    context_id,
                    upload_id,
                    input_hash,
                    output_hash,
                    explanation_hash,
                    rules_bundle_hash,
                    json.dumps(request_payload, sort_keys=True),
                    json.dumps(response_payload, sort_keys=True),
                    now,
                ),
            )
        return {
            "run_id": run_id,
            "context_id": context_id,
            "upload_id": upload_id,
            "input_hash": input_hash,
            "output_hash": output_hash,
            "explanation_hash": explanation_hash,
            "rules_bundle_hash": rules_bundle_hash,
            "request": request_payload,
            "response": response_payload,
            "created_at": now,
        }

    def list_runs(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT run_id, context_id, upload_id, input_hash, output_hash,
                       explanation_hash, rules_bundle_hash, created_at
                FROM evaluation_runs
                ORDER BY created_at DESC
                """
            ).fetchall()
        return [dict(r) for r in rows]

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            r = conn.execute(
                """
                SELECT run_id, context_id, upload_id, input_hash, output_hash,
                       explanation_hash, rules_bundle_hash, request_json, response_json, created_at
                FROM evaluation_runs
                WHERE run_id = ?
                """,
                (run_id,),
            ).fetchone()
        if r is None:
            return None
        return {
            "run_id": r["run_id"],
            "context_id": r["context_id"],
            "upload_id": r["upload_id"],
            "input_hash": r["input_hash"],
            "output_hash": r["output_hash"],
            "explanation_hash": r["explanation_hash"],
            "rules_bundle_hash": r["rules_bundle_hash"],
            "request": json.loads(r["request_json"]),
            "response": json.loads(r["response_json"]),
            "created_at": r["created_at"],
        }

    def create_annotation(
        self,
        run_id: str,
        target_key: str,
        note: str,
        status_tag: str = "reviewed",
    ) -> dict[str, Any]:
        ann_id = f"ann_{uuid.uuid4().hex[:12]}"
        now = _utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO annotations (annotation_id, run_id, target_key, status_tag, note, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (ann_id, run_id, target_key, status_tag, note, now, now),
            )
        return {
            "annotation_id": ann_id,
            "run_id": run_id,
            "target_key": target_key,
            "status_tag": status_tag,
            "note": note,
            "created_at": now,
            "updated_at": now,
        }

    def list_annotations(self, run_id: str | None = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if run_id is not None:
                rows = conn.execute(
                    """
                    SELECT annotation_id, run_id, target_key, status_tag, note, created_at, updated_at
                    FROM annotations
                    WHERE run_id = ?
                    ORDER BY created_at DESC
                    """,
                    (run_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT annotation_id, run_id, target_key, status_tag, note, created_at, updated_at
                    FROM annotations
                    ORDER BY created_at DESC
                    """
                ).fetchall()
        return [dict(r) for r in rows]