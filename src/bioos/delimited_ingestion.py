from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field


ALLOWED_DIRECTIONS = {"up", "down", "unchanged", "ambiguous", "not_measured"}

DIRECTION_ALIASES = {
    "up": "up",
    "increase": "up",
    "increased": "up",
    "elevated": "up",
    "upregulated": "up",
    "down": "down",
    "decrease": "down",
    "decreased": "down",
    "reduced": "down",
    "downregulated": "down",
    "unchanged": "unchanged",
    "no_change": "unchanged",
    "neutral": "unchanged",
    "ambiguous": "ambiguous",
    "conflict": "ambiguous",
    "conflicting": "ambiguous",
    "not_measured": "not_measured",
    "unmeasured": "not_measured",
    "na": "not_measured",
    "n/a": "not_measured",
}


class DelimitedObservationIngestRequest(BaseModel):
    dataset_id: str | None = Field(default=None, min_length=1)
    dataset_name: str | None = Field(default=None, min_length=1)
    content: str = Field(..., min_length=1)
    format: str = Field(default="auto", description="auto | csv | tsv")
    default_assay: str = Field(default="unspecified_assay", min_length=1)
    default_measurement_level: str = Field(default="NOT_MEASURED", min_length=1)


def detect_delimiter(content: str, fmt: str) -> str:
    normalized_fmt = (fmt or "auto").strip().lower()
    if normalized_fmt == "tsv":
        return "\t"
    if normalized_fmt == "csv":
        return ","
    if normalized_fmt != "auto":
        raise ValueError(f"Unsupported format {fmt!r}; expected 'auto', 'csv', or 'tsv'.")

    first_line = ""
    for line in content.splitlines():
        if line.strip():
            first_line = line
            break

    if "\t" in first_line and "," not in first_line:
        return "\t"
    if "," in first_line:
        return ","
    if "\t" in content:
        return "\t"
    return ","


def normalize_direction(raw_value: Any) -> str:
    if raw_value is None:
        return "not_measured"
    cleaned = str(raw_value).strip().lower()
    if not cleaned:
        return "not_measured"
    if cleaned in DIRECTION_ALIASES:
        return DIRECTION_ALIASES[cleaned]
    raise ValueError(f"Invalid observation direction {raw_value!r}.")


def parse_delimited_observations(
    content: str,
    fmt: str = "auto",
    default_assay: str = "unspecified_assay",
    default_measurement_level: str = "NOT_MEASURED",
) -> tuple[str, list[dict[str, Any]]]:
    clean_text = content.lstrip("\ufeff")
    if not clean_text.strip():
        raise ValueError("Delimited payload is empty.")

    delimiter = detect_delimiter(clean_text, fmt)
    reader = csv.DictReader(io.StringIO(clean_text), delimiter=delimiter)
    if not reader.fieldnames:
        raise ValueError("Delimited payload is missing a header row.")

    normalized_headers = {
        (h or "").strip().lower(): (h or "").strip()
        for h in reader.fieldnames
    }
    if "entity" not in normalized_headers:
        raise ValueError("Delimited payload must include an 'entity' column.")

    observations: list[dict[str, Any]] = []
    for row_idx, raw_row in enumerate(reader, start=1):
        if not isinstance(raw_row, dict):
            continue
        row_map = {
            (k or "").strip().lower(): (v.strip() if isinstance(v, str) else v)
            for k, v in raw_row.items()
        }
        if all(val is None or str(val).strip() == "" for val in row_map.values()):
            continue

        entity_val = row_map.get("entity")
        if entity_val is None or str(entity_val).strip() == "":
            raise ValueError(f"Row {row_idx} is missing required 'entity' value.")

        obs_id_raw = row_map.get("observation_id") or row_map.get("id")
        obs_id = str(obs_id_raw).strip() if obs_id_raw else f"obs_row_{row_idx:04d}"

        assay_raw = row_map.get("assay")
        assay = str(assay_raw).strip() if assay_raw else default_assay

        level_raw = row_map.get("measurement_level") or row_map.get("level")
        measurement_level = str(level_raw).strip() if level_raw else default_measurement_level

        direction_raw = row_map.get("direction") or row_map.get("polarity")
        direction = normalize_direction(direction_raw)

        obs_record: dict[str, Any] = {
            "observation_id": obs_id,
            "entity": str(entity_val).strip(),
            "assay": assay,
            "measurement_level": measurement_level,
            "direction": direction,
        }

        for extra_col in ("context_key", "tissue", "cell_type", "condition", "source", "confidence"):
            extra_val = row_map.get(extra_col)
            if extra_val is not None and str(extra_val).strip() != "":
                obs_record[extra_col] = str(extra_val).strip()

        observations.append(obs_record)

    if not observations:
        raise ValueError("Delimited payload contained no valid observation rows.")

    resolved_format = "tsv" if delimiter == "\t" else "csv"
    return resolved_format, observations


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve_db_path(request: Request | None = None) -> Path:
    if request is not None:
        for attr_name in ("workspace_store", "store"):
            candidate_store = getattr(request.app.state, attr_name, None)
            if candidate_store is not None:
                for path_attr in ("db_path", "path", "sqlite_path"):
                    val = getattr(candidate_store, path_attr, None)
                    if val:
                        return Path(val)

    env_db = os.environ.get("BIOOS_WORKSPACE_DB") or os.environ.get("WORKSPACE_DB_PATH")
    if env_db:
        return Path(env_db)

    repo_root = Path(__file__).resolve().parents[2]
    default_db = repo_root / "data" / "workspace" / "phase3_workspace.sqlite3"
    default_db.parent.mkdir(parents=True, exist_ok=True)
    return default_db


