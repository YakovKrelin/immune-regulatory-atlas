from __future__ import annotations

import hashlib
import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from bioos.workspace_store import WorkspaceStore
from hypothesis_engine_v0_1.engine import run_hypothesis_engine
from hypothesis_engine_v0_1.postprocessor import compute_canonical_sha256
from hypothesis_engine_v0_1.renderer import (
    ExplanationLLMClient,
    RenderReportRequest,
    render_hypothesis_report,
)
from hypothesis_engine_v0_1.schemas import HypothesisEngineInput

router = APIRouter(prefix="/v0.1/workspace", tags=["phase3-workspace"])

_DEFAULT_STORE = WorkspaceStore()


def get_workspace_store() -> WorkspaceStore:
    return _DEFAULT_STORE


class ContextCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    payload: dict[str, Any] = Field(default_factory=dict)


class UploadCreateRequest(BaseModel):
    filename: str = Field(..., min_length=1, max_length=255)
    records: list[dict[str, Any]] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class WorkspaceRunRequest(BaseModel):
    engine_input: HypothesisEngineInput
    context_id: str | None = None
    upload_id: str | None = None
    max_bullets_per_section: int = Field(default=5, ge=1, le=20)
    strict_postprocess: bool = Field(default=True)


class AnnotationCreateRequest(BaseModel):
    run_id: str = Field(..., min_length=1)
    target_key: str = Field(..., min_length=1, max_length=200)
    note: str = Field(..., min_length=1)
    status_tag: str = Field(default="reviewed", min_length=1, max_length=64)


@router.get("/health")
def workspace_health(store: WorkspaceStore = Depends(get_workspace_store)) -> dict[str, Any]:
    return {
        "status": "ok",
        "db_path": str(store.db_path),
        "contexts_count": len(store.list_contexts()),
        "uploads_count": len(store.list_uploads()),
        "runs_count": len(store.list_runs()),
    }


@router.get("/contexts")
def list_contexts(store: WorkspaceStore = Depends(get_workspace_store)) -> dict[str, Any]:
    return {"contexts": store.list_contexts()}


@router.post("/contexts", status_code=201)
def create_context(
    req: ContextCreateRequest,
    store: WorkspaceStore = Depends(get_workspace_store),
) -> dict[str, Any]:
    return store.create_context(name=req.name, payload=req.payload)


@router.get("/uploads")
def list_uploads(store: WorkspaceStore = Depends(get_workspace_store)) -> dict[str, Any]:
    return {"uploads": store.list_uploads()}


@router.post("/uploads", status_code=201)
def create_upload(
    req: UploadCreateRequest,
    store: WorkspaceStore = Depends(get_workspace_store),
) -> dict[str, Any]:
    upload_payload = {
        "records": req.records,
        "metadata": req.metadata,
    }
    canonical_bytes = json.dumps(upload_payload, sort_keys=True).encode("utf-8")
    digest = hashlib.sha256(canonical_bytes).hexdigest()
    return store.create_upload(
        filename=req.filename,
        content_sha256=digest,
        row_count=len(req.records),
        payload=upload_payload,
    )


@router.get("/runs")
def list_runs(store: WorkspaceStore = Depends(get_workspace_store)) -> dict[str, Any]:
    return {"runs": store.list_runs()}


@router.get("/runs/{run_id}")
def get_run(
    run_id: str,
    store: WorkspaceStore = Depends(get_workspace_store),
) -> dict[str, Any]:
    run = store.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")
    return run


@router.post("/runs", status_code=201)
def create_and_execute_run(
    req: WorkspaceRunRequest,
    store: WorkspaceStore = Depends(get_workspace_store),
) -> dict[str, Any]:
    if req.context_id is not None and store.get_context(req.context_id) is None:
        raise HTTPException(status_code=404, detail=f"Context not found: {req.context_id}")
    if req.upload_id is not None and store.get_upload(req.upload_id) is None:
        raise HTTPException(status_code=404, detail=f"Upload not found: {req.upload_id}")

    engine_output = run_hypothesis_engine(req.engine_input)
    render_res = render_hypothesis_report(
        RenderReportRequest(
            engine_input=req.engine_input,
            engine_output=engine_output,
            max_bullets_per_section=req.max_bullets_per_section,
        ),
        llm_client=None,
    )

    input_hash = compute_canonical_sha256(req.engine_input)
    output_hash = compute_canonical_sha256(engine_output)

    if req.strict_postprocess and not render_res.validation_passed:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Post-processor validation failed after rendering.",
                "violations": render_res.violations,
                "input_hash": input_hash,
                "output_hash": output_hash,
            },
        )

    response_payload = {
        "engine_output": engine_output.model_dump(mode="json") if hasattr(engine_output, "model_dump") else dict(engine_output),
        "markdown": render_res.markdown,
        "used_llm": render_res.used_llm,
        "validation_passed": render_res.validation_passed,
        "violations": render_res.violations,
        "input_hash": input_hash,
        "output_hash": output_hash,
        "explanation_hash": render_res.explanation_hash,
        "rules_bundle_hash": getattr(engine_output, "rules_bundle_hash", None),
    }

    return store.create_run(
        context_id=req.context_id,
        upload_id=req.upload_id,
        input_hash=input_hash,
        output_hash=output_hash,
        explanation_hash=render_res.explanation_hash,
        rules_bundle_hash=getattr(engine_output, "rules_bundle_hash", None),
        request_payload=req.model_dump(mode="json"),
        response_payload=response_payload,
    )


