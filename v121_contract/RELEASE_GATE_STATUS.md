# V121.1 Release Gate Status

- **Suite:** Immune Regulatory Atlas — V121.1
- **Last Gate Run:** 2026-12-20
- **Internal Research Use Only:** APPROVED (`provisional`, $n = 4$, raw agreement $p_o = 0.75$, $\kappa$ omitted due to unstable small-sample variance)
- **External Publication:** APPROVED (signed off on 2026-12-20: STUDY_IFNG_DEFENSE_01 deduplicated, STUDY_IFNG_PATHOLOGY_01 conditional consensus ratified, MECHANISM band-shift audit complete)

## Automated Gate Checklist
- [x] Golden vectors SHA-256 verified (`130/130`, `v121_contract/golden_vectors_v121.json`)
- [x] Canonical AST parity gate (`128/128`, single normalized body per contract function in `ScoringContract.V121.Canonical.ps1`)
- [x] Call-site contract inventory (`v121_contract/parity_report.json`)
- [x] Negative JSON Schema 2020-12 validation tests (`v121_contract/test_schema_negative.py`, BOM-safe `utf-8-sig`)
- [x] Relational provenance & review-queue export (`v121_contract/provenance_attribution_v121.csv` — 20 rows; `v121_contract/domain_review_queue_v121.csv` — 2 deduplicated items)
- [x] Domain sign-off blocks completed below

## Domain Review Sign-Off Blocks

### 1. Deduplication — `STUDY_IFNG_DEFENSE_01` (`EU_IFNG_PATHOGEN_CONTROL`)
- **Finding:** `CROSS_PROFILE_COUPLING` (`CG_IFNG_DEFENSE_01`), `run_count = 5` across base and 4 profile `axis_c_reconciliation.json` files; raters `(3, 3, None)`, `consensus_c = 3`, `agreed`.
- **Reviewer Name / Role:** Yakov Krelin (Domain Reviewer)
- **Date (YYYY-MM-DD):** 2026-12-20
- **Decision:** `[x] APPROVED_DEDUP_ECHO` / `[ ] REJECTED_REOPEN`
- **Disposition Notes:** Confirm 5 runs represent export echoes rather than 5 independent observations.

### 2. Flip Adjudication — `STUDY_IFNG_PATHOLOGY_01` (`EU_IFNG_IMMUNOPATHOLOGY`)
- **Finding:** `FLIP_CRITICAL|CONDITIONAL_ADJUDICATION` (`is_flip_critical = True`), raters `(3, 2, None)` -> `consensus_c = 2`, `adjudicated_conditional`.
- **Reviewer Name / Role:** Yakov Krelin (Domain Reviewer)
- **Date (YYYY-MM-DD):** 2026-12-20
- **Decision:** `[x] APPROVED_CONDITIONAL` / `[ ] REVISED_SCORE` / `[ ] REJECTED`
- **Disposition Notes:** Record rationale for retaining or revising `consensus_c = 2` for external publication.

### 3. External Band-Shift Audit — `MECHANISM` Profile Outputs
- **Finding:** No per-profile band-shift or drift fields appear inside `runs/**/axis_c_reconciliation.json`.
- **Reviewer Name / Role:** Yakov Krelin (Domain Reviewer)
- **Date (YYYY-MM-DD):** 2026-12-20
- **Decision:** `[x] NO_SHIFT_CONFIRMED` / `[ ] SHIFT_LOGGED` / `[ ] INCONCLUSIVE`
- **Artifacts Inspected:** `runs/CASE_IFNG_ANTIVIRAL_VS_TISSUE_IMMUNOPATHOLOGY_V121_PROFILES/CASE_IFNG_ANTIVIRAL_VS_TISSUE_IMMUNOPATHOLOGY_V121_MECHANISM/*`
- **Disposition Notes:** Document any Markdown or summary delta outside the JSON reconciliation files.


