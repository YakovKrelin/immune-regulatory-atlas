# v124 Cohort Benchmark Report (Draft)

- **Branch:** feat/v124-cohort-benchmark (anchored on main at 37ec76c)
- **Status:** Draft — pending cohort freeze & pre-registered predictions
- **Protocol SHA-256:** da893a301748c617f3f3edc1ef0008da3eb54b2eba1ef7d4f18f34f8fd372023

## 1. Input Anchors & Checksums

| Anchor | Path | SHA-256 |
| --- | --- | --- |
| Protocol | docs/release/v124_benchmark_protocol_8x8_v121_v122.md | da893a301748c617f3f3edc1ef0008da3eb54b2eba1ef7d4f18f34f8fd372023 |
| v122 Checksums | v122_contract/SHA256SUMS_v122.csv | 69604246ff0cbfc5f7e4a1b80f89de07bfc6adb7e01a62e67b8d477819ee9450 |
| v121 Signoff | v121_contract/signoff_v121_1_reconciled.json | ddd1a31e6a306c3a8c375f674dedce9b9a0f55a3446e430d863b73c6f03d0528 |

## 2. Models Under Comparison

- **8+8 (Layer 0 reference)**
- **v121 (v121.1-reconciled)**
- **v122.3 (v122.3-audit-ratified)**

## 3. Metrics & Disposition Matrices

- Per-model metric tables: pending comparative run
- Flip-disposition confusion matrices (BLOCKED_DATA_ERROR, BLOCKED_UNRESOLVED_CONFLICT, CONTEXT_DEPENDENT_FLIP, MECHANISM_CANDIDATE): pending
- Exploratory MECHANISM_CANDIDATE outputs: quarantined from external publication gates

## 4. Run Receipts

- Baseline pytest: 76/76 collected and passing prior to cohort run
- Output SHA-256 manifest: pending