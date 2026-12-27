# Contract Lifecycle Closeout Note — `v121` through `v126`

- **Repository:** `YakovKrelin/immune-regulatory-atlas`
- **Final Resting State:** `v126_contract` (`RATIFIED`) on `main` at **`c21458c`**
- **Closeout Tag:** `v126-closeout-c21458c`
- **Immutability Status:** Verified (`0` violations across `v121_contract/`–`v125_contract/` and root `RELEASE_GATE_STATUS.md`)
- **Checklist Status:** `19/19` items completed

## Lifecycle Summary (`v121`–`v126`)

Each contract cycle established an immutable, SHA-256-verified snapshot to lock meaningful milestones before advancing:

- **`v121`–`v123` (Foundation & Hygiene):** Established baseline manifests, sidecar ignore rules (`.git/info/exclude:7:*.sha256`), UTF-8 no-BOM / `LF` encoding enforcement, and archive closeout logs (PR #17 `eb97357`, PR #18 `a5e5f81`).
- **`v124` (Layer 0 & Cohort Benchmark):** Restored Layer 0 Biological Core (`64/64` YAML rules), added the Hypothesis Mechanism Contract (PR #20 `37ec76c`), locked 40 IFNG pilot v2 JSONL slices, and closed out benchmark parity (`f121954`, tag `v124-closeout-f121954`).
- **`v125` (Ratification Layer):** Scaffolded `v125_contract/` (PR #22 `2d28b25`), refreshed `SHA256SUMS_v125.csv` (PR #23 `86e2d82`), and ratified `RELEASE_GATE_STATUS_v125.md` (PR #24 `0ffd96a`).
- **`v126` (Final Resting State):** Scaffolded `v126_contract/` (PR #25 `ebc4a1b`) and ratified `RELEASE_GATE_STATUS_v126.md` + `SHA256SUMS_v126.csv` (PR #26 **`c21458c`**). All historical layers remain untouched, and `v122_release_receipts_20261226T010836Z.sha256` is recorded as intentionally purged.

## Next-Cycle Decision & Trigger Criteria

**No `v127` cycle is planned or needed.** `main` at `c21458c` is a complete, audit-ready resting state.

Open a new contract cycle (`v127_contract/` or later) **only** when one of the following substantive changes occurs:

1. **New or updated cohort data** requiring a new frozen digest and benchmark run.
2. **Modifications to Layer 0 biological rules** or engine inference logic.
3. **Contract or schema changes** affecting `HypothesisMechanismContract` or downstream output formats.
4. **A new formal release milestone** that requires its own `RELEASE_GATE_STATUS` ratification and immutable SHA-256 manifest.
