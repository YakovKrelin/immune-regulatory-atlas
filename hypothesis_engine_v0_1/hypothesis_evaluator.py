from __future__ import annotations

from collections.abc import Iterable

from hypothesis_engine_v0_1.evidence_record import EvidenceRecord
from hypothesis_engine_v0_1.evidence_scorer import compute_weighted_evidence


def evaluate_hypothesis_support(
    records: Iterable[EvidenceRecord],
    min_support_threshold: float = 0.0,
) -> tuple[float, bool]:
    """Compute weighted support across evidence records and check threshold satisfaction."""
    if min_support_threshold < 0.0:
        raise ValueError("min_support_threshold must be non-negative")
    support_score = compute_weighted_evidence(records)
    return support_score, support_score >= min_support_threshold