@router.get("/annotations")
def list_annotations(
    run_id: str | None = None,
    store: WorkspaceStore = Depends(get_workspace_store),
) -> dict[str, Any]:
    return {"annotations": store.list_annotations(run_id=run_id)}


@router.post("/annotations", status_code=201)
def create_annotation(
    req: AnnotationCreateRequest,
    store: WorkspaceStore = Depends(get_workspace_store),
) -> dict[str, Any]:
    if store.get_run(req.run_id) is None:
        raise HTTPException(status_code=404, detail=f"Run not found: {req.run_id}")
    return store.create_annotation(
        run_id=req.run_id,
        target_key=req.target_key,
        note=req.note,
        status_tag=req.status_tag,
    )


class ConflictResolutionRequest(BaseModel):
    resolution_policy: str
    note: str = ""
    status_tag: str = "conflict_resolved"


def _extract_run_conflicts(run: dict[str, Any]) -> list[dict[str, Any]]:
    response_payload = run.get("response") if isinstance(run.get("response"), dict) else {}
    engine_output = (
        response_payload
        if response_payload
        else (run.get("engine_output") if isinstance(run.get("engine_output"), dict) else {})
    )
    raw_conflicts = engine_output.get("conflicts")
    if isinstance(raw_conflicts, list):
        items = [dict(c) for c in raw_conflicts if isinstance(c, dict)]
    else:
        items = []

    if not items and isinstance(engine_output.get("conflicting_edges"), list):
        for idx, edge in enumerate(engine_output["conflicting_edges"]):
            if isinstance(edge, dict):
                items.append({
                    "conflict_id": str(edge.get("id") or f"edge_{idx}"),
                    "entity": edge.get("subject") or edge.get("target") or edge.get("entity"),
                    "conflict_status": edge.get("conflict_status") or "conflicting",
                    "details": edge,
                })

    normalized: list[dict[str, Any]] = []
    for idx, item in enumerate(items):
        cid = str(item.get("conflict_id") or item.get("id") or f"conflict_{idx}")
        status = str(item.get("conflict_status") or ("conflict" if item.get("conflict", True) else "none"))
        normalized.append({
            "conflict_id": cid,
            "entity": item.get("entity") or item.get("subject") or item.get("target"),
            "conflict_status": status,
            "item": item,
        })
    return normalized


@router.get("/runs/{run_id}/conflicts")
def list_run_conflicts(
    run_id: str,
    conflict_status: str | None = None,
    entity: str | None = None,
    store: WorkspaceStore = Depends(get_workspace_store),
) -> dict[str, Any]:
    run = store.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")

    conflicts = _extract_run_conflicts(run)
    if conflict_status is not None:
        target_status = conflict_status.strip().lower()
        conflicts = [c for c in conflicts if str(c.get("conflict_status", "")).lower() == target_status]
    if entity is not None:
        target_entity = entity.strip().lower()
        conflicts = [c for c in conflicts if str(c.get("entity") or "").lower() == target_entity]

    annotations = store.list_annotations(run_id=run_id)
    resolutions = [a for a in annotations if str(a.get("target_key", "")).startswith("conflict:")]
    return {
        "run_id": run_id,
        "has_conflicts": len(conflicts) > 0,
        "conflict_count": len(conflicts),
        "conflicts": conflicts,
        "resolutions": resolutions,
    }


