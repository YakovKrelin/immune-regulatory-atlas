"""Branch-complete tests for evidence_tier_classifier."""

from __future__ import annotations

import pytest

from src.evidence_tier_classifier import classify_confidence_tiers


def test_classify_confidence_tiers_all_branches() -> None:
    empty_res = classify_confidence_tiers([])
    assert empty_res == {
        "total": 0,
        "tiers": [],
        "high_count": 0,
        "all_high": False,
    }

    mixed_res = classify_confidence_tiers([0.2, 0.5, 0.85])
    assert mixed_res == {
        "total": 3,
        "tiers": ["LOW", "MODERATE", "HIGH"],
        "high_count": 1,
        "all_high": False,
    }

    all_high_res = classify_confidence_tiers([0.8, 0.95])
    assert all_high_res["all_high"] is True
    assert all_high_res["high_count"] == 2


def test_classify_confidence_tiers_validation_errors() -> None:
    with pytest.raises(ValueError, match="Thresholds"):
        classify_confidence_tiers([0.5], low_threshold=0.8, high_threshold=0.6)

    with pytest.raises(ValueError, match="must lie within"):
        classify_confidence_tiers([1.2])
