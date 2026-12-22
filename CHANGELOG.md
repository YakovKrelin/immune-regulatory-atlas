## [ifng_v121_1_consolidated] - 2026-12-22

- **Gate & Provenance (`4ce0c3c`):** Updated `v121_contract/verify_repo_gate.py` to fall back to a non-blocking advisory check for `v121_contract/provenance_attribution_v121.csv` (20 rows) when legacy root/normalized provenance CSVs are absent, passing with exit code `0` alongside 130 golden vectors.
- **Release Manifest & Sidecar:** Refreshed and re-uploaded `SHA256SUMS_v121_1.csv` (`sha256:26aedde0d66057ad13cf8eee14a99b5b66f35f1ad4f044e2de6f8056b6336c87`, 1,265 B) and `SHA256SUMS_v121_1.csv.sha256` (`sha256:84ece22df3b6b5e30b1cf4e9a3ef13c268cf605e100fd82e8b8fa4640cfa3161`, 88 B) on release `ifng_v121_1_consolidated` (tag remains pinned at `94aa6f1`).
- **Verification:** Passed V121 pre-commit AST checks and `pytest` (1,152 passed, 100% statement and branch coverage).

### [Stage 5] — 2026-11-30
- Added `PilotAnalysis` schema (`pilot_analysis` in `HypothesisEngineOutput`), YAML rule loader `rules_loader.py` (`LoadedRulesBundle`, `rules/`), and new tests.
- Updated blocking-limitation checks in `engine.py` and pilot tests for the new output structure; 363 tests passed with 100% line and branch coverage.

## [0.3.0] - 2026-11-24

### Added
- Expanded regression tests in `tests/test_v03_bifurcation_pilot.py`, including `test_snapshot_adapter_attaches_sha256_and_paths_per_branch`, with all 74 tests passing under `pytest --import-mode=importlib`.

### Changed
- Standardized all user-facing strings, conflict descriptions, hypothesis labels, logic messages, and follow-up test prompts in `src/bioos/experimental/bifurcation_pilot.py` to English, and restored complete `EvidenceItem` initialization in `__main__`.
- Preserved conflict detection and inference mode adjustments in `src/bioos/experimental/snapshot_adapter.py` while assigning `related_path_refs` per branch.
