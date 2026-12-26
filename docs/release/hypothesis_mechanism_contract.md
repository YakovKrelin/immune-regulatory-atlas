# Hypothesis Mechanism Contract (v124 Layer 0 Alignment)

- **Repository:** Immune Regulatory Atlas
- **Branch:** `feat/v124-next-cycle`
- **Baseline Anchor:** `main` @ `a5e5f81b9b0d7e92ab74cc009eb9c3eef39dd18c`
- **Archive Reference:** `docs/v123-archive-log` (`5874b91aa9ba2dc93ccae488498620a1d19c4728`, `docs/release/v123_closeout_verification_log.md`)
- **Companion Audit:** `docs/release/layer0_biological_core_8x8_audit.md`
- **Encoding Policy:** UTF-8 without BOM, `LF` line endings

## 1. Purpose

Define the mandatory contract for every mechanistic hypothesis entering the Immune Regulatory Atlas pipeline so that scoring, contradiction checks, and release gates operate on explicit biological theory rather than treating statistical scores as the primary scientific claim.

## 2. Required Contract Fields

Each hypothesis record MUST specify:

1. **Hypothesis ID & Version:** Stable identifier, parent `Layer 0` `8+8` node references, and schema version.
2. **Initial Immunological Problem:** Primary disturbance or regulatory failure under investigation.
3. **Proposed Mechanism:** Causal chain linking perturbations, cell populations, signaling pathways, feedback loops, temporal dependencies, and compensatory responses.
4. **Secondary Consequence:** Downstream tissue, cellular, or systemic state expected from the mechanism.
5. **Biological Context:** Tissue, disease state, species, developmental/age window, perturbation regime, and assay scope (for example, evaluating `IFNG` contextually rather than universally as `Defense` or `Pathology`).
6. **Competing Explanations & Null:**
   - Primary mechanism
   - At least one alternative mechanistic explanation
   - Explicit null hypothesis
   - Discriminating observation capable of separating the competing models
7. **Pre-Registered Prediction:** Testable prediction locked prior to inspecting validation cohorts.
8. **Falsification Conditions:** Concrete observations or directional reversals that refute the hypothesis in the stated context.
9. **Independent Evidence & Provenance:** Source identifiers, deduplication keys, SHA-256 artifact digests, and separation between evidence quality and model confidence.

## 3. Flip & Blocking Dispositions

Replace blanket `BLOCKED_FLIP_CRITICAL` termination with explicit dispositions:

- `BLOCKED_DATA_ERROR`: Confirmed ingestion, unit, label, or calculation defect; block until repaired and re-hashed.
- `BLOCKED_UNRESOLVED_CONFLICT`: Genuine cross-study contradiction without a validated reconciling condition; block publication.
- `CONTEXT_DEPENDENT_FLIP`: Direction reversal explained by explicit biological context; retain hypothesis for targeted validation.
- `MECHANISM_CANDIDATE`: Reproducible reversal or residual discrepancy proposing a new or revised `Layer 0` mechanism for independent testing.

## 4. Validation & Governance Boundaries

- **Evidence vs. Confidence:** Track source quality, observation independence, mechanistic coherence, prediction stability, and applicability domain separately from model confidence scores.
- **Pre-Registration & Reporting:** Enforce independent prediction checks before evaluation and align predictive reporting with `TRIPOD+AI` transparency principles without substituting reporting checklists for experimental validation.
- **Internal vs. External Gates:** Keep exploratory mechanism candidates strictly separated from external release and publication gates.
