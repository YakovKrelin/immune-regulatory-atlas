from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Sequence

from hypothesis_engine_v0_1.causal_claim_perturbation import CausalClaimStatus
from hypothesis_engine_v0_1.uncertainty_mode import InferenceUncertaintyMode

DEFAULT_FORBIDDEN_PHRASES: tuple[str, ...] = (
    "proves causation",
    "proves causal",
    "definitively causes",
    "establishes causality",
    "unequivocally causes",
    "guaranteed therapeutic effect",
)


class ClaimKind(str, Enum):
    """Allowed semantic categories for LLM-generated hypothesis statements."""

    CAUSAL_MECHANISM = "causal_mechanism"
    CANDIDATE_HYPOTHESIS = "candidate_hypothesis"
    OBSERVATIONAL_ASSOCIATION = "observational_association"
    ABSTENTION_RATIONALE = "abstention_rationale"


@dataclass(frozen=True)
class LLMClaimItem:
    """Single structured claim emitted by the LLM layer."""

    kind: Any
    statement: str
    evidence_refs: tuple[str, ...] = ()


@dataclass(frozen=True)
class LLMContractPayload:
    """Structured output payload produced by the LLM layer for post-validation."""

    mode: Any
    causal_status: Any
    abstained: bool
    summary: str
    claims: tuple[LLMClaimItem, ...] = ()
    disclosed_limitations: tuple[str, ...] = ()


@dataclass(frozen=True)
class LLMContractConstraints:
    """Deterministic gating constraints governing what the LLM may state."""

    mode: Any
    causal_status: Any
    should_abstain: bool = False
    has_conflict: bool = False
    forbidden_phrases: tuple[str, ...] = DEFAULT_FORBIDDEN_PHRASES


@dataclass(frozen=True)
class LLMContractPostValidationResult:
    """Result of post-validating an LLMContractPayload against LLMContractConstraints."""

    is_valid: bool
    violations: tuple[str, ...] = field(default_factory=tuple)
    matched_forbidden_phrases: tuple[str, ...] = field(default_factory=tuple)
    warnings: tuple[str, ...] = field(default_factory=tuple)


def allowed_claim_kinds_for_state(
    mode: InferenceUncertaintyMode,
    causal_status: CausalClaimStatus,
    *,
    should_abstain: bool = False,
) -> frozenset[ClaimKind]:
    """Return allowed ClaimKind values for a given inference mode and causal status."""
    if should_abstain or mode is InferenceUncertaintyMode.ABSTENTION:
        return frozenset({ClaimKind.ABSTENTION_RATIONALE})

    if (
        mode is InferenceUncertaintyMode.CONDITIONAL
        and causal_status is CausalClaimStatus.CAUSAL_CLAIM
    ):
        return frozenset(
            {
                ClaimKind.CAUSAL_MECHANISM,
                ClaimKind.CANDIDATE_HYPOTHESIS,
                ClaimKind.OBSERVATIONAL_ASSOCIATION,
            }
        )

    return frozenset(
        {
            ClaimKind.CANDIDATE_HYPOTHESIS,
            ClaimKind.OBSERVATIONAL_ASSOCIATION,
        }
    )


def _validate_non_empty_str_tuple(
    raw_seq: Any,
    field_name: str,
    errors: list[str],
) -> tuple[str, ...] | None:
    if not isinstance(raw_seq, Sequence) or isinstance(raw_seq, (str, bytes)):
        errors.append(f"{field_name} must be a sequence of non-empty strings")
        return None
    cleaned: list[str] = []
    ok = True
    for item in raw_seq:
        if not isinstance(item, str) or not item.strip():
            errors.append(f"{field_name} item must be a non-empty string, got {item!r}")
            ok = False
            continue
        cleaned.append(item.strip())
    return tuple(cleaned) if ok else None


def _validate_constraints(
    constraints: Any,
    errors: list[str],
) -> tuple[InferenceUncertaintyMode | None, CausalClaimStatus | None, bool, bool, tuple[str, ...]]:
    if not isinstance(constraints, LLMContractConstraints):
        errors.append(
            f"constraints must be an LLMContractConstraints instance, got {type(constraints).__name__}"
        )
        return None, None, False, False, ()

    c_mode = (
        constraints.mode
        if isinstance(constraints.mode, InferenceUncertaintyMode)
        else None
    )
    if c_mode is None:
        errors.append(f"Invalid constraints.mode: {constraints.mode!r}")

    c_status = (
        constraints.causal_status
        if isinstance(constraints.causal_status, CausalClaimStatus)
        else None
    )
    if c_status is None:
        errors.append(f"Invalid constraints.causal_status: {constraints.causal_status!r}")

    c_abstain = isinstance(constraints.should_abstain, bool) and constraints.should_abstain
    if not isinstance(constraints.should_abstain, bool):
        errors.append("constraints.should_abstain must be a bool")

    c_conflict = isinstance(constraints.has_conflict, bool) and constraints.has_conflict
    if not isinstance(constraints.has_conflict, bool):
        errors.append("constraints.has_conflict must be a bool")

    phrases = _validate_non_empty_str_tuple(
        constraints.forbidden_phrases, "constraints.forbidden_phrases", errors
    )
    return c_mode, c_status, c_abstain, c_conflict, phrases or ()


