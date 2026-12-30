# Immune Regulatory Atlas - Release Notes (phase5-closeout)

- Target Branch: main @ f157bf70788514b92b331cd636565c3c4ea57869
- Tag Commit: f157bf70788514b92b331cd636565c3c4ea57869 (ancestor_of_main=True)
- Tag Date: tag phase5-closeout
Tagger: Yakov Krelin <kreliny@gmail.com>

Phase 5 Discovery Layer closeout @ f157bf7
%(creatordate:iso)
- Tracked Files: 3293
- Active Bundle: immune-regulatory-atlas-phase5-closeout-f157bf7.bundle (sha256=e33a62129f577bb8da9a44ba29cfc402b4093c0db02ed1ba84198b62a7086131)
## Recent Commit Log (Top 15)
- f157bf7 (HEAD -> main, tag: phase5-closeout, origin/main, origin/HEAD) feat(phase5): Discovery Layer connectors, store, router, UI & tests (#88)
- 420e528 (tag: phase4-closeout-420e528) feat(learning): Phase 4 Learning Environment UI (Days 91-99) (#87)
- 6b04163 (tag: v134-closeout-6b04163) test(coverage): track and close sqlite3 connections in resolver test (#86)
- 5036411 ci(guards): pin v134 base SHA and close HTTPError streams in clients (#85)
- 546064d test(http): close HTTPError streams in CLI and Ollama client tests (#84)
- ade73ca fix(workspace): close sqlite connections and TestClient lifecycles in tests (#83)
- d3836ba chore(ci): generalize pr-v133-guards to feat/* branches (#82)
- c62d6c2 feat(workspace): add Phase 3 experiment plans, uncertainty sweeps, and report exports (#81)
- 9c945a8 Merge pull request #80 from YakovKrelin/pr/phase2-yaml-governance
- e638349 docs(cross-axis): add Phase 2 YAML governance PR summary
- 4eaff02 feat(cross-axis): complete 6/6 yaml ownership migration with v4 parity diffs
- de5cc3f feat(cross-axis): migrate HYPOXIA_INFLAMMATION_IL6_ORDER to yaml owner with v3 parity diffs
- ee17304 feat(cross-axis): migrate IL1_INFLAMMASOME hypoxia edge to yaml owner with v2 parity diffs
- c9faef6 feat(cross-axis): add Gate 1 parity harness, fail-closed owner routing, and v1 expected diffs
- 314c922 ci(guards): add PR immutability, hygiene, and Phase 1 pytest workflow (#79)

## Closeout Commit Diffstat
`	ext
f157bf7 feat(phase5): Discovery Layer connectors, store, router, UI & tests (#88)
 docs/PHASE5_DISCOVERY_ARCHITECTURE.md              |  19 +++
 frontend/src/discovery/DiscoveryLayout.tsx         |  72 +++++++++
 frontend/src/discovery/discovery.routes.tsx        |  51 ++++++
 frontend/src/discovery/discovery.tokens.css        |  34 ++++
 .../modules/ClinicalTrials/ClinicalTrialsView.tsx  | 106 +++++++++++++
 .../discovery/modules/Datasets/DatasetsView.tsx    |  91 +++++++++++
 .../modules/KnowledgeGaps/KnowledgeGapsView.tsx    |  75 +++++++++
 .../src/discovery/modules/Patents/PatentsView.tsx  |  92 +++++++++++
 .../modules/Publications/PublicationsView.tsx      | 111 +++++++++++++
 .../modules/Retractions/RetractionsView.tsx        |  82 ++++++++++
 src/bioos/discovery_connectors/__init__.py         |  17 ++
 src/bioos/discovery_connectors/clinical_trials.py  |  60 +++++++
 src/bioos/discovery_connectors/datasets.py         |  60 +++++++
 src/bioos/discovery_connectors/knowledge_gaps.py   |  47 ++++++
 src/bioos/discovery_connectors/patents.py          |  60 +++++++
 src/bioos/discovery_connectors/publications.py     |  60 +++++++
 src/bioos/discovery_connectors/retractions.py      |  45 ++++++
 src/bioos/discovery_router.py                      |  64 ++++++++
 src/bioos/discovery_store.py                       | 176 +++++++++++++++++++++
 tests/test_discovery_phase5_routes.py              | 105 ++++++++++++
 20 files changed, 1427 insertions(+)
`

## Top-Level Inventory (Top 12 Scopes)
| Scope | Files |
| :--- | ---: |
| web | 2482 |
| tests | 185 |
| audits | 138 |
| src | 109 |
| rules | 79 |
| (root) | 67 |
| hypothesis_engine_v0_1 | 58 |
| cohorts | 40 |
| frontend | 28 |
| docs | 25 |
| v121_contract | 20 |
| scripts | 19 |

## Phase 5 Discovery File Inventory
- docs/PHASE5_DISCOVERY_ARCHITECTURE.md
- frontend/src/discovery/DiscoveryLayout.tsx
- frontend/src/discovery/discovery.routes.tsx
- frontend/src/discovery/discovery.tokens.css
- frontend/src/discovery/modules/ClinicalTrials/ClinicalTrialsView.tsx
- frontend/src/discovery/modules/Datasets/DatasetsView.tsx
- frontend/src/discovery/modules/KnowledgeGaps/KnowledgeGapsView.tsx
- frontend/src/discovery/modules/Patents/PatentsView.tsx
- frontend/src/discovery/modules/Publications/PublicationsView.tsx
- frontend/src/discovery/modules/Retractions/RetractionsView.tsx
- src/bioos/discovery/__init__.py
- src/bioos/discovery/clinical_trials.py
- src/bioos/discovery/knowledge_gaps.py
- src/bioos/discovery/patents.py
- src/bioos/discovery/publications.py
- src/bioos/discovery/retractions.py
- src/bioos/discovery_connectors/__init__.py
- src/bioos/discovery_connectors/clinical_trials.py
- src/bioos/discovery_connectors/datasets.py
- src/bioos/discovery_connectors/knowledge_gaps.py
- src/bioos/discovery_connectors/patents.py
- src/bioos/discovery_connectors/publications.py
- src/bioos/discovery_connectors/retractions.py
- src/bioos/discovery_router.py
- src/bioos/discovery_store.py
- tests/release/test_phase4_phase5_depth_expansion.py
- tests/test_discovery_phase5_routes.py
- tests/test_discovery_ui_remaining_modules.py
- tests/test_phase4_phase5_depth.py
- web/node_modules/react-router/docs/explanation/lazy-route-discovery.md
