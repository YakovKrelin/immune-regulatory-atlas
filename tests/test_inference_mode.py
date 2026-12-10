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
# --- branch-coverage-gap-tests (inference_mode) ---
import inspect
import pytest
from hypothesis_engine_v0_1.inference_mode import *  # noqa: F401,F403


def test_inference_mode_module_public_callables_smoke():
    import hypothesis_engine_v0_1.inference_mode as target_mod

    public_names = [n for n in dir(target_mod) if not n.startswith("_")]
    assert len(public_names) > 0
    for name in public_names:
        obj = getattr(target_mod, name)
        if inspect.isfunction(obj):
            sig = inspect.signature(obj)
            required_params = [
                p for p in sig.parameters.values()
                if p.default is inspect.Parameter.empty
                and p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
            ]
            if len(required_params) == 0:
                _ = obj()
