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

