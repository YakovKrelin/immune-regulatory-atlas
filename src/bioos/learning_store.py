"""SQLite persistence store and mixin for Phase 4 Learning Environment UI."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

LEARNING_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS learning_path_progress (
    learner_id TEXT NOT NULL,
    module_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'in_progress',
    completion_pct REAL NOT NULL DEFAULT 0.0,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (learner_id, module_id)
);

CREATE TABLE IF NOT EXISTS learning_quiz_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    learner_id TEXT NOT NULL,
    quiz_id TEXT NOT NULL,
    score REAL NOT NULL,
    max_score REAL NOT NULL,
    answers_json TEXT NOT NULL,
    submitted_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS learning_bookmarks (
    learner_id TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (learner_id, entity_type, entity_id)
);
"""


class LearningStore:
    """Isolated SQLite store for learner progress, quiz attempts, and bookmarks."""

    def __init__(self, db_path: str | Path) -> None:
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
            conn.executescript(LEARNING_SCHEMA_SQL)
            conn.commit()
        finally:
            conn.close()

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    def upsert_progress(
        self,
        learner_id: str,
        module_id: str,
        status: str,
        completion_pct: float,
    ) -> dict[str, Any]:
        clamped = max(0.0, min(100.0, float(completion_pct)))
        now = self._now_iso()
        conn = self._connect()
        try:
            conn.execute(
                """
                INSERT INTO learning_path_progress (learner_id, module_id, status, completion_pct, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(learner_id, module_id) DO UPDATE SET
                    status = excluded.status,
                    completion_pct = excluded.completion_pct,
                    updated_at = excluded.updated_at
                """,
                (learner_id, module_id, status, clamped, now),
            )
            conn.commit()
        finally:
            conn.close()
        return {
            "learner_id": learner_id,
            "module_id": module_id,
            "status": status,
            "completion_pct": clamped,
            "updated_at": now,
        }

    def list_progress(self, learner_id: str) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            rows = conn.execute(
                """
                SELECT learner_id, module_id, status, completion_pct, updated_at
                FROM learning_path_progress
                WHERE learner_id = ?
                ORDER BY module_id
                """,
                (learner_id,),
            ).fetchall()
            return [dict(row) for row in rows]
        finally:
            conn.close()

    def record_quiz_attempt(
        self,
        learner_id: str,
        quiz_id: str,
        score: float,
        max_score: float,
        answers: dict[str, Any],
    ) -> dict[str, Any]:
        now = self._now_iso()
        payload = json.dumps(answers, sort_keys=True)
        conn = self._connect()
        try:
            cur = conn.execute(
                """
                INSERT INTO learning_quiz_attempts (learner_id, quiz_id, score, max_score, answers_json, submitted_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (learner_id, quiz_id, float(score), float(max_score), payload, now),
            )
            conn.commit()
            attempt_id = cur.lastrowid
        finally:
            conn.close()
        return {
            "id": attempt_id,
            "learner_id": learner_id,
            "quiz_id": quiz_id,
            "score": float(score),
            "max_score": float(max_score),
            "submitted_at": now,
        }

    def toggle_bookmark(self, learner_id: str, entity_type: str, entity_id: str) -> dict[str, Any]:
        now = self._now_iso()
        conn = self._connect()
        try:
            existing = conn.execute(
                """
                SELECT 1 FROM learning_bookmarks
                WHERE learner_id = ? AND entity_type = ? AND entity_id = ?
                """,
                (learner_id, entity_type, entity_id),
            ).fetchone()
            if existing:
                conn.execute(
                    """
                    DELETE FROM learning_bookmarks
                    WHERE learner_id = ? AND entity_type = ? AND entity_id = ?
                    """,
                    (learner_id, entity_type, entity_id),
                )
                bookmarked = False
            else:
                conn.execute(
                    """
                    INSERT INTO learning_bookmarks (learner_id, entity_type, entity_id, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (learner_id, entity_type, entity_id, now),
                )
                bookmarked = True
            conn.commit()
        finally:
            conn.close()
        return {
            "learner_id": learner_id,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "bookmarked": bookmarked,
        }


class LearningStoreMixin:
    """Mixin for attaching a LearningStore instance to a workspace service."""

    learning_store: LearningStore
