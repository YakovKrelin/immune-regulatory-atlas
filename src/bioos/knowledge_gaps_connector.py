from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

from src.bioos.discovery_payload_guard import validate_pharma_payload


@dataclass(frozen=True)
class KnowledgeGapRecord:
    gap_id: str
    title: str
    axis_tag: str = "unassigned"
    source: str = "atlas_gap_engine"
    modality: str = "small_molecule"


def normalize_and_dedup_knowledge_gaps(
    raw_records: Iterable[dict[str, Any]],
) -> list[KnowledgeGapRecord]:
    deduped: dict[str, KnowledgeGapRecord] = {}
    for item in raw_records:
        validate_pharma_payload(item)
        gap_id = str(item.get("gap_id", "")).strip().upper()
        if not gap_id:
            raise ValueError("Knowledge gap record missing gap_id")
        record = KnowledgeGapRecord(
            gap_id=gap_id,
            title=str(item.get("title", "")).strip(),
            axis_tag=str(item.get("axis_tag", "unassigned")).strip().lower() or "unassigned",
            source=str(item.get("source", "atlas_gap_engine")).strip() or "atlas_gap_engine",
            modality=str(item.get("modality", "small_molecule")).strip() or "small_molecule",
        )
        deduped[gap_id] = record
    return list(deduped.values())
