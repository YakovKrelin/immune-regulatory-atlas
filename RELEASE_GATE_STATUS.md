# Immune Regulatory Atlas (V121) — Release Gate Status

- **Date:** 2026-12-19
- **Internal Research Use Only:** **APPROVED** (exploratory, contract-tagged; V0.2 report quarantine active)
- **External Claims / Publication:** **BLOCKED**

---

## Verified Remediation & Audit State
- **Class A Repair (Phase 13):** `RUN_V121_FULL_AUDIT.ps1` backed up (`audits\plan_exec_20261219_200501\backups\`) and guarded with `Set-StrictMode -Version Latest` and `$ErrorActionPreference = 'Stop'`.
- **Canonical Scoring Module:** `ScoringContract.V121.Canonical.ps1` created (normalized max per spec §5.3); 7-body AST fracture and `sum` vs. `max` contract duality remain documented.
- **Re-Baselined Manifest:** `audits\plan_exec_20261219_200501\phase16_sha256_manifest.csv` recorded post-edit.
- **Per-Profile Stability:** `audits\plan_exec_20261219_200501\per_profile_stability.csv` exported (worst-family stability tracked alongside pooled metrics).
- **V0.2 Quarantine:** `gold_01_tnfa_stage_v02.json`, `neg_01_agreement_v02.json`, `neg_02_underdetermined_v02.json`, and `neg_03_pure_confounder_v02.json` remain excluded from `Test-HypothesisGatesV1` inputs.
- **Draft 2020-12 Schema Gate (Phase 8 — PASS / Envelope Contract):** `schemas\evidence_record.schema.json` and `schemas\snapshot_replay.schema.json` remain valid and untouched; `schemas\biological_case.schema.json` validates **9/9** biological cases (including optional/nullable `context` and `observations` on `case_002` and `case_003`).

## Remaining Gates Blocking External Release
1. Complete authority sign-off on the canonical scoring contract across all 7 `Get-ScoreWithCustomExponentsV121` call sites.
2. Split the 24-row comma-joined `ResponsibleStudy` lineage entries and complete domain review of `STUDY_IFNG_DEFENSE_01`.

## V121.1 SHA-256 Release Receipt (release_sha256_receipt_v121_1_20261220_041159.json)
- Generated UTC: 2026-12-20T02:11:59.6980726Z
- Shadow archived: True
- Defense hypothesis: scoring_parity_verified=True, scientific_publication_gate=PASS_DEDUP_ONLY
- Pathology hypothesis: scoring_parity_verified=True, scientific_publication_gate=BLOCKED_FLIP_CRITICAL
- `v121_contract/ScoringContract.V121.Canonical.ps1` (5851 B): `5BDD62CB608CFD94410D0619E8D46A1E2B1D41BBB92B7A5B05F83E1E10D6BDED`
- `v121_contract/provenance_attribution_v121.csv` (6101 B): `A84760AD0B48D5464C0F021FE533C396DE867A428A754841A366D24F6288F933`
- `v121_contract/domain_review_queue_v121.csv` (351 B): `012CAEBE35CF3CDAA129AD9513E886F42F241E30E7087E67F8CFC5AFE04C498D`
---

## v122.3 Post-Prune Audit Snapshot (2026-12-21T01:26:18Z)
- **Reviewer:** Yakov Krelin
- **Sign-Off Checklist (IFN-Gamma V121.1 Domain Sign-Off Checklist):** Items 1-4 marked complete (deduplication ratified for STUDY_IFNG_DEFENSE_01 / CG_IFNG_DEFENSE_01, flip adjudication recorded for STUDY_IFNG_PATHOLOGY_01, band-shift audit checked, release disposition noted).
- **Slice & Ledger State:** ifng_v121_slice.json rows=7, placeholders=0, predictions_chain.jsonl lines=72, chain_ok=True (head=172559093446).
- **Backup Archive:** audits/v122_3_bak_archive_20261221T011225Z verified (10/10 SHA-256 entries, 0 failures).
- **Calibration & Pruning Gate:** **LOCKED** (PRUNE_DRY_EXIT=2, real_blind=3/30, studies=7/10, real-subset kappa=0.5, full-slice paired_kappa=0.5758; real_ifng_claims_draft.csv still has 87 TODO_ cells blocking merge).
---

## v122.3 Post-Apply Audit Snapshot (2026-12-21T01:39:45Z)
- **Reviewer:** Yakov Krelin
- **Sign-Off Checklist (IFN-Gamma V121.1 Domain Sign-Off Checklist):** Items 1-4 complete (deduplication ratified for STUDY_IFNG_DEFENSE_01 / CG_IFNG_DEFENSE_01, flip adjudication recorded for STUDY_IFNG_PATHOLOGY_01, band-shift audit checked, release disposition noted).
- **Slice & Ledger State:** ifng_v121_slice.json rows=7, predictions_chain.jsonl lines=93, chain_ok=True (head=1a1c657dbd25; file_sha12=e90f294f789b).
- **Backup Archive:** audits/v122_3_bak_archive_20261221T011225Z verified (10/10 SHA-256 entries, 0 failures).
- **Calibration & Pruning Gate:** **LOCKED** (PRUNE_DRY_EXIT=2, real_blind=3/30, studies=7/10, kappa=0.5, paired_kappa=0.5758; manual --apply no-op on gates; real_ifng_claims_draft.csv still has 29 rows / 87 TODO_ cells blocking merge).
---

## v122.3 Post-Import Audit Snapshot (2026-12-21T01:50:33Z)
- **Reviewer:** Yakov Krelin
- **Sign-Off Checklist (IFN-Gamma V121.1 Domain Sign-Off Checklist):** Items 1-4 complete (deduplication ratified for STUDY_IFNG_DEFENSE_01 / CG_IFNG_DEFENSE_01, flip adjudication recorded for STUDY_IFNG_PATHOLOGY_01, band-shift audit checked, release disposition noted).
- **Slice & Ledger State:** ifng_v121_slice.json rows=7, predictions_chain.jsonl lines=107, chain_ok=True (head=bd4f97e9cf6e; last merge blocked at exit 2 with 87 TODO_ cells and 10 placeholder study IDs, so import was a no-op).
- **Backup Archive:** audits/v122_3_bak_archive_20261221T011225Z verified (10/10 SHA-256 entries, 0 failures).
- **Calibration & Pruning Gate:** **LOCKED** (PRUNE_DRY_EXIT=2, real_blind=3/30, studies=7/10, kappa=0.5, paired_kappa=0.5758, placeholder=True; merge still blocked on 29 draft rows / 87 TODO_ cells).
