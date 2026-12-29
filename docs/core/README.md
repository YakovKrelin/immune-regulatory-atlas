# Core Architecture & Backup Guide (Phase 1 — Days 29–30 / 60 / 120)

## Overview
- Documents the core `immune_atlas` package layout, deterministic rule/set YAML contracts under `rules/sets/`, and off-repo backup/clone verification procedures.
- Preserves the frozen contract baseline (`v121_contract` through `v128_contract`, with `v121_contract/parity_report.json` pinned at `b378d5d51eae745ef5c7a4cd8691cd7066ddbb26`).
- Enforces UTF-8 (no-BOM) encoding and LF line endings across tracked files.

## Off-Repo Bundle & Clone Verification
1. Create a bundle outside the repository under `../immune-atlas-backups/`.
2. Run `git bundle verify <bundle>` and compute SHA-256.
3. Clone into a temporary directory and verify `HEAD` and closeout tags before cleanup.
