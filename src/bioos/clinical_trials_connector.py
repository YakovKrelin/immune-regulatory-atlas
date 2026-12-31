from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

from src.bioos.discovery_payload_guard import validate_pharma_payload


@dataclass(frozen=True)
class ClinicalTrialRecord:
    nct_id: str
    title: str
    phase: str = "PHASE_NA"
    source: str = "clinicaltrials_gov"
    modality: str = "small_molecule"


def normalize_and_dedup_clinical_trials(
    raw_records: Iterable[dict[str, Any]],
) -> list[ClinicalTrialRecord]:
    deduped: dict[str, ClinicalTrialRecord] = {}
    for item in raw_records:
        validate_pharma_payload(item)
        nct_id = str(item.get("nct_id", "")).strip().upper()
        if not nct_id:
            raise ValueError("Clinical trial record missing nct_id")
        record = ClinicalTrialRecord(
            nct_id=nct_id,
            title=str(item.get("title", "")).strip(),
            phase=str(item.get("phase", "PHASE_NA")).strip().upper() or "PHASE_NA",
            source=str(item.get("source", "clinicaltrials_gov")).strip() or "clinicaltrials_gov",
            modality=str(item.get("modality", "small_molecule")).strip() or "small_molecule",
        )
        deduped[nct_id] = record
    return list(deduped.values())
