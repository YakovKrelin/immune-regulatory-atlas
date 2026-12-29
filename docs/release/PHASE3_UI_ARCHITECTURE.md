# Phase 3 UI Architecture — Uncertainty Explorer (Days 76–77, 82)

## Scope & Guardrails
- Covers the Uncertainty Explorer API and UI workflow across Days 76–77 and closeout audit alignment on Day 82.
- Keeps `v121_contract` through `v128_contract` frozen; `v121_contract/parity_report.json` remains pinned at `b378d5d51eae745ef5c7a4cd8691cd7066ddbb26`.
- Enforces UTF-8 (no-BOM) encoding and LF line endings across all release artifacts.

## Core Views & Contracts
1. **Confidence & Coverage Strip:** Displays axis coverage counts, missing mandatory inputs, and deterministic gate thresholds.
2. **Disposition & Flip-State Panel:** Surfaces `HypothesisDisposition` states and separates evidence gaps from hypothesis flips.
3. **Audit Export Bridge:** Produces reproducible JSON/Markdown snapshots with SHA-256 digests for release gates.
