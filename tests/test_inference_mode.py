from __future__ import annotations

from dataclasses import FrozenInstanceError
import pytest

from hypothesis_engine_v0_1.inference_mode import (
    InferenceDecision,
    InferenceMappingError,
    resolve_inference_mode,
)


@pytest.mark.parametrize(
    ("raw_tier", "expected_tier", "expected_mode"),
    [
        ("LOW", "LOW", "weak"),
        ("low", "LOW", "weak"),
        ("  moderate ", "MODERATE", "partial_conditional"),
        ("HIGH", "HIGH", "conditional"),
    ],
)
def test_tier_to_inference_mode_mapping(
    raw_tier: str,
    expected_tier: str,
    expected_mode: str,
) -> None:
    decision = resolve_inference_mode(raw_tier)
    assert isinstance(decision, InferenceDecision)
    assert decision.tier == expected_tier
    assert decision.inference_mode == expected_mode
    assert decision.abstained is False


@pytest.mark.parametrize("raw_tier", ["LOW", "MODERATE", "HIGH"])
def test_abstain_overrides_mode_with_abstained_flag(raw_tier: str) -> None:
    decision = resolve_inference_mode(raw_tier, abstain=True)
    assert decision.tier == raw_tier
    assert decision.inference_mode == "abstain"
    assert decision.abstained is True


def test_decision_is_immutable() -> None:
    decision = resolve_inference_mode("HIGH")
    with pytest.raises(FrozenInstanceError):
        decision.inference_mode = "weak"  # type: ignore[misc]


@pytest.mark.parametrize("bad_tier", ["", "   ", "CRITICAL", "MEDIUM", None, 123, True])
def test_invalid_tier_raises_mapping_error(bad_tier: object) -> None:
    with pytest.raises(InferenceMappingError):
        resolve_inference_mode(bad_tier)
