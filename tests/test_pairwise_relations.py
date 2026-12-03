from __future__ import annotations

import pytest

from hypothesis_engine_v0_1.pairwise_relations import (
    PairwiseRelationResult,
    PairwiseRelationType,
    evaluate_pairwise_relation,
)


def test_shared_program_yields_non_exclusive_not_separable() -> None:
    programs = {
        "hypoxia_il6_program": {
            "direction": "UP",
            "hypotheses": ["H_HYPOXIA_IL6", "H_METABOLIC_SHIFT"],
        }
    }

    res_ab = evaluate_pairwise_relation("H_HYPOXIA_IL6", "H_METABOLIC_SHIFT", programs)
    res_ba = evaluate_pairwise_relation("H_METABOLIC_SHIFT", "H_HYPOXIA_IL6", programs)

    assert isinstance(res_ab, PairwiseRelationResult)
    assert res_ab.relation == PairwiseRelationType.NON_EXCLUSIVE_NOT_SEPARABLE
    assert res_ba.relation == PairwiseRelationType.NON_EXCLUSIVE_NOT_SEPARABLE
    assert res_ab.shared_programs == ("hypoxia_il6_program",)


def test_conflicting_shared_program_yields_mutually_exclusive() -> None:
    programs = {
        "polarized_state_program": {
            "direction": "CONFLICT",
            "hypotheses": ["H_M1_LIKE", "H_M2_LIKE"],
        }
    }

    result = evaluate_pairwise_relation("H_M1_LIKE", "H_M2_LIKE", programs)

    assert result.relation == PairwiseRelationType.MUTUALLY_EXCLUSIVE
    assert result.conflicting_programs == ("polarized_state_program",)


def test_disjoint_programs_yield_independent() -> None:
    programs = {
        "prog_a": {"direction": "UP", "hypotheses": ["H_A"]},
        "prog_b": {"direction": "DOWN", "hypotheses": ["H_B"]},
    }

    result = evaluate_pairwise_relation("H_A", "H_B", programs)

    assert result.relation == PairwiseRelationType.INDEPENDENT
    assert result.shared_programs == ()


def test_empty_programs_yields_underdetermined() -> None:
    result = evaluate_pairwise_relation("H_A", "H_B", {})
    assert result.relation == PairwiseRelationType.UNDERDETERMINED


def test_identical_hypotheses_raise_value_error() -> None:
    with pytest.raises(ValueError, match="identical hypotheses"):
        evaluate_pairwise_relation("H_SAME", "H_SAME", {})
