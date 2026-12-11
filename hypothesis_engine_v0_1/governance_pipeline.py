from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Sequence

from hypothesis_engine_v0_1.causal_claim_perturbation import CausalClaimStatus
from hypothesis_engine_v0_1.llm_contract_policy import (
    LLMContractConstraints,
    LLMContractPayload,
    LLMContractPostValidationResult,
    post_validate_llm_contract,
)
from hypothesis_engine_v0_1.negative_evidence_conflict import (
    NegativeEvidenceConflictPolicy,
    NegativeEvidenceConflictResult,
    evaluate_negative_evidence_conflicts,
)
from hypothesis_engine_v0_1.uncertainty_mode import InferenceUncertaintyMode


@dataclass(frozen=True)
class GovernanceGateInput:
    """Inputs for conflict escalation and optional LLM contract post-validation."""

    negative_evidence: Sequence[Any] = ()
    expected_claim_direction: Any = None
    base_mode: InferenceUncertaintyMode = InferenceUncertaintyMode.CONDITIONAL
    causal_status: CausalClaimStatus = CausalClaimStatus.CANDIDATE_MECHANISM
    conflict_policy: NegativeEvidenceConflictPolicy | None = None
    llm_payload: LLMContractPayload | None = None
    forbidden_phrases: tuple[str, ...] | None = None


@dataclass(frozen=True)
class GovernanceGateOutput:
    """Combined outcome of negative-evidence conflict gating and LLM contract check."""

    is_valid: bool
    conflict_result: NegativeEvidenceConflictResult | None
    effective_mode: InferenceUncertaintyMode | None
    should_abstain: bool
    llm_validation: LLMContractPostValidationResult | None = None
    errors: tuple[str, ...] = field(default_factory=tuple)


def run_governance_gate(gate_input: Any) -> GovernanceGateOutput:
    """Evaluate negative evidence conflicts, escalate mode/abstention, and validate LLM output."""
    if not isinstance(gate_input, GovernanceGateInput):
        return GovernanceGateOutput(
            is_valid=False,
            conflict_result=None,
            effective_mode=None,
            should_abstain=False,
            llm_validation=None,
            errors=(f"Expected GovernanceGateInput, got {type(gate_input).__name__}",),
        )

    conflict_res = evaluate_negative_evidence_conflicts(
        gate_input.negative_evidence,
        expected_claim_direction=gate_input.expected_claim_direction,
        base_mode=gate_input.base_mode,
        policy=gate_input.conflict_policy,
    )
    if not conflict_res.is_valid or conflict_res.effective_mode is None:
        return GovernanceGateOutput(
            is_valid=False,
            conflict_result=conflict_res,
            effective_mode=None,
            should_abstain=False,
            llm_validation=None,
            errors=conflict_res.errors,
        )

    llm_res: LLMContractPostValidationResult | None = None
    if gate_input.llm_payload is not None:
        if gate_input.forbidden_phrases is None:
            constraints = LLMContractConstraints(
                mode=conflict_res.effective_mode,
                causal_status=gate_input.causal_status,
                should_abstain=conflict_res.should_abstain,
                has_conflict=conflict_res.has_conflict,
            )
        else:
            constraints = LLMContractConstraints(
                mode=conflict_res.effective_mode,
                causal_status=gate_input.causal_status,
                should_abstain=conflict_res.should_abstain,
                has_conflict=conflict_res.has_conflict,
                forbidden_phrases=gate_input.forbidden_phrases,
            )
        llm_res = post_validate_llm_contract(gate_input.llm_payload, constraints)
        if not llm_res.is_valid:
            return GovernanceGateOutput(
                is_valid=False,
                conflict_result=conflict_res,
                effective_mode=conflict_res.effective_mode,
                should_abstain=conflict_res.should_abstain,
                llm_validation=llm_res,
                errors=llm_res.violations,
            )

    return GovernanceGateOutput(
        is_valid=True,
        conflict_result=conflict_res,
        effective_mode=conflict_res.effective_mode,
        should_abstain=conflict_res.should_abstain,
        llm_validation=llm_res,
        errors=(),
    )