@router.post("/runs/{run_id}/conflicts/{conflict_id}/resolution", status_code=201)
def record_conflict_resolution(
    run_id: str,
    conflict_id: str,
    req: ConflictResolutionRequest,
    store: WorkspaceStore = Depends(get_workspace_store),
) -> dict[str, Any]:
    if store.get_run(run_id) is None:
        raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")

    allowed_policies = {"KEEP_FLAGGED", "DROP_CONFLICTING", "PREFER_HIGHER_SCORE", "ABSTAIN"}
    policy = req.resolution_policy.strip().upper()
    if policy not in allowed_policies:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported resolution_policy: {req.resolution_policy}",
        )

    note_text = f"policy={policy}" + (f"; {req.note.strip()}" if req.note.strip() else "")
    annotation = store.create_annotation(
        run_id=run_id,
        target_key=f"conflict:{conflict_id}",
        note=note_text,
        status_tag=req.status_tag,
    )
    return {
        "run_id": run_id,
        "conflict_id": conflict_id,
        "resolution_policy": policy,
        "annotation": annotation,
    }


@router.get("/conflicts/summary")
def get_conflicts_summary(
    context_id: str | None = None,
    store: WorkspaceStore = Depends(get_workspace_store),
) -> dict[str, Any]:
    runs = store.list_runs()
    run_summaries: list[dict[str, Any]] = []
    total_conflicts = 0
    runs_with_conflicts = 0

    for r in runs:
        if context_id is not None and r.get("context_id") != context_id:
            continue
        full_run = store.get_run(r["run_id"]) or r
        conflicts = _extract_run_conflicts(full_run)
        cnt = len(conflicts)
        total_conflicts += cnt
        if cnt > 0:
            runs_with_conflicts += 1
        run_summaries.append({
            "run_id": r["run_id"],
            "context_id": r.get("context_id"),
            "conflict_count": cnt,
        })

    return {
        "context_id": context_id,
        "runs_evaluated": len(run_summaries),
        "runs_with_conflicts": runs_with_conflicts,
        "total_conflicts": total_conflicts,
        "runs": run_summaries,
    }

# --- CSV/TSV Observation Ingestion Router Hook ---
import json as _json
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from .delimited_ingestion import (
    ingest_router as _delimited_ingest_router,
    hydrate_engine_input_with_dataset as _hydrate_engine_input_with_dataset,
    build_dataset_provenance as _build_dataset_provenance,
)

for _name, _obj in list(globals().items()):
    if isinstance(_obj, APIRouter) and _obj is not _delimited_ingest_router:
        _obj.include_router(_delimited_ingest_router)


async def _hydrate_workspace_run_request_middleware(request: Request, call_next):
    hydrated_provenance: dict | None = None

    if request.method.upper() == "POST" and request.url.path.rstrip("/") == "/v0.1/workspace/runs":
        try:
            body = await request.json()
        except Exception:
            body = None

        if isinstance(body, dict):
            dataset_id = body.get("dataset_id")
            engine_input = body.get("engine_input")
            if isinstance(engine_input, dict):
                hydrated_input, loaded_obs = _hydrate_engine_input_with_dataset(
                    engine_input=engine_input,
                    dataset_id=dataset_id,
                    request=request,
                )
                if loaded_obs:
                    resolved_ds_id = str(hydrated_input.get("dataset_id") or dataset_id or "")
                    hydrated_provenance = _build_dataset_provenance(
                        dataset_id=resolved_ds_id,
                        loaded_observations=loaded_obs,
                        request=request,
                    )
                    body["engine_input"] = hydrated_input
                    request.state.hydrated_dataset_id = resolved_ds_id
                    request.state.hydrated_observation_count = len(loaded_obs)
                    request.state.hydrated_provenance = hydrated_provenance
                    request._body = _json.dumps(body, ensure_ascii=False).encode("utf-8")

    response = await call_next(request)
    prov = getattr(request.state, "hydrated_provenance", None)
    if isinstance(prov, dict) and prov.get("loaded_observation_count", 0) > 0:
        response.headers["X-Bioos-Hydrated-Dataset"] = str(prov.get("dataset_id", ""))
        response.headers["X-Bioos-Hydrated-Observations"] = str(prov.get("loaded_observation_count", 0))

        content_type = response.headers.get("content-type", "")
        if "application/json" in content_type.lower():
            raw_body = getattr(response, "body", None)
            if raw_body is None and hasattr(response, "body_iterator"):
                chunks = [chunk async for chunk in response.body_iterator]
                raw_body = b"".join(chunks)
            if raw_body:
                try:
                    payload_obj = _json.loads(raw_body.decode("utf-8"))
                    if isinstance(payload_obj, dict):
                        payload_obj["loaded_observation_count"] = prov["loaded_observation_count"]
                        payload_obj["dataset_provenance"] = prov
                        headers = dict(response.headers)
                        headers.pop("content-length", None)
                        return JSONResponse(
                            content=payload_obj,
                            status_code=response.status_code,
                            headers=headers,
                        )
                except Exception:
                    pass

    return response


