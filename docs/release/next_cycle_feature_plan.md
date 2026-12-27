# Next Cycle Feature Work (`v123`)

- **Branch:** `feat/v123-next-cycle`
- **Frozen `v122` baseline (`main` & `origin/main`):** `9d492d8e62dae6b8c4722ddb0e4a19371551457f` (supersedes prior PR #14/#15 baseline `315ec711737219438fd7a288515ca953c4871608`)
- **Contract namespace:** `v123_contract/` (scaffolded on `feat/v123-next-cycle`; keep `v121_contract/`, `v122_contract/`, and root `RELEASE_GATE_STATUS.md` immutable)
- **Audit store namespace:** `%LOCALAPPDATA%\ImmuneRegulatoryAtlas\audit\v123_release_receipts.jsonl` (do not mutate `v122_release_receipts.jsonl`; archive `v122` receipts off-repo before appending `v123` entries)

## Immutable Historical Anchors

- **Tags (`origin` & local parity verified):** `v121.1`, `v121.1-closeout`, `v121.1-reconciled`, `v122.0-reconciled`, `v122.3-audit-ratified`
- **Root gate:** `RELEASE_GATE_STATUS.md` (`ee2fc02b2c057fd7824f93ebbb9c8175921d8ed5009a07d00686d587c0ad531a`)
- **v121 gate:** `v121_contract/RELEASE_GATE_STATUS.md` (`500248e7417ce96984b06415dad692d53302c9fd7da259ef14dba918d4896019`)
- **v122 contract:**
  - `v122_contract/SHA256SUMS_v122.csv` (`69604246ff0cbfc5f7e4a1b80f89de07bfc6adb7e01a62e67b8d477819ee9450`)
  - `v122_contract/SHA256SUMS_v122.csv.sha256` (`284b424c7b42b1eb53d24ca8ccc1a64ce53143b516fc558437be0ccad2365726`)
  - `v122_contract/signoff_v122_draft.json` (`4413e498cb16e4a178c7045bf98e52f668a790cc3523bca8bdc1ea00fb29e566`)
  - `v122_contract/RELEASE_GATE_STATUS_v122.md` (`d0d5840f4bc80923b98e37469df6e88c6c8fda0fd0e18782156e411963085e3c`)

## Scientific Architecture Scope (`v123`)

1. **Evidence-Tiered Ingestion & Provenance**
   - Separate raw assays, curated regulatory claims, and exploratory hypotheses (`hypotheses/` namespace quarantined from release gates).
   - Require modality, perturbation class, tissue/lineage context, donor/sample `n` (separate from cell count), and normalization parameters on every edge.
2. **Evidence-Graded Causal Modeling**
   - Grade regulatory edges explicitly by support class: interventional perturbation (CRISPR, knockout, blockade, cytokine stimulation), longitudinal clinical response, chromatin/motif + co-variation, or observational association.
   - Store directionality (`activates`, `represses`, `modulates`, `colocalizes`), effect size, confidence/FDR intervals, and negative/null control diagnostics.
3. **Cross-Cohort Replication & Gate Separation**
   - Require replication across independent cohorts or held-out donors before promoting any module to a reconciled `v123` tier.
   - Keep cryptographic contract parity (`SHA256SUMS_v123.csv` + sidecar) distinct from scientific gate pass/fail criteria in `v123_contract/RELEASE_GATE_STATUS_v123.md`.

## Planned `v123_contract/` Deliverables

- `v123_contract/evidence_tiers_schema.json` — formal schema for evidence grades, covariates, and replication thresholds.
- `v123_contract/causal_edges_v123.csv` — initial evidence-graded edge table scoped to `feat/v123-next-cycle`.
- `v123_contract/SHA256SUMS_v123.csv` and `v123_contract/SHA256SUMS_v123.csv.sha256` — row- and blob-level integrity manifests.
- `v123_contract/RELEASE_GATE_STATUS_v123.md` — combined parity and scientific-replication signoff report.

## Exit Criteria Before `v123` PR

- Clean diff scoped to `docs/release/next_cycle_feature_plan.md` and `v123_contract/` (zero edits to `v121_contract/`, `v122_contract/`, or root `RELEASE_GATE_STATUS.md`).
- Off-repo SHA-256 backup verified for `v122_release_receipts.jsonl`.
- Fresh SHA-256 manifest verification and CI checks passing on `feat/v123-next-cycle`.

## v123 Scaffolding Closeout
- **Date:** 2026-12-26
- **Baseline (`main`):** `eb97357edb101f255e28680db89f0dbab6eb6d29` (fast-forwarded from `9d492d8e62dae6b8c4722ddb0e4a19371551457f`)
- **Pull Request:** `#17` squash-merged (`chore(v123): scaffold v123_contract and update next-cycle feature plan`, 4/4 CI checks passed)
- **Branch Cleanup:** `feat/v123-next-cycle` removed (remote deleted; local branch deleted)
- **Contract Parity:** `v123_contract/` verified (`3/3` entries in `SHA256SUMS_v123.csv` matched)
- **Preserved Anchors:** All 5 tags (`v121.1`, `v121.1-closeout`, `v121.1-reconciled`, `v122.0-reconciled`, `v122.3-audit-ratified`), `v121`/`v122` gate files, and off-repo `v122` audit store (`c29b59c4...906a`) intact

## Next Cycle Feature Work (`v125`)

- **Branch:** `feat/v125-next-cycle` (scaffold commit `fd1fba5`, synced with `origin/feat/v125-next-cycle`)
- **Frozen `v124` baseline (`main` & `origin/main`):** `f121954` (annotated tag `v124-closeout-f121954`, tag object `25d8f19`; superseding prior `v122` baseline `9d492d8`)
- **Contract namespace:** `v125_contract/` (initial draft scaffolded with `RELEASE_GATE_STATUS_v125.md` and `SHA256SUMS_v125.csv`; keep `v121_contract/`, `v122_contract/`, `v123_contract/`, `v124_contract/`, and root `RELEASE_GATE_STATUS.md` immutable)
- **Verification & hygiene records:** `docs/release/v124_closeout_verification_82034d4.json` and `docs/release/v124_repo_hygiene_report_476de2d.json`
- **Audit store namespace:** `%LOCALAPPDATA%\ImmuneRegulatoryAtlas\audit\v125_release_receipts.jsonl` (do not mutate prior release receipt logs; keep `*.sha256` sidecars ignored via `.git/info/exclude:7:*.sha256`)

## Scope & Exit Gates (`v125`)

1. **Cohort & Axis Coverage Expansion**
   - Build on the `v124` IFNG pilot v2 benchmark baseline (`40/40` joined rows, `25/15` `v121.1` pass/fail, `40/40` `v122.3` `weak_inference`, `0/96` axis coverage) without altering frozen `cohorts/v124_ifng_pilot_v2/` slices.
   - Address the archived backup gap noted at closeout (`_archive_pre_release/v124_cohort_benchmark_backups/engine_inputs_pre_patch_bak/` having `0/40` JSONs) by documenting whether a replacement snapshot is required.
2. **Contract & Checksum Ratification**
   - Add any `v125` schema, cohort freeze, or gate artifacts under `v125_contract/` and regenerate `v125_contract/SHA256SUMS_v125.csv` (UTF-8 no-BOM, LF-only) before opening the `v125` release PR.
   - Confirm `git status --short --branch` shows `0` non-sidecar untracked files and parity with `origin/feat/v125-next-cycle` prior to squash-merge into `main`.