def _get_store_or_connection(request: Request | None = None) -> tuple[Any | None, sqlite3.Connection]:
    if request is not None:
        for attr_name in ("workspace_store", "store"):
            candidate_store = getattr(request.app.state, attr_name, None)
            if candidate_store is not None:
                for path_attr in ("db_path", "path", "sqlite_path"):
                    val = getattr(candidate_store, path_attr, None)
                    if val:
                        p = Path(val)
                        p.parent.mkdir(parents=True, exist_ok=True)
                        conn = sqlite3.connect(str(p))
                        conn.row_factory = sqlite3.Row
                        return candidate_store, conn

    db_path = _resolve_db_path(request)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return None, conn


def _ensure_tables(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS workspace_datasets (
            dataset_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            source_format TEXT NOT NULL,
            created_at_utc TEXT NOT NULL,
            updated_at_utc TEXT NOT NULL,
            payload_sha256 TEXT NOT NULL,
            observation_count INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS workspace_observations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            dataset_id TEXT NOT NULL,
            observation_id TEXT NOT NULL,
            entity TEXT NOT NULL,
            assay TEXT NOT NULL,
            measurement_level TEXT NOT NULL,
            direction TEXT NOT NULL,
            record_json TEXT NOT NULL,
            ingested_at_utc TEXT NOT NULL,
            FOREIGN KEY (dataset_id) REFERENCES workspace_datasets(dataset_id)
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_workspace_observations_dataset_id ON workspace_observations(dataset_id)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_workspace_observations_entity ON workspace_observations(entity)"
    )
    conn.commit()


def persist_observations_to_store(
    *,
    dataset_id: str | None,
    dataset_name: str | None,
    source_format: str,
    raw_content: str,
    observations: list[dict[str, Any]],
    request: Request | None = None,
) -> dict[str, Any]:
    now_iso = _utc_now_iso()
    payload_hash = hashlib.sha256(raw_content.encode("utf-8")).hexdigest()
    resolved_dataset_id = (
        dataset_id.strip()
        if dataset_id and dataset_id.strip()
        else f"ds_delimited_{payload_hash[:12]}"
    )
    resolved_name = (
        dataset_name.strip()
        if dataset_name and dataset_name.strip()
        else resolved_dataset_id
    )

    store, conn = _get_store_or_connection(request)
    try:
        _ensure_tables(conn)

        existing = conn.execute(
            "SELECT dataset_id, name, observation_count FROM workspace_datasets WHERE dataset_id = ?",
            (resolved_dataset_id,),
        ).fetchone()

        if existing is None:
            conn.execute(
                """
                INSERT INTO workspace_datasets (
                    dataset_id, name, source_format, created_at_utc, updated_at_utc, payload_sha256, observation_count
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    resolved_dataset_id,
                    resolved_name,
                    source_format,
                    now_iso,
                    now_iso,
                    payload_hash,
                    len(observations),
                ),
            )
        else:
            new_count = int(existing["observation_count"]) + len(observations)
            conn.execute(
                """
                UPDATE workspace_datasets
                SET updated_at_utc = ?, payload_sha256 = ?, observation_count = ?
                WHERE dataset_id = ?
                """,
                (now_iso, payload_hash, new_count, resolved_dataset_id),
            )

        persisted_rows: list[dict[str, Any]] = []
        for obs in observations:
            obs_id = str(obs["observation_id"])
            entity = str(obs["entity"])
            assay = str(obs["assay"])
            m_level = str(obs["measurement_level"])
            direction = str(obs["direction"])
            record_obj = {
                **obs,
                "dataset_id": resolved_dataset_id,
                "ingested_at_utc": now_iso,
            }
            conn.execute(
                """
                INSERT INTO workspace_observations (
                    dataset_id, observation_id, entity, assay, measurement_level, direction, record_json, ingested_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    resolved_dataset_id,
                    obs_id,
                    entity,
                    assay,
                    m_level,
                    direction,
                    json.dumps(record_obj, ensure_ascii=False),
                    now_iso,
                ),
            )
            persisted_rows.append(record_obj)

        conn.commit()

        # Also mirror into WorkspaceStore if it exposes a compatible helper
        if store is not None:
            for helper_name in ("save_observations", "add_observations", "record_observations"):
                fn = getattr(store, helper_name, None)
                if callable(fn):
                    try:
                        fn(resolved_dataset_id, persisted_rows)
                    except TypeError:
                        pass
                    break

        total_in_dataset = int(
            conn.execute(
                "SELECT COUNT(*) AS cnt FROM workspace_observations WHERE dataset_id = ?",
                (resolved_dataset_id,),
            ).fetchone()["cnt"]
        )

        return {
            "dataset_id": resolved_dataset_id,
            "dataset_name": resolved_name,
            "persisted_count": len(persisted_rows),
            "total_dataset_observations": total_in_dataset,
            "payload_sha256": payload_hash,
            "persisted_at_utc": now_iso,
            "observations": persisted_rows,
        }
    finally:
        conn.close()


def query_persisted_observations(
    *,
    dataset_id: str | None = None,
    entity: str | None = None,
    limit: int = 200,
    request: Request | None = None,
) -> list[dict[str, Any]]:
    _, conn = _get_store_or_connection(request)
    try:
        _ensure_tables(conn)
        clauses: list[str] = []
        params: list[Any] = []

        if dataset_id:
            clauses.append("dataset_id = ?")
            params.append(dataset_id.strip())
        if entity:
            clauses.append("LOWER(entity) = LOWER(?)")
            params.append(entity.strip())

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = (
            f"SELECT record_json FROM workspace_observations "
            f"{where_sql} ORDER BY id ASC LIMIT ?"
        )
        params.append(int(limit))

        rows = conn.execute(sql, params).fetchall()
        results: list[dict[str, Any]] = []
        for r in rows:
            try:
                results.append(json.loads(r["record_json"]))
            except Exception:
                continue
        return results
    finally:
        conn.close()


ingest_router = APIRouter(prefix="/v0.1/workspace", tags=["workspace-ingestion"])


@ingest_router.post("/observations/ingest-delimited")
def ingest_delimited_observations(
    payload: DelimitedObservationIngestRequest,
    request: Request,
) -> dict[str, Any]:
    try:
        resolved_format, observations = parse_delimited_observations(
            content=payload.content,
            fmt=payload.format,
            default_assay=payload.default_assay,
            default_measurement_level=payload.default_measurement_level,
        )
        persisted = persist_observations_to_store(
            dataset_id=payload.dataset_id,
            dataset_name=payload.dataset_name,
            source_format=resolved_format,
            raw_content=payload.content,
            observations=observations,
            request=request,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return {
        "status": "ingested_and_persisted",
        "dataset_id": persisted["dataset_id"],
        "dataset_name": persisted["dataset_name"],
        "format": resolved_format,
        "observation_count": persisted["persisted_count"],
        "total_dataset_observations": persisted["total_dataset_observations"],
        "payload_sha256": persisted["payload_sha256"],
        "persisted_at_utc": persisted["persisted_at_utc"],
        "observations": persisted["observations"],
    }


@ingest_router.get("/observations")
def list_workspace_observations(
    request: Request,
    dataset_id: str | None = Query(default=None),
    entity: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=2000),
) -> dict[str, Any]:
    items = query_persisted_observations(
        dataset_id=dataset_id,
        entity=entity,
        limit=limit,
        request=request,
    )
    return {
        "dataset_id": dataset_id,
        "entity": entity,
        "observation_count": len(items),
        "observations": items,
    }


@ingest_router.get("/datasets/{dataset_id}/observations")
def list_dataset_observations(
    dataset_id: str,
    request: Request,
    entity: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=2000),
) -> dict[str, Any]:
    items = query_persisted_observations(
        dataset_id=dataset_id,
        entity=entity,
        limit=limit,
        request=request,
    )
    return {
        "dataset_id": dataset_id,
        "entity": entity,
        "observation_count": len(items),
        "observations": items,
    }