def post_validate_llm_contract(
    payload: Any,
    constraints: Any,
) -> LLMContractPostValidationResult:
    """Post-validate an LLMContractPayload against deterministic engine constraints."""
    errors: list[str] = []
    warnings: list[str] = []

    c_mode, c_status, c_abstain, c_conflict, forbidden_phrases = _validate_constraints(
        constraints, errors
    )

    if not isinstance(payload, LLMContractPayload):
        errors.append(
            f"payload must be an LLMContractPayload instance, got {type(payload).__name__}"
        )
        return LLMContractPostValidationResult(
            is_valid=False,
            violations=tuple(errors),
            matched_forbidden_phrases=(),
            warnings=tuple(warnings),
        )

    p_mode = (
        payload.mode if isinstance(payload.mode, InferenceUncertaintyMode) else None
    )
    if p_mode is None:
        errors.append(f"Invalid payload.mode: {payload.mode!r}")

    p_status = (
        payload.causal_status
        if isinstance(payload.causal_status, CausalClaimStatus)
        else None
    )
    if p_status is None:
        errors.append(f"Invalid payload.causal_status: {payload.causal_status!r}")

    if not isinstance(payload.abstained, bool):
        errors.append("payload.abstained must be a bool")

    clean_summary: str | None = None
    if not isinstance(payload.summary, str) or not payload.summary.strip():
        errors.append("payload.summary must be a non-empty string")
    else:
        clean_summary = payload.summary.strip()

    limitations = _validate_non_empty_str_tuple(
        payload.disclosed_limitations, "payload.disclosed_limitations", errors
    )

    if not isinstance(payload.claims, Sequence) or isinstance(
        payload.claims, (str, bytes)
    ):
        errors.append("payload.claims must be a sequence of LLMClaimItem")
        validated_claims: list[tuple[ClaimKind, str, tuple[str, ...]]] | None = None
    else:
        validated_claims = []
        claims_ok = True
        for idx, raw_claim in enumerate(payload.claims):
            if not isinstance(raw_claim, LLMClaimItem):
                errors.append(f"payload.claims[{idx}] must be an LLMClaimItem")
                claims_ok = False
                continue
            c_kind = (
                raw_claim.kind if isinstance(raw_claim.kind, ClaimKind) else None
            )
            if c_kind is None:
                errors.append(f"payload.claims[{idx}].kind is invalid: {raw_claim.kind!r}")
                claims_ok = False
            if not isinstance(raw_claim.statement, str) or not raw_claim.statement.strip():
                errors.append(f"payload.claims[{idx}].statement must be a non-empty string")
                claims_ok = False
            refs = _validate_non_empty_str_tuple(
                raw_claim.evidence_refs,
                f"payload.claims[{idx}].evidence_refs",
                errors,
            )
            if (
                c_kind is not None
                and isinstance(raw_claim.statement, str)
                and raw_claim.statement.strip()
                and refs is not None
            ):
                validated_claims.append((c_kind, raw_claim.statement.strip(), refs))
            else:
                claims_ok = False
        if not claims_ok:
            validated_claims = None

    if (
        errors
        or c_mode is None
        or c_status is None
        or p_mode is None
        or p_status is None
        or clean_summary is None
        or limitations is None
        or validated_claims is None
    ):
        return LLMContractPostValidationResult(
            is_valid=False,
            violations=tuple(errors),
            matched_forbidden_phrases=(),
            warnings=tuple(warnings),
        )

    violations: list[str] = []

    if p_mode is not c_mode:
        violations.append(
            f"payload.mode ({p_mode.value}) does not match constraints.mode ({c_mode.value})"
        )
    if p_status is not c_status:
        violations.append(
            f"payload.causal_status ({p_status.value}) does not match constraints.causal_status ({c_status.value})"
        )

    effective_abstain = c_abstain or (c_mode is InferenceUncertaintyMode.ABSTENTION)
    if effective_abstain and not payload.abstained:
        violations.append("payload.abstained must be True when abstention is active")
    elif not effective_abstain and payload.abstained:
        violations.append("payload.abstained is True while abstention is not active")

    if len(validated_claims) == 0:
        violations.append("payload.claims must contain at least one claim item")

    allowed_kinds = allowed_claim_kinds_for_state(
        c_mode, c_status, should_abstain=c_abstain
    )
    for c_kind, _, _ in validated_claims:
        if c_kind not in allowed_kinds:
            violations.append(
                f"Claim kind {c_kind.value!r} is forbidden under mode={c_mode.value!r}, status={c_status.value!r}, abstain={effective_abstain}"
            )

    requires_limitations = (
        effective_abstain
        or c_conflict
        or c_mode is InferenceUncertaintyMode.PARTIAL_CONDITIONAL
        or c_status is not CausalClaimStatus.CAUSAL_CLAIM
    )
    if requires_limitations and len(limitations) == 0:
        violations.append(
            "payload.disclosed_limitations must be non-empty under partial_conditional, abstention, non-causal status, or conflict"
        )

    text_blobs: list[str] = [clean_summary.lower()]
    text_blobs.extend(stmt.lower() for _, stmt, _ in validated_claims)
    text_blobs.extend(lim.lower() for lim in limitations)
    combined_text = "\n".join(text_blobs)

    matched_phrases: list[str] = []
    for phrase in forbidden_phrases:
        needle = phrase.lower()
        if needle in combined_text:
            matched_phrases.append(phrase)
            violations.append(f"Forbidden phrase detected in LLM output: {phrase!r}")

    return LLMContractPostValidationResult(
        is_valid=len(violations) == 0,
        violations=tuple(violations),
        matched_forbidden_phrases=tuple(matched_phrases),
        warnings=tuple(warnings),
    )