try:
    _app_candidate = globals().get("app")
    if _app_candidate is not None and hasattr(_app_candidate, "middleware"):
        _app_candidate.middleware("http")(_hydrate_workspace_run_request_middleware)
except Exception:
    pass

class ExperimentPlanRequest(BaseModel):
    run_id: str = Field(..., min_length=1)
    context_id: str | None = None
    strategy: str = Field(default="perturbation_sweep", min_length=1)
    parameters: dict[str, Any] = Field(default_factory=dict)


class UncertaintySweepRequest(BaseModel):
    run_id: str = Field(..., min_length=1)
    mode: str = Field(default="threshold_sensitivity", min_length=1)
    snapshot_sha256: str | None = None
    perturbations: dict[str, Any] = Field(default_factory=dict)


class ReportExportRequest(BaseModel):
    run_id: str = Field(..., min_length=1)
    format: str = Field(default="json", pattern="^(json|markdown)$")
    snapshot_sha256: str | None = None
    artifact_path: str | None = None


def _phase3_sha256(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


@router.post("/runs/{run_id}/experiment-plans", status_code=201)
def create_experiment_plan_route(
    run_id: str,
    req: ExperimentPlanRequest,
    store: WorkspaceStore = Depends(get_workspace_store),
) -> dict[str, Any]:
    run = store.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")
    payload = {
        "run_id": run_id,
        "context_id": req.context_id,
        "strategy": req.strategy,
        "parameters": req.parameters,
    }
    plan_sha256 = compute_canonical_sha256(payload) if callable(compute_canonical_sha256) else _phase3_sha256(payload)
    record = store.create_experiment_plan(
        run_id=run_id,
        context_id=req.context_id,
        strategy=req.strategy,
        plan_sha256=plan_sha256,
        payload=payload,
    )
    return {"plan": record}


@router.get("/runs/{run_id}/experiment-plans")
def list_experiment_plans_route(
    run_id: str,
    store: WorkspaceStore = Depends(get_workspace_store),
) -> dict[str, Any]:
    if store.get_run(run_id) is None:
        raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")
    plans = store.list_experiment_plans(run_id=run_id)
    return {"run_id": run_id, "plans": plans, "count": len(plans)}


@router.post("/runs/{run_id}/uncertainty-sweeps", status_code=201)
def create_uncertainty_sweep_route(
    run_id: str,
    req: UncertaintySweepRequest,
    store: WorkspaceStore = Depends(get_workspace_store),
) -> dict[str, Any]:
    run = store.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")
    rules_bundle_hash = str(run.get("rules_bundle_hash") or "")
    if not rules_bundle_hash:
        raise HTTPException(status_code=422, detail="Run missing rules_bundle_hash for fail-closed sweep")
    summary = {
        "mode": req.mode,
        "perturbations": req.perturbations,
        "abstained": False,
        "source_output_hash": run.get("output_hash"),
    }
    record = store.create_uncertainty_sweep(
        run_id=run_id,
        mode=req.mode,
        rules_bundle_hash=rules_bundle_hash,
        snapshot_sha256=req.snapshot_sha256,
        summary=summary,
    )
    return {"sweep": record}


@router.get("/runs/{run_id}/uncertainty-sweeps")
def list_uncertainty_sweeps_route(
    run_id: str,
    store: WorkspaceStore = Depends(get_workspace_store),
) -> dict[str, Any]:
    if store.get_run(run_id) is None:
        raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")
    sweeps = store.list_uncertainty_sweeps(run_id=run_id)
    return {"run_id": run_id, "sweeps": sweeps, "count": len(sweeps)}


@router.post("/runs/{run_id}/exports", status_code=201)
def create_report_export_route(
    run_id: str,
    req: ReportExportRequest,
    store: WorkspaceStore = Depends(get_workspace_store),
) -> dict[str, Any]:
    run = store.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")
    manifest = {
        "run_id": run_id,
        "format": req.format,
        "input_hash": run.get("input_hash"),
        "output_hash": run.get("output_hash"),
        "rules_bundle_hash": run.get("rules_bundle_hash"),
        "snapshot_sha256": req.snapshot_sha256,
    }
    content_sha256 = _phase3_sha256(manifest)
    record = store.create_report_export(
        run_id=run_id,
        export_format=req.format,
        content_sha256=content_sha256,
        snapshot_sha256=req.snapshot_sha256,
        artifact_path=req.artifact_path,
        manifest=manifest,
    )
    return {"export": record}


@router.get("/exports/{export_id}")
def get_report_export_route(
    export_id: str,
    store: WorkspaceStore = Depends(get_workspace_store),
) -> dict[str, Any]:
    record = store.get_report_export(export_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Export not found: {export_id}")
    return {"export": record}

