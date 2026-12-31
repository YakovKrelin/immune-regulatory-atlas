from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

from src.bioos.discovery_payload_guard import validate_pharma_payload


@dataclass(frozen=True)
class PublicationRecord:
    pmid: str
    title: str
    source: str = "pubmed"
    modality: str = "small_molecule"


def normalize_and_dedup_publications(
    raw_records: Iterable[dict[str, Any]],
) -> list[PublicationRecord]:
    deduped: dict[str, PublicationRecord] = {}
    for item in raw_records:
        validate_pharma_payload(item)
        pmid = str(item.get("pmid", "")).strip()
        if not pmid:
            raise ValueError("Publication record missing pmid")
        record = PublicationRecord(
            pmid=pmid,
            title=str(item.get("title", "")).strip(),
            source=str(item.get("source", "pubmed")).strip() or "pubmed",
            modality=str(item.get("modality", "small_molecule")).strip() or "small_molecule",
        )
        deduped[pmid] = record
    return list(deduped.values())
