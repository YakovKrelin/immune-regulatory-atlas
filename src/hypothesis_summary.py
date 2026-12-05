"""Summary helpers for immune regulatory hypothesis evaluations."""

from __future__ import annotations

from typing import Mapping, Sequence


def summarize_hypothesis_scores(
    hypothesis_id: str,
    scores: Sequence[float],
    threshold: float = 0.75,
) -> dict[str, object]:
    """Summarize numeric support scores for an immune regulatory hypothesis."""
    cleaned_id = hypothesis_id.strip()
    if not cleaned_id:
        raise ValueError("hypothesis_id must be a non-empty string.")

    if not (0.0 <= threshold <= 1.0):
        raise ValueError("threshold must be between 0.0 and 1.0.")

    if not scores:
        return {
            "hypothesis_id": cleaned_id,
            "count": 0,
            "mean": 0.0,
            "above_threshold": 0,
            "status": "NO_EVIDENCE",
        }

    numeric_scores: list[float] = []
    for raw in scores:
        val = float(raw)
        if not (0.0 <= val <= 1.0):
            raise ValueError(f"Score out of [0.0, 1.0] range: {val}")
        numeric_scores.append(val)

    above_count = sum(1 for val in numeric_scores if val >= threshold)
    mean_score = sum(numeric_scores) / len(numeric_scores)

    if above_count == len(numeric_scores):
        status = "SUPPORTED"
    elif above_count > 0:
        status = "PARTIAL"
    else:
        status = "UNSUPPORTED"

    return {
        "hypothesis_id": cleaned_id,
        "count": len(numeric_scores),
        "mean": round(mean_score, 6),
        "above_threshold": above_count,
        "status": status,
    }


def format_hypothesis_line(summary: Mapping[str, object]) -> str:
    """Render a concise single-line summary string from a hypothesis summary mapping."""
    hyp_id = str(summary.get("hypothesis_id", "")).strip()
    if not hyp_id:
        raise ValueError("Summary missing non-empty hypothesis_id.")

    status = str(summary.get("status", "UNKNOWN")).strip() or "UNKNOWN"
    count = int(summary.get("count", 0))
    mean_val = float(summary.get("mean", 0.0))
    return f"[{hyp_id}] status={status} n={count} mean={mean_val:.4f}"
