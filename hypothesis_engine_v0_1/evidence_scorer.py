from __future__ import annotations

from collections.abc import Iterable

from hypothesis_engine_v0_1.evidence_record import EvidenceRecord


def compute_weighted_evidence(records: Iterable[EvidenceRecord]) -> float:
    """Return weighted evidence support across measured or conflicting records."""
    total = 0.0
    for record in records:
        if record.signal_state == "NOT_MEASURED":
            continue
        weight = record.confidence if record.score is None else record.score * record.confidence
        total += weight
    return total