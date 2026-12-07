from __future__ import annotations

import pytest

from hypothesis_engine_v0_1.perturbation_layer import (
    CausalClaimAssessment,
    CausalClaimStatus,
    ExpectedEffectDirection,
    PerturbationEvaluation,
    PerturbationLayer,
    PerturbationSpec,
    PerturbationType,
)


def test_matching_perturbation_confirms_hypothesis_expectation() -> None:
    layer = PerturbationLayer()
    spec = PerturbationSpec(
        perturbation_id="PERT_HIF1A_KD",
        target_entity="HIF1A",
        perturbation_type=PerturbationType.KNOCKDOWN,
        expected_direction=ExpectedEffectDirection.DECREASE,
        context={"cell_type": "macrophage", "oxygen": "1%"},
        dosage_or_duration="48h siRNA",
    )
    layer.register_perturbation(spec)

    ev = layer.evaluate_hypothesis(
        perturbation_id="PERT_HIF1A_KD",
        hypothesis_id="H_HIF1A_DRIVES_IL6",
        observed_direction=ExpectedEffectDirection.DECREASE,
        notes="IL6 transcript reduced across replicates.",
    )

    assert isinstance(ev, PerturbationEvaluation)
    assert ev.matches_expectation is True
    assert ev.is_conclusive is True
    assert len(layer.evaluations_for_hypothesis("H_HIF1A_DRIVES_IL6")) == 1


def test_opposing_perturbation_outcome_does_not_match_expectation() -> None:
    layer = PerturbationLayer()
    spec = PerturbationSpec(
        perturbation_id="PERT_LPS_STIM",
        target_entity="TLR4",
        perturbation_type=PerturbationType.CYTOKINE_STIMULATION,
        expected_direction=ExpectedEffectDirection.INCREASE,
    )
    layer.register_perturbation(spec)

    ev = layer.evaluate_hypothesis(
        perturbation_id="PERT_LPS_STIM",
        hypothesis_id="H_TLR4_ACTIVATES_PROGRAM",
        observed_direction=ExpectedEffectDirection.DECREASE,
    )

    assert ev.is_conclusive is True
    assert ev.matches_expectation is False


def test_context_dependent_expectation_is_not_conclusive() -> None:
    layer = PerturbationLayer()
    spec = PerturbationSpec(
        perturbation_id="PERT_CTX_01",
        target_entity="STAT3",
        perturbation_type=PerturbationType.SMALL_MOLECULE_INHIBITION,
        expected_direction=ExpectedEffectDirection.CONTEXT_DEPENDENT,
    )
    layer.register_perturbation(spec)

    ev = layer.evaluate_hypothesis(
        perturbation_id="PERT_CTX_01",
        hypothesis_id="H_STAT3_MODULATION",
        observed_direction=ExpectedEffectDirection.INCREASE,
    )

    assert ev.is_conclusive is False
    assert ev.matches_expectation is False


def test_duplicate_perturbation_and_unknown_id_raise_errors() -> None:
    layer = PerturbationLayer()
    spec = PerturbationSpec(
        perturbation_id="PERT_DUP",
        target_entity="IL1B",
        perturbation_type=PerturbationType.KNOCKOUT,
        expected_direction=ExpectedEffectDirection.DECREASE,
    )
    layer.register_perturbation(spec)

    with pytest.raises(ValueError, match="Duplicate perturbation_id"):
        layer.register_perturbation(spec)

    with pytest.raises(KeyError, match="Unknown perturbation_id"):
        layer.evaluate_hypothesis(
            perturbation_id="PERT_MISSING",
            hypothesis_id="H_ANY",
            observed_direction=ExpectedEffectDirection.NO_CHANGE,
        )


def test_assess_causal_claim_branches() -> None:
    layer = PerturbationLayer()
    with pytest.raises(ValueError, match="hypothesis_id must be non-empty"):
        layer.assess_causal_claim("   ")
    blocked = layer.assess_causal_claim("H1")
    assert blocked.status == CausalClaimStatus.BLOCKED_NO_PERTURBATION
    assert blocked.allows_causal_claim is False
    candidate = layer.assess_causal_claim("H1", has_observational_evidence=True)
    assert candidate.status == CausalClaimStatus.CANDIDATE_MECHANISM
    assert candidate.allows_causal_claim is False
    layer.register_perturbation(
        PerturbationSpec(
            perturbation_id="P1",
            target_entity="STAT3",
            perturbation_type=PerturbationType.KNOCKDOWN,
            expected_direction=ExpectedEffectDirection.DECREASE,
        )
    )
    layer.evaluate_hypothesis("P1", "H1", ExpectedEffectDirection.INCREASE)
    refuted = layer.assess_causal_claim("H1", has_observational_evidence=True)
    assert refuted.status == CausalClaimStatus.REFUTED_OR_MISMATCHED
    assert refuted.allows_causal_claim is False
    layer.evaluate_hypothesis("P1", "H1", ExpectedEffectDirection.DECREASE)
    supported = layer.assess_causal_claim("H1", has_observational_evidence=True)
    assert isinstance(supported, CausalClaimAssessment)
    assert supported.status == CausalClaimStatus.SUPPORTED_CAUSAL_CLAIM
    assert supported.allows_causal_claim is True
    assert supported.conclusive_evaluations == 2
    assert supported.matched_evaluations == 1

