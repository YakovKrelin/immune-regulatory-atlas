from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Sequence

from hypothesis_engine_v0_1.causal_claim_perturbation import CausalClaimStatus
from hypothesis_engine_v0_1.llm_contract import (
    LLMExplanationPayload,
    PostValidationIssue,
    validate_llm_explanation,
)
from hypothesis_engine_v0_1.llm_contract_policy import (
    LLMContractConstraints,
    LLMContractPayload,
    LLMContractPostValidationResult,
    post_validate_llm_contract,
)
from hypothesis_engine_v0_1.uncertainty_mode import InferenceUncertaintyMode


@dataclass(frozen=True)
class MultiLayerEvaluationInput:
    """Unified inputs across all 7 layers for a hypothesis evaluation turn."""

    query_id: str
    context_matched: bool = True
    context_reasons: tuple[str, ...] = ()
    measurement_valid: bool = True
    measurement_reasons: tuple[str, ...] = ()
    evidence_ids: tuple[str, ...] = ()
    perturbation_verified: bool = False
    causal_status: CausalClaimStatus = CausalClaimStatus.NO_CAUSAL_CLAIM
    uncertainty_mode: InferenceUncertaintyMode = InferenceUncertaintyMode.ABSTENTION
    has_conflict: bool = False
    negative_evidence_count: int = 0
    negative_evidence_ids: tuple[str, ...] = ()
    allowed_hypothesis_ids: frozenset[str] = frozenset()
    llm_explanation_payload: LLMExplanationPayload | dict[str, Any] | None = None
    llm_policy_payload: LLMContractPayload | None = None
    llm_policy_constraints: LLMContractConstraints | None = None


@dataclass(frozen=True)
class MultiLayerIntegrationResult:
    """Aggregated validation outcome across all 7 layers."""

    query_id: str
    is_consistent: bool
    effective_has_perturbation: bool
    should_abstain: bool
    allowed_source_ids: frozenset[str]
    blockers: tuple[str, ...] = field(default_factory=tuple)
    warnings: tuple[str, ...] = field(default_factory=tuple)
    explanation_issues: tuple[PostValidationIssue, ...] = field(default_factory=tuple)
    policy_result: LLMContractPostValidationResult | None = None


def _expected_explanation_mode(
    uncertainty_mode: InferenceUncertaintyMode,
    should_abstain: bool,
) -> str:
    if should_abstain or uncertainty_mode is InferenceUncertaintyMode.ABSTENTION:
        return "hard_abstention"
    if uncertainty_mode is InferenceUncertaintyMode.CONDITIONAL:
        return "conditional_inference"
    return "weak_inference"


def evaluate_multi_layer_contract(
    data: MultiLayerEvaluationInput,
) -> MultiLayerIntegrationResult:
    """Validate coherence across context, measurement, evidence, perturbation,
    uncertainty, negative evidence, and LLM contract layers.
    """
    blockers: list[str] = []
    warnings: list[str] = []

    if not data.query_id or not data.query_id.strip():
        blockers.append("query_id must be a non-empty string.")

    if not data.context_matched:
        reason = "; ".join(data.context_reasons) if data.context_reasons else "context mismatch"
        blockers.append(f"Context layer failed: {reason}")

    if not data.measurement_valid:
        reason = "; ".join(data.measurement_reasons) if data.measurement_reasons else "measurement invalid"
        blockers.append(f"Measurement layer failed: {reason}")

    allowed_sources: set[str] = {
        eid.strip() for eid in (*data.evidence_ids, *data.negative_evidence_ids) if isinstance(eid, str) and eid.strip()
    }
    if not allowed_sources:
        warnings.append("No evidence or negative-evidence IDs registered in layer state.")

    effective_perturbation = bool(
        data.perturbation_verified
        and data.causal_status is CausalClaimStatus.CAUSAL_CLAIM
    )
    if data.perturbation_verified and data.causal_status is not CausalClaimStatus.CAUSAL_CLAIM:
        warnings.append(
            f"Perturbation flag is True but causal_status is {data.causal_status.value}; treating perturbation as unverified for causal claims."
        )

    if data.negative_evidence_count > 0 or len(data.negative_evidence_ids) > 0:
        neg_count = max(data.negative_evidence_count, len(data.negative_evidence_ids))
        warnings.append(f"Negative evidence present ({neg_count} item(s)); causal certainty constrained.")

    should_abstain = (
        data.uncertainty_mode is InferenceUncertaintyMode.ABSTENTION
        or not data.measurement_valid
        or (not data.context_matched and not allowed_sources)
    )

    if (
        data.uncertainty_mode is InferenceUncertaintyMode.CONDITIONAL
        and not effective_perturbation
        and not data.context_matched
    ):
        blockers.append("CONDITIONAL inference requires matched context or verified perturbation.")

    explanation_issues: list[PostValidationIssue] = []
    if data.llm_explanation_payload is not None:
        expected_mode = _expected_explanation_mode(data.uncertainty_mode, should_abstain)
        exp_res = validate_llm_explanation(
            data.llm_explanation_payload,
            allowed_source_ids=allowed_sources,
            allowed_hypothesis_ids=set(data.allowed_hypothesis_ids),
            expected_mode=expected_mode,
            has_perturbation_evidence=effective_perturbation,
        )
        explanation_issues.extend(exp_res.issues)
        if not exp_res.is_valid:
            for issue in exp_res.issues:
                blockers.append(f"LLM explanation [{issue.code}]: {issue.message}")

    policy_result: LLMContractPostValidationResult | None = None
    if data.llm_policy_payload is not None:
        constraints = data.llm_policy_constraints or LLMContractConstraints(
            mode=data.uncertainty_mode,
            causal_status=data.causal_status,
            should_abstain=should_abstain,
            has_conflict=data.has_conflict or (data.negative_evidence_count > 0),
        )
        policy_result = post_validate_llm_contract(data.llm_policy_payload, constraints)
        if not policy_result.is_valid:
            for v in policy_result.violations:
                blockers.append(f"LLM policy violation: {v}")

    return MultiLayerIntegrationResult(
        query_id=data.query_id,
        is_consistent=len(blockers) == 0,
        effective_has_perturbation=effective_perturbation,
        should_abstain=should_abstain,
        allowed_source_ids=frozenset(allowed_sources),
        blockers=tuple(blockers),
        warnings=tuple(warnings),
        explanation_issues=tuple(explanation_issues),
        policy_result=policy_result,
    )
