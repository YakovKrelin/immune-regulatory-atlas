from __future__ import annotations

from hypothesis_engine_v0_1.causal_claim_perturbation import CausalClaimStatus
from hypothesis_engine_v0_1.llm_contract_policy import (
    ClaimKind,
    LLMClaimItem,
    LLMContractConstraints,
    LLMContractPayload,
    LLMContractPostValidationResult,
    allowed_claim_kinds_for_state,
    post_validate_llm_contract,
)
from hypothesis_engine_v0_1.uncertainty_mode import InferenceUncertaintyMode


def test_allowed_claim_kinds_across_states():
    cond_causal = allowed_claim_kinds_for_state(
        InferenceUncertaintyMode.CONDITIONAL,
        CausalClaimStatus.CAUSAL_CLAIM,
        should_abstain=False,
    )
    assert cond_causal == frozenset(
        {
            ClaimKind.CAUSAL_MECHANISM,
            ClaimKind.CANDIDATE_HYPOTHESIS,
            ClaimKind.OBSERVATIONAL_ASSOCIATION,
        }
    )

    partial_non_causal = allowed_claim_kinds_for_state(
        InferenceUncertaintyMode.PARTIAL_CONDITIONAL,
        CausalClaimStatus.CANDIDATE_MECHANISM,
    )
    assert partial_non_causal == frozenset(
        {
            ClaimKind.CANDIDATE_HYPOTHESIS,
            ClaimKind.OBSERVATIONAL_ASSOCIATION,
        }
    )

    abstain_kinds = allowed_claim_kinds_for_state(
        InferenceUncertaintyMode.CONDITIONAL,
        CausalClaimStatus.CAUSAL_CLAIM,
        should_abstain=True,
    )
    assert abstain_kinds == frozenset({ClaimKind.ABSTENTION_RATIONALE})


def test_post_validate_valid_conditional_and_abstention_payloads():
    cond_constraints = LLMContractConstraints(
        mode=InferenceUncertaintyMode.CONDITIONAL,
        causal_status=CausalClaimStatus.CAUSAL_CLAIM,
        should_abstain=False,
        has_conflict=False,
    )
    cond_payload = LLMContractPayload(
        mode=InferenceUncertaintyMode.CONDITIONAL,
        causal_status=CausalClaimStatus.CAUSAL_CLAIM,
        abstained=False,
        summary="CRISPR perturbation supports a conditional mechanism on STAT1.",
        claims=(
            LLMClaimItem(
                kind=ClaimKind.CAUSAL_MECHANISM,
                statement="STAT1 knockout alters downstream target expression in tested conditions.",
                evidence_refs=("perturbation:crispr:STAT1",),
            ),
        ),
        disclosed_limitations=(),
    )
    res_cond = post_validate_llm_contract(cond_payload, cond_constraints)
    assert isinstance(res_cond, LLMContractPostValidationResult)
    assert res_cond.is_valid is True
    assert res_cond.violations == ()
    assert res_cond.matched_forbidden_phrases == ()

    abstain_constraints = LLMContractConstraints(
        mode=InferenceUncertaintyMode.ABSTENTION,
        causal_status=CausalClaimStatus.CANDIDATE_MECHANISM,
        should_abstain=True,
        has_conflict=True,
    )
    abstain_payload = LLMContractPayload(
        mode=InferenceUncertaintyMode.ABSTENTION,
        causal_status=CausalClaimStatus.CANDIDATE_MECHANISM,
        abstained=True,
        summary="Abstaining due to conflicting directional evidence.",
        claims=(
            LLMClaimItem(
                kind=ClaimKind.ABSTENTION_RATIONALE,
                statement="No causal or directional claim is issued because opposing evidence conflicts.",
                evidence_refs=("conflict:opposite_direction:STAT1",),
            ),
        ),
        disclosed_limitations=("Opposite direction observed in replication set",),
    )
    res_abstain = post_validate_llm_contract(abstain_payload, abstain_constraints)
    assert res_abstain.is_valid is True
    assert res_abstain.violations == ()


