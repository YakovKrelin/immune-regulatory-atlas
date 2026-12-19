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
