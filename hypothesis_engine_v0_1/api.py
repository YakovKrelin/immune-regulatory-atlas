from __future__ import annotations

import json

from pathlib import Path as _Path
from fastapi import APIRouter, Depends, FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from hypothesis_engine_v0_1.engine import run_hypothesis_engine
from hypothesis_engine_v0_1.postprocessor import compute_canonical_sha256
from hypothesis_engine_v0_1.renderer import (
    ExplanationLLMClient,
    RenderReportRequest,
    render_hypothesis_report,
)
from hypothesis_engine_v0_1.schemas import HypothesisEngineInput, HypothesisEngineOutput

router = APIRouter(prefix="/v0.1/hypothesis-engine", tags=["hypothesis-engine"])


class EvaluateAndRenderRequest(BaseModel):
    engine_input: HypothesisEngineInput
    max_bullets_per_section: int = Field(default=5, ge=1, le=20)
    strict_postprocess: bool = Field(default=True)


class EvaluateAndRenderResponse(BaseModel):
    engine_output: HypothesisEngineOutput
    markdown: str
    used_llm: bool
    validation_passed: bool
    violations: list[str] = Field(default_factory=list)
    input_hash: str
    output_hash: str
    explanation_hash: str | None = None
    rules_bundle_hash: str | None = None


def get_llm_client() -> ExplanationLLMClient | None:
    return None


@router.post("/evaluate-and-render", response_model=EvaluateAndRenderResponse)
def evaluate_and_render_route(
    request: EvaluateAndRenderRequest,
    llm_client: ExplanationLLMClient | None = Depends(get_llm_client),
) -> EvaluateAndRenderResponse:
    engine_output = run_hypothesis_engine(request.engine_input)

    render_res = render_hypothesis_report(
        RenderReportRequest(
            engine_input=request.engine_input,
            engine_output=engine_output,
            max_bullets_per_section=request.max_bullets_per_section,
        ),
        llm_client=llm_client,
    )

    input_hash = compute_canonical_sha256(request.engine_input)
    output_hash = compute_canonical_sha256(engine_output)

    if request.strict_postprocess and not render_res.validation_passed:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Post-processor validation failed after rendering.",
                "violations": render_res.violations,
                "input_hash": input_hash,
                "output_hash": output_hash,
            },
        )

    return EvaluateAndRenderResponse(
        engine_output=engine_output,
        markdown=render_res.markdown,
        used_llm=render_res.used_llm,
        validation_passed=render_res.validation_passed,
        violations=render_res.violations,
        input_hash=input_hash,
        output_hash=output_hash,
        explanation_hash=render_res.explanation_hash,
        rules_bundle_hash=engine_output.rules_bundle_hash,
    )


@router.get("/fixtures")
def list_fixtures() -> dict[str, list[str]]:
    base = _Path(__file__).resolve().parent.parent
    sample = base / "hypothesis_engine_v0_1" / "sample_input.json"
    cases = sorted((base / "tests" / "biological_cases").glob("*.json"))
    out = ["hypothesis_engine_v0_1/sample_input.json"] if sample.exists() else []
    out.extend(f"tests/biological_cases/{c.name}" for c in cases)
    return {"fixtures": out}


@router.get("/fixtures/load")
def load_fixture(path: str) -> dict:
    base = _Path(__file__).resolve().parent.parent.resolve()
    target = (base / path).resolve()
    if not target.is_relative_to(base) or not target.is_file() or target.suffix != ".json":
        raise HTTPException(status_code=400, detail="Invalid fixture path")
    return json.loads(target.read_text(encoding="utf-8-sig"))


@router.get("/reports")
def list_reports() -> dict[str, list[str]]:
    base = _Path(__file__).resolve().parent.parent
    files = sorted((base / "reports").glob("daily_report_*.json"))
    return {"reports": [f"reports/{f.name}" for f in files]}


@router.get("/reports/load")
def load_report(path: str) -> dict:
    base = _Path(__file__).resolve().parent.parent.resolve()
    target = (base / path).resolve()
    if not target.is_relative_to(base / "reports") or not target.is_file() or target.suffix != ".json":
        raise HTTPException(status_code=400, detail="Invalid report path")
    return json.loads(target.read_text(encoding="utf-8-sig"))


@router.post("/scoring/evaluate")
def evaluate_scoring_endpoint(payload: dict) -> dict:
    from pydantic import ValidationError
    from hypothesis_engine_v0_1.scoring_api import HypothesisEvaluationRequest, evaluate_hypothesis_endpoint
    try:
        req = HypothesisEvaluationRequest.model_validate(payload)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors()) from exc
    trace = evaluate_hypothesis_endpoint(req)
    return trace.model_dump(mode="json") if hasattr(trace, "model_dump") else dict(trace)


def create_app(llm_client: ExplanationLLMClient | None = None) -> FastAPI:
    app = FastAPI(title="BIOOS Hypothesis Engine v0.1")
    if llm_client is not None:
        app.dependency_overrides[get_llm_client] = lambda: llm_client
    @app.get("/", response_class=HTMLResponse)
    def serve_ui() -> str:
        f = _Path(__file__).resolve().parent.parent / "web" / "index.html"
        if not f.exists():
            raise HTTPException(status_code=404, detail="web/index.html not found")
        return f.read_text(encoding="utf-8")

    app.include_router(router)
    return app