def test_assess_causal_claim_rejects_blank_hypothesis_id():
    from hypothesis_engine_v0_1.perturbation_layer import _assess_causal_claim_for_evaluations

    with pytest.raises(ValueError, match="hypothesis_id must be non-empty"):
        _assess_causal_claim_for_evaluations([], "   ")

def test_inconclusive_only_evaluations_gate_by_observational_evidence():
    from hypothesis_engine_v0_1.perturbation_layer import (
        CausalClaimStatus,
        ExpectedEffectDirection,
        PerturbationLayer,
        PerturbationSpec,
        PerturbationType,
    )

    layer = PerturbationLayer()
    layer.register_perturbation(
        PerturbationSpec(
            perturbation_id="pert_1",
            target_entity="STAT3",
            perturbation_type=PerturbationType.KNOCKOUT,
            expected_direction=ExpectedEffectDirection.DECREASE,
        )
    )
    layer.evaluate_hypothesis(
        perturbation_id="pert_1",
        hypothesis_id="hyp_inconclusive",
        observed_direction=ExpectedEffectDirection.CONTEXT_DEPENDENT,
    )

    blocked = layer.assess_causal_claim(
        "hyp_inconclusive", has_observational_evidence=False
    )
    assert blocked.status == CausalClaimStatus.BLOCKED_NO_PERTURBATION
    assert blocked.allows_causal_claim is False
    assert blocked.conclusive_evaluations == 0
    assert blocked.matched_evaluations == 0

    candidate = layer.assess_causal_claim(
        "hyp_inconclusive", has_observational_evidence=True
    )
    assert candidate.status == CausalClaimStatus.CANDIDATE_MECHANISM
    assert candidate.allows_causal_claim is False
    assert candidate.conclusive_evaluations == 0
    assert candidate.matched_evaluations == 0


def test_mixed_conclusive_evaluations_counts_and_refuted_with_observational():
    from hypothesis_engine_v0_1.perturbation_layer import (
        CausalClaimStatus,
        ExpectedEffectDirection,
        PerturbationLayer,
        PerturbationSpec,
        PerturbationType,
    )

    layer = PerturbationLayer()
    layer.register_many(
        [
            PerturbationSpec(
                perturbation_id="pert_match",
                target_entity="IL6",
                perturbation_type=PerturbationType.SMALL_MOLECULE_INHIBITION,
                expected_direction=ExpectedEffectDirection.DECREASE,
            ),
            PerturbationSpec(
                perturbation_id="pert_mismatch",
                target_entity="IL6",
                perturbation_type=PerturbationType.OVEREXPRESSION,
                expected_direction=ExpectedEffectDirection.INCREASE,
            ),
        ]
    )

    layer.evaluate_hypothesis(
        perturbation_id="pert_match",
        hypothesis_id="hyp_mixed",
        observed_direction=ExpectedEffectDirection.DECREASE,
    )
    layer.evaluate_hypothesis(
        perturbation_id="pert_mismatch",
        hypothesis_id="hyp_mixed",
        observed_direction=ExpectedEffectDirection.DECREASE,
    )
    mixed_assessment = layer.assess_causal_claim("hyp_mixed")
    assert mixed_assessment.conclusive_evaluations == 2
    assert mixed_assessment.matched_evaluations == 1
    assert mixed_assessment.status == CausalClaimStatus.SUPPORTED_CAUSAL_CLAIM
    assert mixed_assessment.allows_causal_claim is True

    layer.evaluate_hypothesis(
        perturbation_id="pert_mismatch",
        hypothesis_id="hyp_refuted",
        observed_direction=ExpectedEffectDirection.DECREASE,
    )
    refuted = layer.assess_causal_claim(
        "hyp_refuted", has_observational_evidence=True
    )
    assert refuted.status == CausalClaimStatus.REFUTED_OR_MISMATCHED
    assert refuted.allows_causal_claim is False
    assert refuted.conclusive_evaluations == 1
    assert refuted.matched_evaluations == 0
    assert refuted.has_observational_evidence is True
