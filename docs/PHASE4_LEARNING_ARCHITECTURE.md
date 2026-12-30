# Phase 4: Learning Environment UI Architecture (Days 91-110)

- **Repository:** `YakovKrelin/immune-regulatory-atlas`
- **Baseline:** `main @ 6b0416305c01fae9c60cf08416a21223f6489a5d` (`v134-closeout-6b04163`)
- **Working Branch:** `feat/phase4-learning-ui`
- **Encoding Policy:** UTF-8 without BOM, `LF` line endings

## 1. Scope & 120-Day Plan Alignment

- **Days 91-100:** Architecture, Student Path, Cell Atlas, Pathway Atlas, Cytokine Atlas, Case Library, Visual Learning, Quiz/Assessment, Glossary, and integration.
- **Day 101:** Full `pytest` and coverage run.
- **Day 102:** Learning-layer documentation.
- **Day 103:** Commit, push, off-repo `.bundle` backup, verify, and clone test.
- **Days 104-110:** Reserve for bugfixes, UX polish, performance, and docs.

## 2. Routing & API Contracts

| UI Route | Backend Endpoint | Module |
| --- | --- | --- |
| `/learning` | `GET /api/v1/learning/overview` | Shell |
| `/learning/path` | `GET /api/v1/learning/paths`, `POST /api/v1/learning/paths/progress` | Student Path |
| `/learning/cells` | `GET /api/v1/learning/atlas/cells` | Cell Atlas |
| `/learning/pathways` | `GET /api/v1/learning/atlas/pathways` | Pathway Atlas |
| `/learning/cytokines` | `GET /api/v1/learning/atlas/cytokines` | Cytokine Atlas |
| `/learning/cases` | `GET /api/v1/learning/cases` | Case Library |
| `/learning/visuals` | `GET /api/v1/learning/visuals` | Visual Learning |
| `/learning/quiz` | `GET /api/v1/learning/quiz`, `POST /api/v1/learning/quiz/submit` | Quiz/Assessment |
| `/learning/glossary` | `GET /api/v1/learning/glossary` | Glossary |

## 3. Guardrails

- Surface Phase 1 `EvidenceRecord` tiers (`LOW`, `MODERATE`, `HIGH`) and abstention states on every learning card.
- Never present observational correlations as causal claims without perturbation evidence.
- Reuse existing 8 primary and 8 secondary YAML axis definitions.
- Keep learner progress tables isolated inside `src/bioos/learning_store.py`.
- Scope all CSS tokens under `.learning-shell` in `frontend/src/learning/learning.tokens.css`.
