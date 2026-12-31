from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

from src.bioos.discovery_payload_guard import validate_pharma_payload


@dataclass(frozen=True)
class RetractionRecord:
    retraction_id: str
    pmid: str
    reason: str = "unspecified"
    source: str = "retraction_watch"
    modality: str = "small_molecule"


def normalize_and_dedup_retractions(
    raw_records: Iterable[dict[str, Any]],
) -> list[RetractionRecord]:
    deduped: dict[str, RetractionRecord] = {}
    for item in raw_records:
        validate_pharma_payload(item)
        pmid = str(item.get("pmid", "")).strip()
        retraction_id = str(item.get("retraction_id", "") or f"PMID:{pmid}").strip().upper()
        if not retraction_id or retraction_id == "PMID:":
            raise ValueError("Retraction record missing retraction_id and pmid")
        record = RetractionRecord(
            retraction_id=retraction_id,
            pmid=pmid,
            reason=str(item.get("reason", "unspecified")).strip().lower() or "unspecified",
            source=str(item.get("source", "retraction_watch")).strip() or "retraction_watch",
            modality=str(item.get("modality", "small_molecule")).strip() or "small_molecule",
        )
        deduped[retraction_id] = record
    return list(deduped.values())
