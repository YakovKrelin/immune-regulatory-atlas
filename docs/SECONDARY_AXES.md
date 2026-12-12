# Secondary Axes and Cross-Axis Integration Architecture

## Overview
The Immune Regulatory Atlas models 16 axes total (8 primary axes and 8 secondary axes) on top of the `hypothesis_engine_v0_1` core, enforcing `NOT_MEASURED` handling for missing signals and `strict` / `conservative` inference modes.

## Secondary Axes Bundle (`hypothesis_engine_v0_1/secondary_axes.py`)
The default bundle (`config/secondary_axes_all_8.yaml`, `bundle_id: secondary_axes_full_01`) defines 8 secondary axes evaluated from upstream axis states (`state` and `confidence`):

- `INHYP_` — Hypoxic-inflammatory coupling (`HYPOXIC_INFLAMMATORY_SYNERGY`)
- `INIFN_` — Inflammation-interferon coupling (`COORDINATED_TYPE1_INFLAMMATORY_BURST`)
- `INTNIL1_` — TNF / IL-1 cytokine axis coupling (`DUAL_CYTOKINE_STORM_CASCADE`)
- `HYPCMP_` — Hypoxia-complement coupling (`COMPOSITIONAL_MYELOID_HYPOXIA_SHIFT`)
- `IFNAP_` — Interferon-antigen presentation coupling (`COUPLED_IFN_ANTIGEN_PRESENTATION`)
- `REGINF_` — Immune regulation-inflammation coupling (`COMPENSATED_RESTRAINED_INFLAMMATION`)
- `REGTME_` — Immune regulation-tumor microenvironment coupling (`IMMUNOSUPPRESSED_EXCLUDED_TME`)
- `SYS_` — Multi-axis systemic integration (`SYSTEMIC_HYPERACTIVATION`)

### Rule Evaluation Semantics
1. **Condition matching (`_matches_condition`):** Rejects `None` inputs and `MIXED` or `NOT_MEASURED` states, requires `confidence >= min_confidence`, and checks `state` or `allowed_states`.
2. **Conflict triggers:** Counts opposing/conflicting upstream axes (`MIXED` or `DOWN`) against `min_conflicting_or_opposing_axes` and caps confidence at `conflict_policy.confidence_cap_on_conflict` (default `0.50`).
3. **Aggregations:** Evaluates `min_active_axes` (scaling mean confidence by `0.88`) and `required_state_across_measured` (`min_measured_axes`), returning `BASELINE` (`0.50`) when no rule matches.

## Cross-Axis Layer and Integration Modules
- **Cross-axis policy and evaluator (`cross_axis_evaluator.py`, `cross_axis_schema.py`, `rules/cross_axis_edges.draft.yaml`):** Enforces context completeness (`organism`, `cell_type`, `order`, `oxygen_level`, `timepoint`), rejects `TBD` or missing context with `abstention` (`definitive=False`), downgrades or abstains on ambiguous temporal windows or RNA-only shared markers (`non_separable` / `abstention`), and caps shared-marker confidence at `min_axis_confidence`.
- **Integration modules (12 factors, 4 hypotheses, 4 conflicts, 4 measurements, 4 cross-axis links each):**
  - `immune_regulation_inflammation_integration.yaml` (`IMM_INF_*`)
  - `immune_regulation_tumor_microenvironment_integration.yaml` (`IMM_TME_*`)
  - `systemic_integration.yaml` (`SYS_INT_*`)
