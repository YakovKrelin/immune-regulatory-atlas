from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

from src.bioos.discovery_payload_guard import validate_pharma_payload


@dataclass(frozen=True)
class PatentRecord:
    patent_number: str
    title: str
    assignee: str = ""
    source: str = "uspto_patentsview"
    modality: str = "small_molecule"


def normalize_and_dedup_patents(
    raw_records: Iterable[dict[str, Any]],
) -> list[PatentRecord]:
    deduped: dict[str, PatentRecord] = {}
    for item in raw_records:
        validate_pharma_payload(item)
        patent_number = str(item.get("patent_number", "")).strip().upper().replace("-", "")
        if not patent_number:
            raise ValueError("Patent record missing patent_number")
        record = PatentRecord(
            patent_number=patent_number,
            title=str(item.get("title", "")).strip(),
            assignee=str(item.get("assignee", "")).strip(),
            source=str(item.get("source", "uspto_patentsview")).strip() or "uspto_patentsview",
            modality=str(item.get("modality", "small_molecule")).strip() or "small_molecule",
        )
        deduped[patent_number] = record
    return list(deduped.values())
