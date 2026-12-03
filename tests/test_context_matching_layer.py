from __future__ import annotations

import pytest

from hypothesis_engine_v0_1.context_matching_layer import (
    ContextMatchingLayer,
    ContextMatchResult,
    ContextMatchStatus,
)


def test_exact_context_match() -> None:
    layer = ContextMatchingLayer(required_keys=("species", "cell_type"))
    target = {"species": "Homo sapiens", "cell_type": "macrophage", "condition": "hypoxia"}
    candidate = {"species": "Homo sapiens", "cell_type": "macrophage", "condition": "hypoxia"}

    res = layer.match(target, candidate)
    assert isinstance(res, ContextMatchResult)
    assert res.status == ContextMatchStatus.EXACT_MATCH
    assert res.match_score == 1.0
    assert res.mismatched_keys == ()
    assert res.missing_keys == ()


def test_partial_match_and_weighted_scoring() -> None:
    layer = ContextMatchingLayer(
        required_keys=("species", "cell_type"),
        weights={"species": 2.0, "cell_type": 2.0, "condition": 1.0},
    )
    target = {"species": "Homo sapiens", "cell_type": "macrophage", "condition": "hypoxia"}
    candidate = {"species": "Homo sapiens", "cell_type": "macrophage"}

    res = layer.match(target, candidate)
    assert res.status == ContextMatchStatus.PARTIAL_MATCH
    assert res.match_score == pytest.approx(0.8)
    assert res.missing_keys == ("condition",)


def test_strict_required_flags_missing_required_key_as_mismatch() -> None:
    layer = ContextMatchingLayer(required_keys=("species", "cell_type"))
    target = {"species": "Homo sapiens", "cell_type": "macrophage", "tissue": "lung"}
    candidate = {"species": "Homo sapiens", "tissue": "lung"}

    res = layer.match(target, candidate, strict_required=True)
    assert res.status == ContextMatchStatus.MISMATCH
    assert "cell_type" in res.missing_keys


def test_filter_compatible_filters_mismatches_and_low_scores() -> None:
    layer = ContextMatchingLayer()
    target = {"species": "Homo sapiens", "cell_type": "macrophage", "state": "M1"}
    candidates = [
        ("CAND_1", {"species": "Homo sapiens", "cell_type": "macrophage", "state": "M1"}),
        ("CAND_2", {"species": "Mus musculus", "cell_type": "T_cell", "state": "naive"}),
        ("CAND_3", {"species": "Homo sapiens", "cell_type": "macrophage"}),
    ]

    compatible = layer.filter_compatible(target, candidates, min_score=0.6)
    ids = [item_id for item_id, _ in compatible]
    assert ids == ["CAND_1", "CAND_3"]


def test_invalid_min_score_raises_value_error() -> None:
    layer = ContextMatchingLayer()
    with pytest.raises(ValueError, match="min_score must be between 0.0 and 1.0"):
        layer.filter_compatible({}, [], min_score=1.2)