def test_post_validate_detects_policy_violations_and_forbidden_phrases():
    constraints = LLMContractConstraints(
        mode=InferenceUncertaintyMode.PARTIAL_CONDITIONAL,
        causal_status=CausalClaimStatus.CANDIDATE_MECHANISM,
        should_abstain=False,
        has_conflict=True,
    )
    bad_payload = LLMContractPayload(
        mode=InferenceUncertaintyMode.CONDITIONAL,
        causal_status=CausalClaimStatus.CAUSAL_CLAIM,
        abstained=True,
        summary="This proves causation across all contexts.",
        claims=(
            LLMClaimItem(
                kind=ClaimKind.CAUSAL_MECHANISM,
                statement="Overclaimed causal mechanism.",
                evidence_refs=("ev1",),
            ),
        ),
        disclosed_limitations=(),
    )
    res = post_validate_llm_contract(bad_payload, constraints)
    assert res.is_valid is False
    assert "proves causation" in res.matched_forbidden_phrases
    assert len(res.violations) >= 5

    empty_claims_payload = LLMContractPayload(
        mode=InferenceUncertaintyMode.PARTIAL_CONDITIONAL,
        causal_status=CausalClaimStatus.CANDIDATE_MECHANISM,
        abstained=False,
        summary="Bounded candidate hypothesis only.",
        claims=(),
        disclosed_limitations=("Epistemic uncertainty is moderate",),
    )
    res_empty = post_validate_llm_contract(empty_claims_payload, constraints)
    assert res_empty.is_valid is False
    assert any("at least one claim item" in v for v in res_empty.violations)


def test_post_validate_abstention_required_when_mode_or_flag_set():
    constraints = LLMContractConstraints(
        mode=InferenceUncertaintyMode.ABSTENTION,
        causal_status=CausalClaimStatus.NO_CAUSAL_CLAIM,
        should_abstain=False,
        has_conflict=False,
    )
    payload = LLMContractPayload(
        mode=InferenceUncertaintyMode.ABSTENTION,
        causal_status=CausalClaimStatus.NO_CAUSAL_CLAIM,
        abstained=False,
        summary="Abstaining.",
        claims=(
            LLMClaimItem(
                kind=ClaimKind.ABSTENTION_RATIONALE,
                statement="Insufficient evidence.",
                evidence_refs=("ev0",),
            ),
        ),
        disclosed_limitations=("High epistemic gap",),
    )
    res = post_validate_llm_contract(payload, constraints)
    assert res.is_valid is False
    assert any("abstained must be True" in v for v in res.violations)


def test_post_validate_rejects_malformed_inputs_and_constraints():
    good_payload = LLMContractPayload(
        mode=InferenceUncertaintyMode.CONDITIONAL,
        causal_status=CausalClaimStatus.CAUSAL_CLAIM,
        abstained=False,
        summary="Valid summary.",
        claims=(
            LLMClaimItem(
                kind=ClaimKind.CANDIDATE_HYPOTHESIS,
                statement="Candidate effect noted.",
                evidence_refs=("ev1",),
            ),
        ),
        disclosed_limitations=(),
    )
    res_not_constraints = post_validate_llm_contract(good_payload, "not_constraints")
    assert res_not_constraints.is_valid is False
    assert any("LLMContractConstraints" in v for v in res_not_constraints.violations)

    bad_constraints = LLMContractConstraints(
        mode="conditional",  # type: ignore[arg-type]
        causal_status="causal_claim",  # type: ignore[arg-type]
        should_abstain=1,  # type: ignore[arg-type]
        has_conflict=0,  # type: ignore[arg-type]
        forbidden_phrases="not_a_sequence",  # type: ignore[arg-type]
    )
    res_bad_payload = post_validate_llm_contract("not_a_payload", bad_constraints)
    assert res_bad_payload.is_valid is False
    assert len(res_bad_payload.violations) >= 5

    malformed_payload = LLMContractPayload(
        mode="bad_mode",  # type: ignore[arg-type]
        causal_status="bad_status",  # type: ignore[arg-type]
        abstained="false",  # type: ignore[arg-type]
        summary="   ",
        claims="not_a_seq",  # type: ignore[arg-type]
        disclosed_limitations="not_a_seq",  # type: ignore[arg-type]
    )
    good_constraints = LLMContractConstraints(
        mode=InferenceUncertaintyMode.CONDITIONAL,
        causal_status=CausalClaimStatus.CAUSAL_CLAIM,
    )
    res_malformed = post_validate_llm_contract(malformed_payload, good_constraints)
    assert res_malformed.is_valid is False
    assert len(res_malformed.violations) >= 5

    bad_claim_item = LLMContractPayload(
        mode=InferenceUncertaintyMode.CONDITIONAL,
        causal_status=CausalClaimStatus.CAUSAL_CLAIM,
        abstained=False,
        summary="Valid summary.",
        claims=(
            "not_a_claim_item",  # type: ignore[arg-type]
            LLMClaimItem(
                kind="bad_kind",  # type: ignore[arg-type]
                statement="   ",
                evidence_refs=("",),
            ),
        ),
        disclosed_limitations=(),
    )
    res_bad_claim = post_validate_llm_contract(bad_claim_item, good_constraints)
    assert res_bad_claim.is_valid is False
    assert len(res_bad_claim.violations) >= 4