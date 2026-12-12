# Evidence Layer

The Evidence layer models and scores empirical records that support or contradict biological hypotheses and gates LLM citations.

## Key Modules

- **`hypothesis_engine_v0_1/evidence_record.py` & `evidence_layer.py`**: Defines `EvidenceRecord`, `EvidenceType`, `EvidenceStrength`, and `EvidenceLayer`.
- **`hypothesis_engine_v0_1/evidence_scoring.py` & `evidence_tier_calibration.py`**: Scores evidence and calibrates evidence tiers and status (`SUPPORTED`, `CONTRADICTED`, etc.).
- **`hypothesis_engine_v0_1/negative_evidence_schema.py` & `negative_evidence_conflict.py`**: Captures negative evidence records and detects conflicts against positive/directional claims.
- **`hypothesis_engine_v0_1/postprocessor.py`**: Verifies `supporting_evidence` and `contradicting_evidence` IDs against allowed evidence IDs and flags unflagged dual-sided conflicts.

## LLM & Multi-Layer Integration Rules

- `evaluate_multi_layer_contract` collects `evidence_ids` and `negative_evidence_ids` into `allowed_source_ids`.
- LLM explanations (`GroundedClaim.cited_ids`) and policy claims (`LLMClaimItem.evidence_refs`) are validated against verified sources and inference mode (`hard_abstention`, `conditional_inference`, or `weak_inference`).
- When negative evidence is present (`negative_evidence_count > 0` or non-empty `negative_evidence_ids`), warnings are emitted and causal certainty is constrained.
