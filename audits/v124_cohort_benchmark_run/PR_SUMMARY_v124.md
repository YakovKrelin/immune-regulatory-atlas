# PR Summary: `feat/v124-cohort-benchmark` (`ed503ec`)

## What Changed
- Added `scripts/run_v124_cohort_benchmark.py` (134 lines) to verify SHA-256 hashes of all 40 locked `IFNG` pilot v2 slices against `v124_contract/cohort_freeze_manifest_v124.json`, record `8+8` axis anchors, quarantine `status_label == "candidate"` slices under `--quarantine-mechanism-candidates`, and execute optional adapter hooks for `v121.1` (`scripts/score_observations.py`) and `v122.3` (`hypothesis_engine_v0_1.cli --json --no-strict`).
- Keeps generated scratch receipts (`audits/v124_cohort_benchmark_run/`) out of the PR commit.

## Benchmark Findings (40 Frozen Slices)
- **Integrity & quarantine:** 40/40 SHA-256 verified; 40/40 quarantined (`status_label == "candidate"`).
- **`v121.1` (`score_observations.py`):** `rc=0:40`; 25 passed (`net_score = 0.5`, all `increase`), 15 failed (`net_score = 0.0`: 10 `bidirectional`, 5 `null_effect`; 0 `decrease`); mean `0.3125`, median `0.5`.
- **`v122.3` (`hypothesis_engine_v0_1.cli`):** `rc=0:40`, `validation_passed = True`, 40/40 `hard_abstention` due to adapter-omitted `context.organism`, `target.level`, and `context.study_design.control`.

## Verification Checklist
- [x] Branch is `feat/v124-cohort-benchmark` tracking `origin/feat/v124-cohort-benchmark` at `ed503ec`.
- [x] `py_compile` passes on `scripts/run_v124_cohort_benchmark.py`.
- [x] `pytest tests/test_score_observations_cli.py hypothesis_engine_v0_1/test_cli_all.py -q` passes.
- [ ] Decide whether to populate `context.organism`, `target.level`, and `context.study_design.control` in `engine_inputs/` before claiming non-abstaining `v122.3` parity.
- [ ] Confirm `audits/v124_cohort_benchmark_run/` stays untracked/excluded from the PR diff.
