from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class EvidenceItem:
    """Single scored observation within an evidence batch."""

    source_id: str
    score: float | None
    weight: float = 1.0

    def __post_init__(self) -> None:
        if not self.source_id.strip():
            raise ValueError("source_id must be a non-empty string")
        if not math.isfinite(self.weight) or self.weight <= 0.0:
            raise ValueError(f"weight must be a positive finite number, got {self.weight}")
        if self.score is not None and not math.isfinite(self.score):
            raise ValueError(f"score must be finite when provided, got {self.score}")


def summarize_batch(
    items: Iterable[EvidenceItem],
    min_weight: float = 0.0,
) -> tuple[float | None, int]:
    """Return (weighted_mean_score, measured_count) over items meeting min_weight."""
    if not math.isfinite(min_weight) or min_weight < 0.0:
        raise ValueError(f"min_weight must be non-negative and finite, got {min_weight}")

    weighted_sum = 0.0
    total_weight = 0.0
    measured_count = 0

    for item in items:
        if item.weight < min_weight:
            continue
        if item.score is None:
            continue
        weighted_sum += item.score * item.weight
        total_weight += item.weight
        measured_count += 1

    if measured_count == 0:
        return None, 0

    return weighted_sum / total_weight, measured_count