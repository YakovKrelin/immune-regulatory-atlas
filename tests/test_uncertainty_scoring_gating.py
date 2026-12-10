from __future__ import annotations

import pytest

from hypothesis_engine_v0_1.causal_claim_perturbation import CausalClaimStatus
from hypothesis_engine_v0_1.perturbation_schema import (
    PerturbationSpec,
    PerturbationType,
    ReplicationSpec,
    TimeCourseSpec,
)
from hypothesis_engine_v0_1.uncertainty_schema import (
    AleatoricUncertaintySpec,
    EpistemicUncertaintySpec,
    UncertaintyProfile,
)
from hypothesis_engine_v0_1.uncertainty_scoring_gating import (
    UncertaintyAdjustedScoreResult,
    UncertaintyGatedCausalResult,
    compute_uncertainty_adjusted_score,
    gate_causal_claim_with_uncertainty,
)


def _make_profile(alea: float = 0.2, epis: float = 0.2) -> UncertaintyProfile:
    return UncertaintyProfile(
        aleatoric=AleatoricUncertaintySpec(score=alea, sources=("assay_noise",)),
        epistemic=EpistemicUncertaintySpec(score=epis, sources=("indirect_measurement_level",)),
    )


def _make_valid_perturbation() -> PerturbationSpec:
    return PerturbationSpec(
        perturbation_type=PerturbationType.CRISPR,
        target="STAT1",
        time_course=TimeCourseSpec(timepoints=(0.0, 2.0, 8.0), unit="h"),
        replication=ReplicationSpec(biological_replicates=3, technical_replicates=1, independent_runs=1),
        has_perturbation=True,
    )


def test_compute_uncertainty_adjusted_score_valid_and_clamped():
    prof = _make_profile(alea=0.4, epis=0.2)
    res = compute_uncertainty_adjusted_score(1.0, prof)
    assert isinstance(res, UncertaintyAdjustedScoreResult)
    assert res.is_valid is True
    assert res.base_score == pytest.approx(1.0)
    # penalty = 0.35 * 0.4 + 0.65 * 0.2 = 0.14 + 0.13 = 0.27 -> adjusted = 0.73
    assert res.penalty_factor == pytest.approx(0.27)
    assert res.adjusted_score == pytest.approx(0.73)
    assert res.errors == ()

    # High uncertainty hits max_total_penalty (0.90)
    high_prof = _make_profile(alea=1.0, epis=1.0)
    clamped = compute_uncertainty_adjusted_score(2.0, high_prof)
    assert clamped.is_valid is True
    assert clamped.penalty_factor == pytest.approx(0.90)
    assert clamped.adjusted_score == pytest.approx(0.20)


def test_compute_uncertainty_adjusted_score_allows_negative_when_enabled():
    res = compute_uncertainty_adjusted_score(
        -1.0,
        _make_profile(alea=0.0, epis=0.2),
        allow_negative_score=True,
    )
    assert res.is_valid is True
    assert res.penalty_factor == pytest.approx(0.13)
    assert res.adjusted_score == pytest.approx(-0.87)


@pytest.mark.parametrize("bad_base", [True, "1.0", float("nan"), float("inf"), -0.5])
def test_compute_uncertainty_adjusted_score_rejects_bad_base_score(bad_base):
    res = compute_uncertainty_adjusted_score(bad_base, _make_profile())
    assert res.is_valid is False
    assert res.adjusted_score is None
    assert len(res.errors) >= 1


def test_compute_uncertainty_adjusted_score_rejects_bad_weights_and_profile():
    bad_w = compute_uncertainty_adjusted_score(
        1.0,
        _make_profile(),
        aleatoric_penalty_weight=True,  # type: ignore[arg-type]
        epistemic_penalty_weight=1.5,
        max_total_penalty=-0.1,
    )
    assert bad_w.is_valid is False
    assert len(bad_w.errors) >= 3

    bad_prof = compute_uncertainty_adjusted_score(1.0, "not_a_profile")
    assert bad_prof.is_valid is False
    assert bad_prof.adjusted_score is None


def test_gate_causal_claim_with_uncertainty_allows_when_epistemic_low():
    res = gate_causal_claim_with_uncertainty(
        _make_valid_perturbation(),
        _make_profile(alea=0.5, epis=0.4),
    )
    assert isinstance(res, UncertaintyGatedCausalResult)
    assert res.is_valid is True
    assert res.allows_causal_claim is True
    assert res.epistemic_gated is False
    assert res.status is CausalClaimStatus.CAUSAL_CLAIM
    assert res.perturbation_type is PerturbationType.CRISPR
    assert res.target == "STAT1"
    assert res.aleatoric_score == pytest.approx(0.5)
    assert res.epistemic_score == pytest.approx(0.4)


def test_gate_causal_claim_with_uncertainty_downgrades_high_epistemic():
    high_epis_profile = UncertaintyProfile(
        aleatoric=AleatoricUncertaintySpec(score=0.2, sources=("assay_noise",)),
        epistemic=EpistemicUncertaintySpec(
            score=0.85,
            sources=("single_timepoint_only", "incomplete_pathway_coverage"),
        ),
    )
    res = gate_causal_claim_with_uncertainty(
        _make_valid_perturbation(),
        high_epis_profile,
        max_epistemic_for_causal_claim=0.75,
    )
    assert res.is_valid is True
    assert res.allows_causal_claim is False
    assert res.epistemic_gated is True
    assert res.status is CausalClaimStatus.CANDIDATE_MECHANISM
    assert any("downgraded to candidate_mechanism" in w for w in res.warnings)


def test_gate_causal_claim_with_uncertainty_preserves_candidate_mechanism():
    obs = PerturbationSpec(
        perturbation_type=None,
        target=None,
        time_course=TimeCourseSpec(),
        replication=ReplicationSpec(biological_replicates=3),
        has_perturbation=False,
    )
    res = gate_causal_claim_with_uncertainty(obs, _make_profile(alea=0.2, epis=0.3))
    assert res.is_valid is True
    assert res.allows_causal_claim is False
    assert res.epistemic_gated is False
    assert res.status is CausalClaimStatus.CANDIDATE_MECHANISM


def test_gate_causal_claim_with_uncertainty_rejects_invalid_inputs():
    res = gate_causal_claim_with_uncertainty(
        None,
        "invalid_profile",
        max_epistemic_for_causal_claim=2.0,
    )
    assert res.is_valid is False
    assert res.allows_causal_claim is False
    assert res.status is CausalClaimStatus.NO_CAUSAL_CLAIM
    assert len(res.errors) >= 3