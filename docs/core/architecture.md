# Core Architecture Overview

The repository combines two main Python code paths alongside declarative YAML rule bundles and JSON schemas:

- **`hypothesis_engine_v0_1/`**: Hypothesis evaluation engine (`engine.py`, `schemas.py`, `cli.py`, `api.py`), deterministic and LLM-backed renderers (`renderer.py`, `ollama_renderer.py`), security/schema post-processing (`postprocessor.py`), contracts (`llm_contract.py`, `llm_contract_policy.py`), and 7-layer integration (`multi_layer_integration.py`).
- **`src/bioos/`**: Graph causality, pathway aggregation/filtering, metric normalization/ranking, snapshot engine, and FastAPI/CLI interfaces (`main.py`, `cli.py`, `engine_bridge.py`).
- **`src/immune_regulatory_atlas/` & `src/`**: Axis completeness, cross-axis evaluation, inference modes, rule bundle validation, and conflict/evidence scoring modules.

## Seven-Layer Evaluation Flow

`multi_layer_integration.py` (`MultiLayerEvaluationInput` and `evaluate_multi_layer_contract`) checks consistency across seven layers:

1. **Context layer**: `context_matched` and `context_reasons` (`context_matching_layer.py`, `context_schema.py`).
2. **Measurement layer**: `measurement_valid` and `measurement_reasons` (`measurement_validator.py`, `measurement_level.py`).
3. **Evidence layer**: `evidence_ids` (`evidence_layer.py`, `evidence_record.py`, `evidence_scoring.py`).
4. **Perturbation layer**: `perturbation_verified` and `CausalClaimStatus` (`perturbation_layer.py`, `perturbation_schema.py`, `causal_claim_perturbation.py`).
5. **Uncertainty layer**: `uncertainty_mode` (`InferenceUncertaintyMode` in `uncertainty_mode.py`, `uncertainty_schema.py`, `uncertainty_layer.py`).
6. **Negative evidence layer**: `negative_evidence_count` and `negative_evidence_ids` (`negative_evidence_schema.py`, `negative_evidence_conflict.py`).
7. **LLM contract layer**: `llm_explanation_payload` (`validate_llm_explanation`) and `llm_policy_payload` / `llm_policy_constraints` (`post_validate_llm_contract`).
