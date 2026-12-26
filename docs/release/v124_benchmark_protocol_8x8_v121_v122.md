# v124 Benchmark Protocol: Original 8+8 vs. v121 vs. v122.3

- **Repository:** Immune Regulatory Atlas
- **Branch:** `feat/v124-next-cycle`
- **Baseline Anchor:** `main` @ `a5e5f81b9b0d7e92ab74cc009eb9c3eef39dd18c`
- **Archive Reference:** `docs/v123-archive-log` (`5874b91aa9ba2dc93ccae488498620a1d19c4728`, `docs/release/v123_closeout_verification_log.md`)
- **Companion Docs:** `docs/release/layer0_biological_core_8x8_audit.md`, `docs/release/hypothesis_mechanism_contract.md`
- **Encoding Policy:** UTF-8 without BOM, `LF` line endings

## 1. Objective

Compare the original **8+8** biological core model, **v121** (`v121.1` reconciled baseline), and **v122.3** (`v122.3-audit-ratified`) on identical independent immunological cohorts so that architectural decisions measure mechanistic explanation and prediction in addition to audit agreement.

## 2. Models Under Comparison

1. **Original 8+8 (`Layer 0` reference):** 8 primary disturbances and 8 secondary consequences with causal/feedback structure.
2. **v121 Baseline:** Historical release anchor (`v121.1-reconciled`).
3. **v122.3 Ratified:** Audit-ratified pipeline anchor (`v122.3-audit-ratified`) prior to `Layer 0` insertion.

## 3. Cohort & Leakage Controls

- Freeze independent evaluation cohorts and SHA-256 checksums prior to running comparisons.
- Deduplicate dependent observations and record provenance hashes for every input slice.
- Lock pre-registered predictions before inspecting validation targets; align predictive reporting with `TRIPOD+AI` principles without treating reporting standards as experimental proof.

## 4. Evaluation Dimensions

- **Agreement & Calibration:** Concordance across shared edges/claims, plus separation of evidence quality from model confidence.
- **Contextual Directionality:** Accuracy on context-dependent mediators (for example, `IFNG` across `Defense` vs. `Pathology` regimes).
- **Flip Disposition Accuracy:** Classification of reversals into `BLOCKED_DATA_ERROR`, `BLOCKED_UNRESOLVED_CONFLICT`, `CONTEXT_DEPENDENT_FLIP`, and `MECHANISM_CANDIDATE`.
- **Competing-Mechanism Discrimination:** Ability to distinguish primary mechanisms, alternative explanations, and null hypotheses on held-out observations.

## 5. Exit & Reporting Artifacts

- Export per-model metric tables, flip-disposition confusion matrices, and SHA-256 run receipts under a versioned `v124` benchmark directory.
- Keep exploratory `MECHANISM_CANDIDATE` findings strictly separated from external publication gates.
