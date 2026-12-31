from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

from src.bioos.discovery_payload_guard import validate_pharma_payload


@dataclass(frozen=True)
class DatasetRecord:
    accession_id: str
    title: str
    assay_type: str = "bulk_rnaseq"
    source: str = "geo_arrayexpress"
    modality: str = "small_molecule"


def normalize_and_dedup_datasets(
    raw_records: Iterable[dict[str, Any]],
) -> list[DatasetRecord]:
    deduped: dict[str, DatasetRecord] = {}
    for item in raw_records:
        validate_pharma_payload(item)
        accession_id = str(item.get("accession_id", "")).strip().upper()
        if not accession_id:
            raise ValueError("Dataset record missing accession_id")
        record = DatasetRecord(
            accession_id=accession_id,
            title=str(item.get("title", "")).strip(),
            assay_type=str(item.get("assay_type", "bulk_rnaseq")).strip().lower() or "bulk_rnaseq",
            source=str(item.get("source", "geo_arrayexpress")).strip() or "geo_arrayexpress",
            modality=str(item.get("modality", "small_molecule")).strip() or "small_molecule",
        )
        deduped[accession_id] = record
    return list(deduped.values())
