# Issue #10 — RELEASE_GATE_STATUS.md Digest Audit

- Base: `main` at `28a05c0c1bdf02fa800e093dd920e69b7bdb0ae0`
- Remote tag parity: `38/38` (includes `refs/tags/v0.3.7-phase2-checkpoint`)
- `v121_contract/RELEASE_GATE_STATUS.md`: `500248e7417ce96984b06415dad692d53302c9fd7da259ef14dba918d4896019` (matches v121.1 receipts)
- `RELEASE_GATE_STATUS.md`: `ee2fc02b2c057fd7824f93ebbb9c8175921d8ed5009a07d00686d587c0ad531a` (diverges from receipt hash)
- `v121_contract/SHA256SUMS_v121_1.csv`: `26aedde0d66057ad13cf8eee14a99b5b66f35f1ad4f044e2de6f8056b6336c87` (matches manifest)
- Guardrails: `v121.1-reconciled` tag and both `v121.1` receipt JSONs remain untouched.

## Side-by-Side Comparison Findings (`RELEASE_GATE_STATUS.md` vs `v121_contract/RELEASE_GATE_STATUS.md`)
- **`v121_contract/RELEASE_GATE_STATUS.md` (40 lines, `500248e7417ce96984b06415dad692d53302c9fd7da259ef14dba918d4896019`):** Earlier `2026-12-20` sign-off sheet carrying the exact SHA-256 pinned in both `v121.1` receipt JSON files. Does **not** contain the subsequent `v122.3` audit snapshots or active gate locks.
- **`RELEASE_GATE_STATUS.md` (root, 52 lines, `ee2fc02b2c057fd7824f93ebbb9c8175921d8ed5009a07d00686d587c0ad531a`):** Newer cumulative log incorporating `v122.3` post-prune (`2026-12-21T01:26:18Z`), post-apply (`2026-12-21T01:39:45Z`), and post-import (`2026-12-21T01:50:33Z`) snapshots, with External Claims / Publication still **BLOCKED** (calibration & pruning gate **LOCKED**; `real_ifng_claims_draft.csv` retains 29 draft rows / 87 `TODO_` cells).

## Reconciliation Disposition
- **Do not overwrite** root `RELEASE_GATE_STATUS.md` with `v121_contract/RELEASE_GATE_STATUS.md`.
- Keep both files distinct: `v121_contract/RELEASE_GATE_STATUS.md` preserves the `2026-12-20` receipt-pinned sign-off record, while root `RELEASE_GATE_STATUS.md` tracks the current `v122.3` gate authority.
- Both `v121.1` receipt JSON files and `v121.1-reconciled` remain immutable.
