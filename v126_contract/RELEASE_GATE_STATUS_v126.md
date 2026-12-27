# RELEASE_GATE_STATUS_v126

- **Contract Layer:** `v126_contract` (scaffolded draft)
- **Baseline Anchor:** `main` at `0ffd96a` (PR #24 merged `2026-12-27T01:17:13Z`)
- **Release Tag Anchor:** `v124-closeout-f121954` (`f121954`)
- **Branch:** `feat/v126-next-cycle`
- **Gate Status:** `PENDING_RATIFICATION`

## Immutability & Hygiene Notes
- `v121_contract/` through `v125_contract/` and root `RELEASE_GATE_STATUS.md` remain immutable.
- Legacy `v121_contract/SHA256SUMS_v121_1.csv` (UTF-8 BOM + CRLF) is retained as-is; `v124_contract/COHORT_FREEZE_MANIFEST_v124.csv` (46/46 rows + sidecar verified).
- Sidecar `*.sha256` files remain ignored via `.git/info/exclude` (line 7).
