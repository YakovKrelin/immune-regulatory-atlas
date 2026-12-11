from __future__ import annotations

import pytest

from hypothesis_engine_v0_1.negative_evidence_conflict import (
    ConflictDetail,
    NegativeEvidenceConflictPolicy,
    NegativeEvidenceConflictResult,
    evaluate_negative_evidence_conflicts,
)
from hypothesis_engine_v0_1.negative_evidence_schema import NegativeEvidenceSpec
from hypothesis_engine_v0_1.uncertainty_mode import InferenceUncertaintyMode


def test_empty_negative_evidence_preserves_conditional_mode():
    res = evaluate_negative_evidence_conflicts(())
    assert isinstance(res, NegativeEvidenceConflictResult)
    assert res.is_valid is True
    assert res.has_conflict is False
    assert res.should_abstain is False
    assert res.effective_mode is InferenceUncertaintyMode.CONDITIONAL
    assert res.conflict_count == 0
    assert res.max_conflict_severity == 0.0
    assert res.conflicts == ()


def test_critical_opposite_direction_and_contradiction_force_abstention():
    opp = NegativeEvidenceSpec(
        evidence_type="opposite_direction",
        target="STAT1",
        expected_direction="positive",
        observed_direction="negative",
        severity=0.80,
    )
    res_opp = evaluate_negative_evidence_conflicts(
        [opp],
        expected_claim_direction="positive",
        base_mode=InferenceUncertaintyMode.CONDITIONAL,
    )
    assert res_opp.is_valid is True
    assert res_opp.has_conflict is True
    assert res_opp.should_abstain is True
    assert res_opp.effective_mode is InferenceUncertaintyMode.ABSTENTION
    assert res_opp.conflict_count == 1
    assert res_opp.max_conflict_severity == pytest.approx(0.80)
    assert isinstance(res_opp.conflicts[0], ConflictDetail)

    contra = NegativeEvidenceSpec(
        evidence_type="contradiction",
        target="IL6",
        severity=0.75,
        notes=("Direct assay contradiction",),
    )
    res_contra = evaluate_negative_evidence_conflicts(
        [contra],
        base_mode=InferenceUncertaintyMode.PARTIAL_CONDITIONAL,
    )
    assert res_contra.is_valid is True
    assert res_contra.should_abstain is True
    assert res_contra.effective_mode is InferenceUncertaintyMode.ABSTENTION


def test_moderate_single_conflict_downgrades_conditional_to_partial():
    moderate_opp = NegativeEvidenceSpec(
        evidence_type="opposite_direction",
        target="IRF7",
        expected_direction="positive",
        observed_direction="negative",
        severity=0.45,
    )
    res = evaluate_negative_evidence_conflicts(
        [moderate_opp],
        base_mode=InferenceUncertaintyMode.CONDITIONAL,
    )
    assert res.is_valid is True
    assert res.has_conflict is True
    assert res.should_abstain is False
    assert res.effective_mode is InferenceUncertaintyMode.PARTIAL_CONDITIONAL
    assert any("partial_conditional" in w for w in res.warnings)

    # Already partial_conditional stays partial_conditional without duplicate downgrade
    res_already_partial = evaluate_negative_evidence_conflicts(
        [moderate_opp],
        base_mode=InferenceUncertaintyMode.PARTIAL_CONDITIONAL,
    )
    assert res_already_partial.effective_mode is InferenceUncertaintyMode.PARTIAL_CONDITIONAL


def test_multiple_moderate_conflicts_trigger_abstention():
    c1 = NegativeEvidenceSpec(
        evidence_type="contradiction",
        target="TNF",
        severity=0.40,
        notes=("Minor batch conflict",),
    )
    c2 = NegativeEvidenceSpec(
        evidence_type="irreproducibility",
        target="TNF",
        severity=0.55,
        notes=("Third replicate failed",),
    )
    res = evaluate_negative_evidence_conflicts([c1, c2])
    assert res.is_valid is True
    assert res.conflict_count == 2
    assert res.should_abstain is True
    assert res.effective_mode is InferenceUncertaintyMode.ABSTENTION


def test_irreproducibility_and_absence_threshold_branches():
    low_irrep = NegativeEvidenceSpec(
        evidence_type="irreproducibility",
        target="SOCS1",
        observed_direction="positive",
        severity=0.25,
        notes=("Minor variance in one run",),
    )
    high_absence_with_claim = NegativeEvidenceSpec(
        evidence_type="absence",
        target="SOCS1",
        severity=0.75,
        notes=("No response at expected peak",),
    )
    low_absence = NegativeEvidenceSpec(
        evidence_type="absence",
        target="SOCS3",
        severity=0.30,
    )

    res = evaluate_negative_evidence_conflicts(
        [low_irrep, high_absence_with_claim, low_absence],
        expected_claim_direction="positive",
        base_mode=InferenceUncertaintyMode.CONDITIONAL,
    )
    assert res.is_valid is True
    assert res.conflict_count == 1
    assert res.conflicts[0].target == "SOCS1"
    assert res.effective_mode is InferenceUncertaintyMode.PARTIAL_CONDITIONAL
    assert len(res.warnings) >= 2


def test_base_mode_abstention_preserved_without_extra_escalation_warning():
    res = evaluate_negative_evidence_conflicts(
        (),
        base_mode=InferenceUncertaintyMode.ABSTENTION,
    )
    assert res.is_valid is True
    assert res.should_abstain is True
    assert res.effective_mode is InferenceUncertaintyMode.ABSTENTION
    assert res.warnings == ()


def test_rejects_invalid_inputs_and_policy():
    bad = evaluate_negative_evidence_conflicts(
        "not_a_sequence",
        expected_claim_direction="sideways",
        base_mode="conditional",  # type: ignore[arg-type]
        policy="not_a_policy",
    )
    assert bad.is_valid is False
    assert bad.effective_mode is None
    assert len(bad.errors) >= 4

    bad_item_and_policy = evaluate_negative_evidence_conflicts(
        [NegativeEvidenceSpec(evidence_type="bad_type", target="")],
        policy=NegativeEvidenceConflictPolicy(
            critical_conflict_severity=True,  # type: ignore[arg-type]
            absence_conflict_threshold=1.5,
            irreproducibility_conflict_threshold=-0.1,
            max_conflicts_before_abstention=0,
        ),
    )
    assert bad_item_and_policy.is_valid is False
    assert len(bad_item_and_policy.errors) >= 5