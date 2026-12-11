# Perturbation Layer

The Perturbation layer determines whether experimental intervention data supports causal claims or restricts output to candidate mechanisms or non-causal observations.

## Key Modules

- **`hypothesis_engine_v0_1/perturbation_schema.py` & `perturbation_layer.py`**: Defines `PerturbationSpec`, `PerturbationType`, `ExpectedEffectDirection`, `PerturbationLayer`, and `validate_perturbation`.
- **`hypothesis_engine_v0_1/causal_claim_perturbation.py`**: Implements `evaluate_causal_claim_eligibility` returning `CausalClaimAssessment` with `CausalClaimStatus`:
  - `CAUSAL_CLAIM`: Valid perturbation with `has_perturbation=True`.
  - `CANDIDATE_MECHANISM`: Valid observation-only input (`has_perturbation=False`).
  - `NO_CAUSAL_CLAIM`: Missing or invalid perturbation specification.

## Gating Rules in Engine & LLM Contracts

- In `multi_layer_integration.py`, `effective_has_perturbation` is `True` only when both `perturbation_verified` is `True` and `causal_status` is `CausalClaimStatus.CAUSAL_CLAIM`.
- When `perturbation_verified` is `True` but `causal_status` is not `CAUSAL_CLAIM`, the integration layer records a warning and treats perturbation as unverified for causal claims.
- Without effective perturbation evidence, `validate_llm_explanation` flags causal phrasing (`forbidden_causal_claim_without_perturbation`) and `post_validate_llm_contract` restricts allowed `ClaimKind` values (`allowed_claim_kinds_for_state`).
