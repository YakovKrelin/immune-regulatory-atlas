# v124 Cohort Benchmark Closeout Summary

- **Status:** Closed for record-keeping (with backup recovery caveat)
- **Generated (UTC):** 2026-12-27T00:19:04Z
- **Repository Branch / Commit:** `main` at `d560ce8`
- **Cohort:** 40 ``IFNG`` pilot v2 slices

## Artifact & Integrity Checks

- **Joined CSV:** ``audits/v124_cohort_benchmark_run/v124_joined_v121_v122.csv`` (3,282 B, UTF-8 no-BOM, LF, 40/40 rows)
- **Header Schema:** 10/10 exact match (``slice_id``, ``v121_passed``, ``v121_net_score``, ``v121_dir``, ``v122_mode``, ``v122_valid``, ``v122_missing_cnt``, ``axis_measured``, ``h1_decision``, ``h1_tier``)
- **SHA-256 Sidecar:** `e3d0541d53400802f1dde8754c21c8845bcacd46bf64ecc48be03f25bee727a7` (matches `v124_joined_v121_v122.csv.sha256`, ignored via `.git/info/exclude:7:*.sha256`)
- **Slice ID Parity:** 40/40 exact match across ``v124_benchmark_receipt.json``, ``engine_inputs/``, ``engine_outputs_patched/``, and ``v124_joined_v121_v122.csv``
- **Run Directory Footprint:** 125 baseline files (1356505 bytes), excluding `CLOSEOUT_v124.md`

## Benchmark & Engine State

- **``v121.1`` Pass / Fail:** 25 / 15
- **``v122.3`` Engine Mode:** ``weak_inference`` on 40/40 slices (0 missing mandatory fields, 0 parse errors)
- **Axis Coverage:** 0/96 (``not_assessed``, ``LOW`` tier; all 160 H1-H4 slots ``not_assessed``)

## Housekeeping & Caveats

- Moved ``engine_inputs_pre_patch_bak/`` out of the run directory to ``_archive_pre_release/v124_cohort_benchmark_backups/engine_inputs_pre_patch_bak/``.
- **Backup Warning:** Archived backup directory contains **0 files** (0/40 pre-patch JSON snapshots); rollback copies are not available locally.
- **Git Working Tree:** ``audits/v124_cohort_benchmark_run/`` remains untracked (``??``) on ``main``.
