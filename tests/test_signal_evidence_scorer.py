"""Branch-complete tests for signal_evidence_scorer."""

from __future__ import annotations

import pytest

from src.signal_evidence_scorer import score_evidence_weights


def test_score_evidence_weights_tiers() -> None:
    empty_res = score_evidence_weights([])
    assert empty_res == {
        "count": 0,
        "mean": 0.0,
        "high_confidence_count": 0,
        "tier": "NONE",
    }

    high_res = score_evidence_weights([0.8, 0.95])
    assert high_res["tier"] == "HIGH"
    assert high_res["high_confidence_count"] == 2

    mixed_res = score_evidence_weights([0.85, 0.35])
    assert mixed_res["tier"] == "MIXED"
    assert mixed_res["high_confidence_count"] == 1

    low_res = score_evidence_weights([0.2, 0.5])
    assert low_res["tier"] == "LOW"
    assert low_res["high_confidence_count"] == 0


def test_score_evidence_weights_validation_errors() -> None:
    with pytest.raises(ValueError, match="min_weight"):
        score_evidence_weights([0.5], min_weight=0.9, max_weight=0.2)

    with pytest.raises(ValueError, match="high_confidence_cutoff"):
        score_evidence_weights([0.5], high_confidence_cutoff=1.2)

    with pytest.raises(ValueError, match="outside"):
        score_evidence_weights([1.5])
