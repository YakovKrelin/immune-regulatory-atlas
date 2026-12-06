"""Tier classification helpers for immune regulatory evidence confidence."""

from __future__ import annotations

from collections.abc import Sequence


def classify_confidence_tiers(
    scores: Sequence[float],
    low_threshold: float = 0.4,
    high_threshold: float = 0.75,
) -> dict[str, object]:
    """Classify bounded numeric scores into LOW, MODERATE, and HIGH tiers."""
    if low_threshold < 0.0 or high_threshold > 1.0 or low_threshold >= high_threshold:
        raise ValueError("Thresholds must satisfy 0.0 <= low_threshold < high_threshold <= 1.0.")

    tiers: list[str] = []
    for raw in scores:
        val = float(raw)
        if val < 0.0 or val > 1.0:
            raise ValueError(f"Score {val} must lie within [0.0, 1.0].")

        if val >= high_threshold:
            tiers.append("HIGH")
        elif val >= low_threshold:
            tiers.append("MODERATE")
        else:
            tiers.append("LOW")

    return {
        "total": len(tiers),
        "tiers": tiers,
        "high_count": sum(1 for item in tiers if item == "HIGH"),
        "all_high": bool(tiers) and all(item == "HIGH" for item in tiers),
    }
