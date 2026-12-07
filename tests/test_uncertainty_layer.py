from __future__ import annotations

import pytest

from hypothesis_engine_v0_1.uncertainty_layer import (
    UncertaintyAssessment,
    UncertaintyCategory,
    UncertaintyFactor,
    UncertaintyLayer,
    UncertaintyLevel,
)


def test_uncertainty_models_validate_required_fields_and_bounds() -> None:
    with pytest.raises(ValueError, match="factor_id"):
        UncertaintyFactor(
            factor_id="  ",
            category=UncertaintyCategory.MISSING_CONTEXT,
            level=UncertaintyLevel.LOW,
            description="Missing oxygen metadata",
        )

    with pytest.raises(ValueError, match="description"):
        UncertaintyFactor(
            factor_id="f_1",
            category=UncertaintyCategory.MISSING_CONTEXT,
            level=UncertaintyLevel.LOW,
            description="   ",
        )

    with pytest.raises(ValueError, match="target_id"):
        UncertaintyAssessment(
            target_id="",
            overall_level=UncertaintyLevel.LOW,
            confidence_score=0.8,
            blocks_strong_claim=False,
        )

    for bad_score in (-0.01, 1.01):
        with pytest.raises(ValueError, match="confidence_score"):
            UncertaintyAssessment(
                target_id="IL6",
                overall_level=UncertaintyLevel.LOW,
                confidence_score=bad_score,
                blocks_strong_claim=False,
            )


def test_assess_target_empty_factors_and_lookup() -> None:
    layer = UncertaintyLayer()
    assert layer.get_assessment("STAT3") is None

    with pytest.raises(ValueError, match="target_id"):
        layer.assess_target("   ")

    for bad_base in (-0.1, 1.1):
        with pytest.raises(ValueError, match="base_confidence"):
            layer.assess_target("STAT3", base_confidence=bad_base)

    assessment = layer.assess_target("STAT3", factors=(), base_confidence=0.85555)
    assert assessment.target_id == "STAT3"
    assert assessment.overall_level == UncertaintyLevel.LOW
    assert assessment.confidence_score == 0.8556
    assert assessment.blocks_strong_claim is False
    assert assessment.factors == ()
    assert layer.get_assessment("STAT3") == assessment


def test_assess_target_penalties_clamping_and_blocking_flags() -> None:
    layer = UncertaintyLayer()

    mod_assessment = layer.assess_target(
        "HIF1A",
        factors=[
            UncertaintyFactor(
                factor_id="f_mod",
                category=UncertaintyCategory.PARTIAL_COVERAGE,
                level=UncertaintyLevel.MODERATE,
                description="Partial pathway coverage",
            ),
            UncertaintyFactor(
                factor_id="f_low",
                category=UncertaintyCategory.SAMPLE_OR_BATCH_VARIABILITY,
                level=UncertaintyLevel.LOW,
                description="Minor batch shift",
            ),
        ],
        base_confidence=0.90,
    )
    assert mod_assessment.overall_level == UncertaintyLevel.MODERATE
    assert mod_assessment.confidence_score == 0.62
    assert mod_assessment.blocks_strong_claim is False

    crit_assessment = layer.assess_target(
        "NFKB1",
        factors=[
            UncertaintyFactor(
                factor_id="f_high",
                category=UncertaintyCategory.CONFLICTING_EVIDENCE,
                level=UncertaintyLevel.HIGH,
                description="Opposing perturbation directions",
            ),
            UncertaintyFactor(
                factor_id="f_crit",
                category=UncertaintyCategory.MODEL_OR_ASSAY_LIMITATION,
                level=UncertaintyLevel.CRITICAL,
                description="Unvalidated assay readout",
            ),
        ],
        base_confidence=0.70,
    )
    assert crit_assessment.overall_level == UncertaintyLevel.CRITICAL
    assert crit_assessment.confidence_score == 0.0
    assert crit_assessment.blocks_strong_claim is True
