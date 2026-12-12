from __future__ import annotations

from hypothesis_engine_v0_1.causal_claim_perturbation import CausalClaimStatus
from hypothesis_engine_v0_1.llm_contract import GroundedClaim, LLMExplanationPayload
from hypothesis_engine_v0_1.llm_contract_policy import (
    ClaimKind,
    LLMClaimItem,
    LLMContractConstraints,
    LLMContractPayload,
)
from hypothesis_engine_v0_1.multi_layer_integration import (
    MultiLayerEvaluationInput,
    evaluate_multi_layer_contract,
)
from hypothesis_engine_v0_1.uncertainty_mode import InferenceUncertaintyMode


def test_seven_layer_consistent_conditional_perturbation_flow():
    inp = MultiLayerEvaluationInput(
        query_id="q-day27-01",
        context_matched=True,
        measurement_valid=True,
        evidence_ids=("EV-101",),
        perturbation_verified=True,
        causal_status=CausalClaimStatus.CAUSAL_CLAIM,
        uncertainty_mode=InferenceUncertaintyMode.CONDITIONAL,
        has_conflict=False,
        negative_evidence_count=0,
        allowed_hypothesis_ids=frozenset({"H1"}),
        llm_explanation_payload=LLMExplanationPayload(
            query_id="q-day27-01",
            mode="conditional_inference",
            has_perturbation_evidence=True,
            claims=[
                GroundedClaim(
                    statement="Perturbation alters H1 pathway readout in matched context.",
                    claim_kind="hypothesis_status",
                    hypothesis_id="H1",
                    cited_ids=["EV-101"],
                )
            ],
        ),
        llm_policy_payload=LLMContractPayload(
            mode=InferenceUncertaintyMode.CONDITIONAL,
            causal_status=CausalClaimStatus.CAUSAL_CLAIM,
            abstained=False,
            summary="Conditional causal mechanism supported by perturbation.",
            claims=(
                LLMClaimItem(
                    kind=ClaimKind.CAUSAL_MECHANISM,
                    statement="Targeted perturbation shifts H1 pathway response.",
                    evidence_refs=("EV-101",),
                ),
            ),
            disclosed_limitations=(),
        ),
        llm_policy_constraints=LLMContractConstraints(
            mode=InferenceUncertaintyMode.CONDITIONAL,
            causal_status=CausalClaimStatus.CAUSAL_CLAIM,
            should_abstain=False,
            has_conflict=False,
        ),
    )

    res = evaluate_multi_layer_contract(inp)
    assert res.is_consistent is True
    assert res.effective_has_perturbation is True
    assert res.should_abstain is False
    assert res.blockers == ()
    assert res.explanation_issues == ()
    assert res.policy_result is not None and res.policy_result.is_valid is True


def test_seven_layer_blocks_causal_claim_and_tracks_negative_evidence():
    inp = MultiLayerEvaluationInput(
        query_id="q-day27-02",
        context_matched=True,
        measurement_valid=True,
        evidence_ids=("EV-201",),
        perturbation_verified=False,
        causal_status=CausalClaimStatus.CANDIDATE_MECHANISM,
        uncertainty_mode=InferenceUncertaintyMode.PARTIAL_CONDITIONAL,
        has_conflict=True,
        negative_evidence_count=1,
        negative_evidence_ids=("NEG-01",),
        allowed_hypothesis_ids=frozenset({"H2"}),
        llm_explanation_payload=LLMExplanationPayload(
            query_id="q-day27-02",
            mode="weak_inference",
            has_perturbation_evidence=False,
            claims=[
                GroundedClaim(
                    statement="H2 directly drives downstream response despite negative study.",
                    claim_kind="hypothesis_status",
                    hypothesis_id="H2",
                    cited_ids=["EV-201", "NEG-01"],
                )
            ],
        ),
    )

    res = evaluate_multi_layer_contract(inp)
    assert res.is_consistent is False
    assert res.effective_has_perturbation is False
    assert any("Negative evidence present (1 item(s))" in w for w in res.warnings)
    assert any(i.code == "forbidden_causal_claim_without_perturbation" for i in res.explanation_issues)


def test_empty_query_id_failed_context_and_measurement_and_no_sources():
    inp = MultiLayerEvaluationInput(
        query_id="   ",
        context_matched=False,
        context_reasons=("oxygen_level missing",),
        measurement_valid=False,
        measurement_reasons=("replicate CV too high",),
        evidence_ids=(),
        negative_evidence_ids=(),
        uncertainty_mode=InferenceUncertaintyMode.ABSTENTION,
    )

    res = evaluate_multi_layer_contract(inp)
    assert res.is_consistent is False
    assert res.should_abstain is True
    assert any("query_id must be a non-empty string" in b for b in res.blockers)
    assert any("Context layer failed: oxygen_level missing" in b for b in res.blockers)
    assert any("Measurement layer failed: replicate CV too high" in b for b in res.blockers)
    assert any("No evidence or negative-evidence IDs registered" in w for w in res.warnings)


def test_unverified_perturbation_flag_conditional_without_context_and_policy_violation():
    inp = MultiLayerEvaluationInput(
        query_id="q-day27-04",
        context_matched=False,
        measurement_valid=True,
        evidence_ids=("EV-301",),
        perturbation_verified=True,
        causal_status=CausalClaimStatus.CANDIDATE_MECHANISM,
        uncertainty_mode=InferenceUncertaintyMode.CONDITIONAL,
        has_conflict=False,
        llm_policy_payload=LLMContractPayload(
            mode=InferenceUncertaintyMode.CONDITIONAL,
            causal_status=CausalClaimStatus.CANDIDATE_MECHANISM,
            abstained=False,
            summary="Invalid causal claim under candidate mechanism.",
            claims=(
                LLMClaimItem(
                    kind=ClaimKind.CAUSAL_MECHANISM,
                    statement="Overstated mechanism.",
                    evidence_refs=("EV-301",),
                ),
            ),
            disclosed_limitations=(),
        ),
    )

    res = evaluate_multi_layer_contract(inp)
    assert res.is_consistent is False
    assert res.effective_has_perturbation is False
    assert any("treating perturbation as unverified" in w for w in res.warnings)
    assert any("CONDITIONAL inference requires matched context or verified perturbation" in b for b in res.blockers)
    assert res.policy_result is not None and res.policy_result.is_valid is False
    assert any("LLM policy violation:" in b for b in res.blockers)


def test_abstention_with_llm_explanation_expects_hard_abstention():
    inp = MultiLayerEvaluationInput(
        query_id="q-day27-05",
        context_matched=True,
        measurement_valid=True,
        evidence_ids=("EV-401",),
        uncertainty_mode=InferenceUncertaintyMode.ABSTENTION,
        allowed_hypothesis_ids=frozenset({"H1"}),
        llm_explanation_payload=LLMExplanationPayload(
            query_id="q-day27-05",
            mode="hard_abstention",
            has_perturbation_evidence=False,
            claims=[
                GroundedClaim(
                    statement="Insufficient evidence to support inference.",
                    claim_kind="observation_summary",
                    hypothesis_id="H1",
                    cited_ids=["EV-401"],
                )
            ],
        ),
    )

    res = evaluate_multi_layer_contract(inp)
    assert res.is_consistent is True
    assert res.should_abstain is True
    assert res.explanation_issues == ()
