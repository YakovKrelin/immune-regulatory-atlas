"""FastAPI router scaffold for Phase 5 Discovery Layer."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from .discovery_store import ALLOWED_DOMAINS, DiscoveryStore
from .discovery_payload_guard import validate_pharma_payload
from .clinical_trials_connector import normalize_and_dedup_clinical_trials
from .patents_connector import normalize_and_dedup_patents
from .datasets_connector import normalize_and_dedup_datasets
from .knowledge_gaps_connector import normalize_and_dedup_knowledge_gaps
from .retractions_connector import normalize_and_dedup_retractions
from .publications_connector import normalize_and_dedup_publications

router = APIRouter(prefix="/api/discovery", tags=["discovery-phase5"])

DEFAULT_DB_PATH = Path("data/discovery_phase5.sqlite3")
_store: Optional[DiscoveryStore] = None


def get_store(db_path: Optional[Path] = None) -> DiscoveryStore:
    global _store
    if db_path is not None:
        return DiscoveryStore(db_path)
    if _store is None:
        _store = DiscoveryStore(DEFAULT_DB_PATH)
    return _store


class DiscoveryRecordIn(BaseModel):
    record_id: str = Field(..., min_length=1)
    domain: str
    provider: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    external_id: str = Field(..., min_length=1)
    axis_tags: list[str] = Field(default_factory=list)
    has_perturbation: bool = False
    retraction_status: str = "none"
    payload: Dict[str, Any] = Field(default_factory=dict)


@router.get("/health")
def discovery_health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "phase": "phase5",
        "domains": list(ALLOWED_DOMAINS),
    }


@router.get("/records")
def list_discovery_records(domain: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    if domain is not None and domain not in ALLOWED_DOMAINS:
        raise HTTPException(status_code=400, detail=f"Invalid domain: {domain}")
    store = get_store()
    items = store.list_records(domain=domain)
    return {"count": len(items), "items": items}


@router.post("/records")
def upsert_discovery_record(body: DiscoveryRecordIn) -> Dict[str, Any]:
    if body.domain not in ALLOWED_DOMAINS:
        raise HTTPException(status_code=400, detail=f"Invalid domain: {body.domain}")
    try:
        validate_pharma_payload(body.payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    store = get_store()
    saved = store.upsert_record(body.model_dump())
    return {"status": "saved", "record": saved}

# --- v135 publications connector guard ---
def _apply_publications_connector_guard(payload: dict) -> dict:
    domain = str(payload.get("domain") or "").strip().lower()
    if domain != "publications":
        return payload
    records = payload.get("records")
    if isinstance(records, list) and records:
        normalized = normalize_and_dedup_publications(records)
        payload = dict(payload)
        payload["records"] = [r.__dict__ for r in normalized]
    elif "pmid" in payload:
        normalized = normalize_and_dedup_publications([payload])
        payload = dict(payload)
        payload["normalized_publication"] = normalized[0].__dict__
    return payload
# --- v135 all-6 pharma connectors guard ---
_PHARMA_CONNECTOR_DISPATCH = {
    "publications": ("records", "pmid", "normalized_publication", normalize_and_dedup_publications),
    "clinical_trials": ("records", "nct_id", "normalized_clinical_trial", normalize_and_dedup_clinical_trials),
    "patents": ("records", "patent_number", "normalized_patent", normalize_and_dedup_patents),
    "datasets": ("records", "accession_id", "normalized_dataset", normalize_and_dedup_datasets),
    "knowledge_gaps": ("records", "gap_id", "normalized_knowledge_gap", normalize_and_dedup_knowledge_gaps),
    "retractions": ("records", "retraction_id", "normalized_retraction", normalize_and_dedup_retractions),
}

def _apply_pharma_connector_guard(payload: dict) -> dict:
    domain = str(payload.get("domain") or "").strip().lower()
    spec = _PHARMA_CONNECTOR_DISPATCH.get(domain)
    if spec is None:
        return payload
    list_key, id_key, single_key, normalizer = spec
    records = payload.get(list_key)
    if isinstance(records, list) and records:
        normalized = normalizer(records)
        out = dict(payload)
        out[list_key] = [r.__dict__ for r in normalized]
        return out
    if id_key in payload or (domain == "retractions" and "pmid" in payload):
        normalized = normalizer([payload])
        out = dict(payload)
        out[single_key] = normalized[0].__dict__
        return out
    return payload

def _run_pharma_connector_guard_or_422(payload: dict) -> dict:
    try:
        return _apply_pharma_connector_guard(payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
