# feat(cross-axis): complete 6/6 YAML ownership migration with v4 parity diffs

## Summary
Migrates all 6 cross-axis edge definitions in the Immune Regulatory Atlas to YAML-governed ownership (`rules/cross_axis_edges.draft.yaml`) with fail-closed defaults (`default_sign: unknown`, `default_on_sign: hard_abstention`), patches evaluator guard ordering so non-separable/RNA-only guards are not masked, and freezes `v4` benchmark parity diffs (`24/24` exact matches).

## 4-Gate Migration Stack (`314c922..4eaff02`)
- **Gate 1 (`c9faef6`)**: Added the 4-channel parity harness, fail-closed `owner: code` routing, and `rules/cross_axis_expected_diffs.v1.yaml`.
- **Gate 2 (`ee17304`)**: Migrated `EDGE_IL1_INFLAMMASOME__HYPOXIA__SIGNALING` to `owner: yaml` with `v2` expected diffs.
- **Gate 3 (`de5cc3f`)**: Migrated `EDGE_HYPOXIA__INFLAMMATION__IL6_ORDER` (including `ca_val_016`) to `owner: yaml` with `v3` expected diffs.
- **Gate 4 (`4eaff02`)**: Fixed `evaluate_case_with_yaml` guard precedence, migrated the remaining 4 edges (`CHECKPOINT`, `MHC_INDUCTION`, `CROSS_MODULATION`, `SYNERGY`), and froze `rules/cross_axis_expected_diffs.v4.yaml` (`24/24` YAML-owned).

## Diff & Verification
- **Range:** `314c922..4eaff02` — 7 files changed (`+827` / `-60` lines) across `rules/cross_axis_edges.draft.yaml`, `rules/cross_axis_expected_diffs.v1.yaml`–`v4.yaml`, `src/immune_regulatory_atlas/cross_axis_evaluator.py`, and `tests/test_cross_axis_evaluator.py`.
- **Pytest:** `pytest -v tests/test_cross_axis_evaluator.py` — **7/7 passed** (`0.64s`).
