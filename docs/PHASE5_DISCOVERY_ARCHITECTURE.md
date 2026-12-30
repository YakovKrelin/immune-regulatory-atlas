# Phase 5 Discovery Layer Architecture (Days 111-120)

## Scope
Phase 5 adds deterministic, fixture-backed discovery connectors, SQLite persistence, FastAPI routing, and React UI modules on top of the Phase 1-4 `immune-regulatory-atlas` stack:

- **Publications:** PubMed, Europe PMC, bioRxiv (Day 112)
- **Clinical Trials:** ClinicalTrials.gov, EU CTR, WHO ICTRP (Day 113)
- **Patents:** USPTO, EPO, WIPO (Day 114)
- **Datasets:** GEO, SRA, ImmPort (Day 115)
- **Knowledge Gaps:** Coverage gap analysis, matrix views, recommendations (Day 116)
- **Retractions:** Retractions, corrections, expressions of concern, updates (Day 117)

## State Isolation
`src/bioos/discovery_store.py` owns its own SQLite schema (`discovery_records`, `discovery_saved_queries`, `discovery_gap_snapshots`, `discovery_retraction_alerts`) so discovery state never mutates Phase 3 workspace runs or Phase 4 learner progress.

## Epistemic Guardrails
- External records carry `source_provider`, `evidence_tier`, and `has_perturbation` metadata.
- Discovery summaries must not upgrade observational or pre-print records into causal claims.
- Retraction or contradiction flags propagate into `discovery_retraction_alerts` and surface as non-dismissible warnings in the UI.