# --- Dataset Observation Hydration for Hypothesis Runs ---
def hydrate_engine_input_with_dataset(
    engine_input: dict[str, Any] | None,
    dataset_id: str | None = None,
    request: Request | None = None,
    limit: int = 500,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    base_input: dict[str, Any] = dict(engine_input) if isinstance(engine_input, dict) else {}
    resolved_dataset_id = (
        dataset_id.strip()
        if isinstance(dataset_id, str) and dataset_id.strip()
        else (
            str(base_input.get("dataset_id")).strip()
            if isinstance(base_input.get("dataset_id"), str) and str(base_input.get("dataset_id")).strip()
            else None
        )
    )

    existing_obs = base_input.get("observations")
    has_explicit_obs = isinstance(existing_obs, list) and len(existing_obs) > 0

    loaded_obs: list[dict[str, Any]] = []
    if resolved_dataset_id and not has_explicit_obs:
        loaded_obs = query_persisted_observations(
            dataset_id=resolved_dataset_id,
            limit=limit,
            request=request,
        )
        base_input["observations"] = loaded_obs
    elif has_explicit_obs:
        base_input["observations"] = list(existing_obs)
    else:
        base_input.setdefault("observations", [])

    if resolved_dataset_id:
        base_input["dataset_id"] = resolved_dataset_id

    return base_input, loaded_obs

# --- Dataset Provenance Builder for Run Responses ---
def build_dataset_provenance(
    dataset_id: str | None,
    loaded_observations: list[dict[str, Any]],
    request: Request | None = None,
) -> dict[str, Any]:
    obs_list = list(loaded_observations or [])
    obs_ids = [
        str(o.get("observation_id"))
        for o in obs_list
        if isinstance(o, dict) and o.get("observation_id") is not None
    ]
    entities = sorted({
        str(o.get("entity")).strip()
        for o in obs_list
        if isinstance(o, dict) and str(o.get("entity", "")).strip()
    })

    payload_sha256: str | None = None
    dataset_name: str | None = None
    source_format: str | None = None

    if dataset_id:
        _, conn = _get_store_or_connection(request)
        try:
            _ensure_tables(conn)
            row = conn.execute(
                "SELECT name, source_format, payload_sha256 FROM workspace_datasets WHERE dataset_id = ?",
                (dataset_id.strip(),),
            ).fetchone()
            if row is not None:
                dataset_name = row["name"]
                source_format = row["source_format"]
                payload_sha256 = row["payload_sha256"]
        finally:
            conn.close()

    return {
        "source_type": "workspace_dataset",
        "dataset_id": dataset_id,
        "dataset_name": dataset_name or dataset_id,
        "source_format": source_format,
        "payload_sha256": payload_sha256,
        "loaded_observation_count": len(obs_list),
        "observation_ids": obs_ids,
        "entities": entities,
        "hydrated_at_utc": _utc_now_iso(),
    }

