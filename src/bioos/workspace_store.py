from __future__ import annotations

from contextlib import contextmanager
import json
import sqlite3
from uuid import uuid4
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class WorkspaceStorePhase3Mixin:
    def create_experiment_plan(
        self,
        run_id: str,
        context_id: str | None,
        strategy: str,
        plan_sha256: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        plan_id = f"plan_{uuid4().hex[:12]}"
        now = _utc_now_iso()
        serialized = json.dumps(payload, sort_keys=True)
        with self._connection() as conn:
            conn.execute(
                """
                INSERT INTO experiment_plans (
                    plan_id, run_id, context_id, strategy, plan_sha256, payload_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (plan_id, run_id, context_id, strategy, plan_sha256, serialized, now),
            )
        return {
            "plan_id": plan_id,
            "run_id": run_id,
            "context_id": context_id,
            "strategy": strategy,
            "plan_sha256": plan_sha256,
            "payload": payload,
            "created_at": now,
        }

    def list_experiment_plans(self, run_id: str | None = None) -> list[dict[str, Any]]:
        query = (
            "SELECT plan_id, run_id, context_id, strategy, plan_sha256, payload_json, created_at "
            "FROM experiment_plans"
        )
        params: tuple[Any, ...] = ()
        if run_id is not None:
            query += " WHERE run_id = ?"
            params = (run_id,)
        query += " ORDER BY created_at DESC"
        with self._connection() as conn:
            rows = conn.execute(query, params).fetchall()
        return [
            {
                "plan_id": r["plan_id"],
                "run_id": r["run_id"],
                "context_id": r["context_id"],
                "strategy": r["strategy"],
                "plan_sha256": r["plan_sha256"],
                "payload": json.loads(r["payload_json"]),
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def create_uncertainty_sweep(
        self,
        run_id: str,
        mode: str,
        rules_bundle_hash: str,
        snapshot_sha256: str | None,
        summary: dict[str, Any],
    ) -> dict[str, Any]:
        sweep_id = f"sweep_{uuid4().hex[:12]}"
        now = _utc_now_iso()
        serialized = json.dumps(summary, sort_keys=True)
        with self._connection() as conn:
            conn.execute(
                """
                INSERT INTO uncertainty_sweeps (
                    sweep_id, run_id, mode, rules_bundle_hash, snapshot_sha256, summary_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (sweep_id, run_id, mode, rules_bundle_hash, snapshot_sha256, serialized, now),
            )
        return {
            "sweep_id": sweep_id,
            "run_id": run_id,
            "mode": mode,
            "rules_bundle_hash": rules_bundle_hash,
            "snapshot_sha256": snapshot_sha256,
            "summary": summary,
            "created_at": now,
        }

    def list_uncertainty_sweeps(self, run_id: str) -> list[dict[str, Any]]:
        with self._connection() as conn:
            rows = conn.execute(
                """
                SELECT sweep_id, run_id, mode, rules_bundle_hash, snapshot_sha256, summary_json, created_at
                FROM uncertainty_sweeps
                WHERE run_id = ?
                ORDER BY created_at DESC
                """,
                (run_id,),
            ).fetchall()
        return [
            {
                "sweep_id": r["sweep_id"],
                "run_id": r["run_id"],
                "mode": r["mode"],
                "rules_bundle_hash": r["rules_bundle_hash"],
                "snapshot_sha256": r["snapshot_sha256"],
                "summary": json.loads(r["summary_json"]),
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def create_report_export(
        self,
        run_id: str,
        export_format: str,
        content_sha256: str,
        snapshot_sha256: str | None,
        artifact_path: str | None,
        manifest: dict[str, Any],
    ) -> dict[str, Any]:
        export_id = f"exp_{uuid4().hex[:12]}"
        now = _utc_now_iso()
        serialized = json.dumps(manifest, sort_keys=True)
        with self._connection() as conn:
            conn.execute(
                """
                INSERT INTO report_exports (
                    export_id, run_id, format, content_sha256, snapshot_sha256,
                    artifact_path, manifest_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    export_id,
                    run_id,
                    export_format,
                    content_sha256,
                    snapshot_sha256,
                    artifact_path,
                    serialized,
                    now,
                ),
            )
        return {
            "export_id": export_id,
            "run_id": run_id,
            "format": export_format,
            "content_sha256": content_sha256,
            "snapshot_sha256": snapshot_sha256,
            "artifact_path": artifact_path,
            "manifest": manifest,
            "created_at": now,
        }

    def get_report_export(self, export_id: str) -> dict[str, Any] | None:
        with self._connection() as conn:
            row = conn.execute(
                """
                SELECT export_id, run_id, format, content_sha256, snapshot_sha256,
                       artifact_path, manifest_json, created_at
                FROM report_exports
                WHERE export_id = ?
                """,
                (export_id,),
            ).fetchone()
        if row is None:
            return None
        return {
            "export_id": row["export_id"],
            "run_id": row["run_id"],
            "format": row["format"],
            "content_sha256": row["content_sha256"],
            "snapshot_sha256": row["snapshot_sha256"],
            "artifact_path": row["artifact_path"],
            "manifest": json.loads(row["manifest_json"]),
            "created_at": row["created_at"],
        }


class WorkspaceStore(WorkspaceStorePhase3Mixin):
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

    @contextmanager
    def _connection(self):
        conn = self._connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def close(self) -> None:
        conn = getattr(self, "_conn", None)
        if conn is not None:
            conn.close()
            self._conn = None

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _init_db(self) -> None:
        with self._connection() as conn:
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
                CREATE TABLE IF NOT EXISTS experiment_plans (
                    plan_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    context_id TEXT,
                    strategy TEXT NOT NULL,
                    plan_sha256 TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (run_id) REFERENCES evaluation_runs(run_id)
                );
                CREATE TABLE IF NOT EXISTS uncertainty_sweeps (
                    sweep_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    rules_bundle_hash TEXT NOT NULL,
                    snapshot_sha256 TEXT,
                    summary_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (run_id) REFERENCES evaluation_runs(run_id)
                );
                CREATE TABLE IF NOT EXISTS report_exports (
                    export_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    format TEXT NOT NULL,
                    content_sha256 TEXT NOT NULL,
                    snapshot_sha256 TEXT,
                    artifact_path TEXT,
                    manifest_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (run_id) REFERENCES evaluation_runs(run_id)
                );
                CREATE INDEX IF NOT EXISTS idx_experiment_plans_run_id ON experiment_plans(run_id);
                CREATE INDEX IF NOT EXISTS idx_uncertainty_sweeps_run_id ON uncertainty_sweeps(run_id);
                CREATE INDEX IF NOT EXISTS idx_report_exports_run_id ON report_exports(run_id);
                """
            )

    def create_context(self, name: str, payload: dict[str, Any]) -> dict[str, Any]:
        ctx_id = f"ctx_{uuid.uuid4().hex[:12]}"
        now = _utc_now_iso()
        with self._connection() as conn:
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
        with self._connection() as conn:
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
        with self._connection() as conn:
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
        with self._connection() as conn:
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
        with self._connection() as conn:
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
        with self._connection() as conn:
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
        with self._connection() as conn:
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
        with self._connection() as conn:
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
        with self._connection() as conn:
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
        with self._connection() as conn:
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
        with self._connection() as conn:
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
