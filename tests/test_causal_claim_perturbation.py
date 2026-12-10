from __future__ import annotations

import pytest

from hypothesis_engine_v0_1.causal_claim_perturbation import (
    CausalClaimAssessment,
    CausalClaimStatus,
    evaluate_causal_claim_eligibility,
)
from hypothesis_engine_v0_1.perturbation_schema import (
    PerturbationSpec,
    PerturbationType,
    ReplicationSpec,
    TimeCourseSpec,
)


@pytest.mark.parametrize(
    "ptype",
    [
        PerturbationType.KNOCKDOWN,
        PerturbationType.KNOCKOUT,
        PerturbationType.CRISPR,
        PerturbationType.BLOCKING_ANTIBODY,
        PerturbationType.INHIBITOR,
        PerturbationType.ACTIVATION,
    ],
)
def test_valid_perturbation_allows_causal_claim(ptype):
    spec = PerturbationSpec(
        perturbation_type=ptype,
        target="IFNG",
        agent="reagent_x",
        time_course=TimeCourseSpec(timepoints=(0.0, 1.0, 4.0), unit="h"),
        replication=ReplicationSpec(biological_replicates=3, technical_replicates=1, independent_runs=1),
        has_perturbation=True,
    )
    res = evaluate_causal_claim_eligibility(spec)
    assert isinstance(res, CausalClaimAssessment)
    assert res.allows_causal_claim is True
    assert res.status is CausalClaimStatus.CAUSAL_CLAIM
    assert res.perturbation_type is ptype
    assert res.target == "IFNG"
    assert res.is_time_course is True
    assert res.biological_replicates == 3
    assert res.errors == ()
    assert res.warnings == ()


def test_observation_only_maps_to_candidate_mechanism():
    obs = PerturbationSpec(
        perturbation_type=None,
        target=None,
        time_course=TimeCourseSpec(timepoints=(0.0, 6.0), unit="h"),
        replication=ReplicationSpec(biological_replicates=5, technical_replicates=0, independent_runs=1),
        has_perturbation=False,
    )
    res = evaluate_causal_claim_eligibility(obs)
    assert res.allows_causal_claim is False
    assert res.status is CausalClaimStatus.CANDIDATE_MECHANISM
    assert res.perturbation_type is None
    assert res.target is None
    assert res.is_time_course is True
    assert res.biological_replicates == 5
    assert res.errors == ()
    assert any("candidate_mechanism" in w for w in res.warnings)


@pytest.mark.parametrize("bad_input", [None, "no_perturbation", 123])
def test_no_or_invalid_perturbation_blocks_causal_claim(bad_input):
    res = evaluate_causal_claim_eligibility(bad_input)
    assert res.allows_causal_claim is False
    assert res.status is CausalClaimStatus.NO_CAUSAL_CLAIM
    assert res.perturbation_type is None
    assert res.target is None
    assert res.is_time_course is False
    assert res.biological_replicates == 0
    assert len(res.errors) >= 1


def test_malformed_perturbation_spec_blocks_causal_claim():
    bad_spec = PerturbationSpec(
        perturbation_type="knockout",
        target="",
        has_perturbation=True,
    )
    res = evaluate_causal_claim_eligibility(bad_spec)
    assert res.allows_causal_claim is False
    assert res.status is CausalClaimStatus.NO_CAUSAL_CLAIM
    assert len(res.errors) >= 1