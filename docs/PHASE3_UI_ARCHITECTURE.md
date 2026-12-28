# Phase 3 UI Architecture (–90)

## 1. Frontend Framework & Workspace Structure
- **Framework Decision:** React + TypeScript + Vite under `web/` (no `package.json` exists yet, so scaffolds a clean app structure), or lightweight browser assets served by FastAPI.
- **Planned Routes:**
 - `/context` — Context Builder (–65)
 - `/upload` — Data Upload & Signal Mapping (–67)
 - `/engine` — Hypothesis Engine & 16-Axis Runner (–69)
 - `/evidence` — Evidence Explorer & Provenance (–71)
 - `/conflicts` — Conflict & Guardrail Explorer
- **State & Visual Conventions:** Surface inference mode (`strict` vs. `conservative`), `NOT_MEASURED` signals, and guardrails (`hard_abstention`, `downgrade_to_weak`, `min_axis_confidence`).

## 2. Backend Framework & Existing Routers
- **Framework:** FastAPI + Pydantic v2 (`BaseModel`, `ConfigDict`, `Field`).
- **Existing Surfaces:** Extend rather than replace `hypothesis_engine_v0_1/api.py`, `src/bioos/v0_2_router.py`, and `src/bioos/engine_bridge.py`.
- **Service Boundary:** Wrap `hypothesis_engine_v0_1` and cross-axis evaluation behind a clean service layer so API routes stay thin and deterministic.

## 3. API Contracts (–72)
- Reuse existing evaluation, scoring, fixture/report, and snapshot endpoints where applicable.
- Add workspace endpoints for contexts, uploaded datasets, hypothesis runs, evidence filtering/notes, and conflict/guardrail inspection.

## 4. Database & Persistence (–72)
- **Local Store:** Python `sqlite3` database (gitignored) for contexts, upload manifests, run results, and analyst review notes.
- **Snapshots:** Record SHA-256 digests (`compute_snapshot_sha256` / `RegulatoryGraphSnapshot`) so every workspace run links to a verifiable snapshot.
