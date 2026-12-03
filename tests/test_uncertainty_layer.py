from __future__ import annotations

import pytest

from hypothesis_engine_v0_1.uncertainty_layer import (
    UncertaintyAssessment,
    UncertaintyCategory,
    UncertaintyFactor,
    UncertaintyLayer,
    UncertaintyLevel,
)


def test_no_factors_yields_low_uncertainty_and_high_confidence() -> None:
    layer = UncertaintyLayer()
    result = layer.assess_target("H_IL6_HYPOXIA_01", factors=(), base_confidence=0.92)

    assert isinstance(result, UncertaintyAssessment)
    assert result.overall_level == UncertaintyLevel.LOW
    assert result.confidence_score == 0.92
    assert result.blocks_strong_claim is False
    assert layer.get_assessment("H_IL6_HYPOXIA_01") == result


def test_high_or_critical_factor_blocks_strong_claim_and_reduces_confidence() -> None:
    layer = UncertaintyLayer()
    f1 = UncertaintyFactor(
        factor_id="UF_01",
        category=UncertaintyCategory.MISSING_CONTEXT,
        level=UncertaintyLevel.HIGH,
        description="Oxygen concentration not reported in assay metadata.",
    )
    f2 = UncertaintyFactor(
        factor_id="UF_02",
        category=UncertaintyCategory.PARTIAL_COVERAGE,
        level=UncertaintyLevel.MODERATE,
        description="Only 2 of 5 program markers measured.",
    )

    result = layer.assess_target("H_METABOLIC_SHIFT", factors=[f1, f2], base_confidence=0.90)

    assert result.overall_level == UncertaintyLevel.HIGH
    assert result.blocks_strong_claim is True
    assert result.confidence_score == pytest.approx(0.35)


def test_explicit_blocks_strong_claim_flag_on_moderate_factor() -> None:
    layer = UncertaintyLayer()
    factor = UncertaintyFactor(
        factor_id="UF_03",
        category=UncertaintyCategory.CONFLICTING_EVIDENCE,
        level=UncertaintyLevel.MODERATE,
        description="Opposing directional trends across two cohorts.",
        blocks_strong_claim=True,
    )

    result = layer.assess_target("H_POLARIZATION", factors=[factor], base_confidence=0.85)
    assert result.overall_level == UncertaintyLevel.MODERATE
    assert result.blocks_strong_claim is True
    assert result.confidence_score == pytest.approx(0.65)


@pytest.mark.parametrize("bad_confidence", [-0.1, 1.5])
def test_invalid_base_confidence_raises_value_error(bad_confidence: float) -> None:
    layer = UncertaintyLayer()
    with pytest.raises(ValueError, match="base_confidence must be between 0.0 and 1.0"):
        layer.assess_target("H_BAD", factors=(), base_confidence=bad_confidence)


def test_empty_factor_description_raises_value_error() -> None:
    with pytest.raises(ValueError, match="description must be non-empty"):
        UncertaintyFactor(
            factor_id="UF_ERR",
            category=UncertaintyCategory.MISSING_CONTEXT,
            level=UncertaintyLevel.LOW,
            description="   ",
        )
