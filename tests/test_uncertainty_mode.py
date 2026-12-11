from __future__ import annotations

import pytest

from hypothesis_engine_v0_1.uncertainty_mode import (
    InferenceUncertaintyMode,
    UncertaintyModeDecision,
    UncertaintyModePolicy,
    map_uncertainty_to_mode,
)
from hypothesis_engine_v0_1.uncertainty_schema import (
    AleatoricUncertaintySpec,
    EpistemicUncertaintySpec,
    UncertaintyProfile,
)


def _profile(alea: float, epis: float) -> UncertaintyProfile:
    return UncertaintyProfile(
        aleatoric=AleatoricUncertaintySpec(score=alea, sources=("assay_noise",)),
        epistemic=EpistemicUncertaintySpec(score=epis, sources=("indirect_measurement_level",)),
    )


def test_map_uncertainty_low_gives_conditional():
    res = map_uncertainty_to_mode(_profile(alea=0.15, epis=0.20))
    assert isinstance(res, UncertaintyModeDecision)
    assert res.is_valid is True
    assert res.mode is InferenceUncertaintyMode.CONDITIONAL
    assert res.effective_uncertainty == pytest.approx((0.35 * 0.15 + 0.65 * 0.20) / 1.0)
    assert res.errors == ()
    assert res.warnings == ()


def test_map_uncertainty_medium_gives_partial_conditional():
    res = map_uncertainty_to_mode(_profile(alea=0.45, epis=0.50))
    assert res.is_valid is True
    assert res.mode is InferenceUncertaintyMode.PARTIAL_CONDITIONAL
    assert any("partial_conditional" in w for w in res.warnings)


def test_map_uncertainty_high_gives_abstention():
    res = map_uncertainty_to_mode(_profile(alea=0.80, epis=0.85))
    assert res.is_valid is True
    assert res.mode is InferenceUncertaintyMode.ABSTENTION
    assert any("abstention" in w for w in res.warnings)


def test_map_uncertainty_epistemic_cap_forces_abstention():
    policy = UncertaintyModePolicy(
        low_max=0.40,
        medium_max=0.90,
        aleatoric_weight=0.80,
        epistemic_weight=0.20,
        max_epistemic_for_conditional=0.30,
        max_epistemic_for_partial=0.75,
    )
    res = map_uncertainty_to_mode(_profile(alea=0.10, epis=0.80), policy=policy)
    assert res.is_valid is True
    assert res.mode is InferenceUncertaintyMode.ABSTENTION


def test_map_uncertainty_rejects_invalid_profile_and_policy():
    bad_prof = map_uncertainty_to_mode("not_a_profile")
    assert bad_prof.is_valid is False
    assert bad_prof.mode is None
    assert len(bad_prof.errors) >= 1

    bad_policy_type = map_uncertainty_to_mode(_profile(0.2, 0.2), policy="bad_policy")
    assert bad_policy_type.is_valid is False
    assert bad_policy_type.mode is None

    bad_param_types_and_ranges = map_uncertainty_to_mode(
        _profile(0.2, 0.2),
        policy=UncertaintyModePolicy(
            low_max=True,  # type: ignore[arg-type]
            medium_max=1.5,
            aleatoric_weight=float("nan"),
            epistemic_weight=-0.2,
            max_epistemic_for_conditional="0.3",  # type: ignore[arg-type]
            max_epistemic_for_partial=2.0,
        ),
    )
    assert bad_param_types_and_ranges.is_valid is False
    assert len(bad_param_types_and_ranges.errors) >= 6

    bad_policy_bounds = map_uncertainty_to_mode(
        _profile(0.2, 0.2),
        policy=UncertaintyModePolicy(
            low_max=0.8,
            medium_max=0.5,
            aleatoric_weight=0.0,
            epistemic_weight=0.0,
            max_epistemic_for_conditional=0.9,
            max_epistemic_for_partial=0.5,
        ),
    )
    assert bad_policy_bounds.is_valid is False
    assert len(bad_policy_bounds.errors) >= 3