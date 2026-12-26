# Layer 0: Biological Core 8+8 Audit & Restoration Plan

- **Repository:** Immune Regulatory Atlas
- **Branch:** `feat/v124-next-cycle` (branched from `main` at `a5e5f81b9b0d7e92ab74cc009eb9c3eef39dd18c`)
- **Archive Reference:** `docs/v123-archive-log` (`5874b91aa9ba2dc93ccae488498620a1d19c4728`, `docs/release/v123_closeout_verification_log.md`)
- **Audit Date:** 2026-12-26
- **Encoding Policy:** UTF-8 without BOM, `LF` line endings

## 1. Purpose

Establish **Layer 0: Biological Core 8+8** ahead of the Atlas epistemic and contract layers so that hypothesis verification, `Defense` vs. `Pathology` contextual scoring, and contradiction analysis remain anchored to immunological theory rather than treating scoring as the primary scientific core.

## 2. Original 8+8 Inventory Checklist

Provisional mappings below reflect tracked `rules/sets/*` and `src/bioos/` anchors; entries lacking a direct historical `8+8` artifact in the pasted scan remain flagged as `UNCONFIRMED_FROM_REPO`.

- **Primary Disturbances (8):**
  1. `[UNCONFIRMED_FROM_REPO]` Primary disturbance 01 — Seed: `LPS` / TLR4 innate stimulation (`src/bioos/data/entities.py`, `src/bioos/data/knowledge.py`)
  2. `[UNCONFIRMED_FROM_REPO]` Primary disturbance 02 — Seed: `TNF` / NF-kB axis (`rules/sets/tnf_nfkb_rules/model.yaml`)
  3. `[UNCONFIRMED_FROM_REPO]` Primary disturbance 03 — Seed: `IL1B` / inflammasome trigger (`rules/sets/il1_inflammasome_rules/model.yaml`)
  4. `[UNCONFIRMED_FROM_REPO]` Primary disturbance 04 — Seed: `IFNG` / Type II interferon axis (`rules/sets/interferon_response_rules/model.yaml`)
  5. `[UNCONFIRMED_FROM_REPO]` Primary disturbance 05 — Seed: Nucleic-acid / PRR sensing (`TLR3/4/7/9`, `DDX58`, `CGAS`, `STING1` in `src/bioos/experimental/snapshot_adapter.py`)
  6. `[UNCONFIRMED_FROM_REPO]` Primary disturbance 06 — Seed: Hypoxia / metabolic stress (`rules/sets/hypoxia_metabolic_stress_rules/model.yaml`)
  7. `[UNCONFIRMED_FROM_REPO]` Primary disturbance 07 — Seed: Antigen presentation load (`rules/sets/antigen_presentation_rules/model.yaml`)
  8. `[UNCONFIRMED_FROM_REPO]` Primary disturbance 08 — Seed: Cell-composition shift (`rules/sets/cell_composition_rules/model.yaml`)
- **Secondary Disturbances / Consequences (8):**
  1. `[UNCONFIRMED_FROM_REPO]` Secondary consequence 01 — Seed: `IL6` / acute-phase cascade (`src/bioos/data/entities.py`, `rules/il6_hypoxia_macrophage.yaml`)
  2. `[UNCONFIRMED_FROM_REPO]` Secondary consequence 02 — Seed: `CRP` systemic readout (`src/bioos/data/knowledge.py`)
  3. `[UNCONFIRMED_FROM_REPO]` Secondary consequence 03 — Seed: `STAT1` / `CXCL10` ISG module (`src/bioos/engine/hypotheses_export.py`)
  4. `[UNCONFIRMED_FROM_REPO]` Secondary consequence 04 — Seed: `IL10` immunoregulatory restraint (`rules/sets/immune_regulation_rules/model.yaml`)
  5. `[UNCONFIRMED_FROM_REPO]` Secondary consequence 05 — Seed: `TGFB1` counter-regulatory signaling (`src/bioos/engine/hypotheses_export.py`)
  6. `[UNCONFIRMED_FROM_REPO]` Secondary consequence 06 — Seed: `SOCS3` feedback inhibition (`src/bioos/main.py`)
  7. `[UNCONFIRMED_FROM_REPO]` Secondary consequence 07 — Seed: `VEGFA` / angiogenic adaptation (`src/bioos/main.py`)
  8. `[UNCONFIRMED_FROM_REPO]` Secondary consequence 08 — Seed: Cross-axis conflict / cascade (`rules/conflicts.yaml`, `rules/cross_axis_edges.draft.yaml`)

## 3. Mechanism Graph & Competing Explanations

- Represent primary disturbances, secondary consequences, cell populations, signaling pathways, regulatory feedback loops, temporal dependencies, and compensatory mechanisms.
- Require competing mechanistic explanations and falsifiable predictions (`theory -> hypothesis -> prediction -> test -> evidence -> status`).
- Evaluate context-sensitive mediators (for example, `IFNG`) within explicit biological contexts rather than assigning universal `Defense` or `Pathology` labels.

## 4. Flip & Blocking Taxonomy Alignment

Replace blanket `BLOCKED_FLIP_CRITICAL` handling with explicit dispositions:

- `BLOCKED_DATA_ERROR`
- `BLOCKED_UNRESOLVED_CONFLICT`
- `CONTEXT_DEPENDENT_FLIP`
- `MECHANISM_CANDIDATE`

## 5. Next-Cycle Verification Targets

1. Inventory preserved vs. missing `8+8` elements across git history and `_archive_pre_release/` references.
2. Draft the `Hypothesis Mechanism Contract` (context, alternative mechanisms, pre-registered predictions, falsification criteria, independent evidence).
3. Benchmark the original `8+8` model, `v121`, and `v122.3` on shared independent cohorts while separating evidence quality from model confidence.
