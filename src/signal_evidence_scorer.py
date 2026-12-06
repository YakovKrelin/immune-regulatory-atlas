"""Evidence scoring helpers for immune regulatory signals."""

from __future__ import annotations

from collections.abc import Iterable


def score_evidence_weights(
    weights: Iterable[float],
    min_weight: float = 0.0,
    max_weight: float = 1.0,
    high_confidence_cutoff: float = 0.7,
) -> dict[str, object]:
    """Compute bounded aggregate weight and confidence tier from evidence weights."""
    if min_weight > max_weight:
        raise ValueError("min_weight must not exceed max_weight.")
    if not (min_weight <= high_confidence_cutoff <= max_weight):
        raise ValueError("high_confidence_cutoff must lie within [min_weight, max_weight].")

    validated: list[float] = []
    for raw in weights:
        val = float(raw)
        if val < min_weight or val > max_weight:
            raise ValueError(f"Weight {val} outside [{min_weight}, {max_weight}].")
        validated.append(val)

    total = len(validated)
    if total == 0:
        return {
            "count": 0,
            "mean": 0.0,
            "high_confidence_count": 0,
            "tier": "NONE",
        }

    high_count = sum(1 for item in validated if item >= high_confidence_cutoff)
    mean_val = sum(validated) / total

    if high_count == total:
        tier = "HIGH"
    elif high_count > 0:
        tier = "MIXED"
    else:
        tier = "LOW"

    return {
        "count": total,
        "mean": round(mean_val, 6),
        "high_confidence_count": high_count,
        "tier": tier,
    }
