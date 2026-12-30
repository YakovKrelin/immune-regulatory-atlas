"""FastAPI router for Phase 4 Learning Environment UI (/api/v1/learning)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from .learning_store import LearningStore

router = APIRouter(prefix="/api/v1/learning", tags=["learning-phase4"])

DEFAULT_DB_PATH = Path(
    os.environ.get("BIOOS_LEARNING_DB", ".bioos/learning_phase4.sqlite3")
)

LEARNING_MODULES: tuple[dict[str, Any], ...] = (
    {"id": "student-path", "route": "/learning/path", "day": 92, "title": "Student Path"},
    {"id": "cell-atlas", "route": "/learning/cells", "day": 93, "title": "Cell Atlas"},
    {"id": "pathway-atlas", "route": "/learning/pathways", "day": 94, "title": "Pathway Atlas"},
    {"id": "cytokine-atlas", "route": "/learning/cytokines", "day": 95, "title": "Cytokine Atlas"},
    {"id": "case-library", "route": "/learning/cases", "day": 96, "title": "Case Library"},
    {"id": "visual-learning", "route": "/learning/visuals", "day": 97, "title": "Visual Learning"},
    {"id": "quiz-assessment", "route": "/learning/quiz", "day": 98, "title": "Quiz & Assessment"},
    {"id": "glossary", "route": "/learning/glossary", "day": 99, "title": "Glossary"},
)

QUIZ_BANK: dict[str, dict[str, Any]] = {
    "epistemic-guardrails-v1": {
        "quiz_id": "epistemic-guardrails-v1",
        "title": "Evidence Tiers & Perturbation Boundaries",
        "questions": [
            {
                "id": "q1",
                "prompt": "When can an immune-regulatory relationship support a causal claim?",
                "correct_option": "perturbation_verified",
                "evidence_tier": "HIGH",
                "rationale": "Observational co-expression alone yields candidate mechanisms; perturbation evidence is required for causal claims.",
            },
            {
                "id": "q2",
                "prompt": "What inference mode applies under high epistemic uncertainty or contradictory evidence?",
                "correct_option": "abstention",
                "evidence_tier": "LOW",
                "rationale": "High uncertainty or negative-evidence conflicts trigger abstention rather than forced synthesis.",
            },
        ],
    }
}


class ProgressUpdateRequest(BaseModel):
    learner_id: str = Field(default="default-learner", min_length=1)
    module_id: str = Field(..., min_length=1)
    status: str = Field(default="in_progress", pattern="^(not_started|in_progress|completed)$")
    completion_pct: float = Field(default=0.0, ge=0.0, le=100.0)


class QuizSubmitRequest(BaseModel):
    learner_id: str = Field(default="default-learner", min_length=1)
    quiz_id: str = Field(..., min_length=1)
    answers: dict[str, str] = Field(default_factory=dict)


class BookmarkToggleRequest(BaseModel):
    learner_id: str = Field(default="default-learner", min_length=1)
    entity_type: str = Field(..., min_length=1)
    entity_id: str = Field(..., min_length=1)


def _get_store() -> LearningStore:
    return LearningStore(DEFAULT_DB_PATH)


@router.get("/overview")
def get_overview(learner_id: str = Query(default="default-learner")) -> dict[str, Any]:
    store = _get_store()
    progress = store.list_progress(learner_id)
    return {
        "phase": 4,
        "days": "91-110",
        "baseline": "main @ 6b04163",
        "evidence_tiers": ["LOW", "MODERATE", "HIGH"],
        "modules": [dict(m) for m in LEARNING_MODULES],
        "progress": progress,
    }


@router.get("/paths")
def get_paths(learner_id: str = Query(default="default-learner")) -> dict[str, Any]:
    store = _get_store()
    return {
        "learner_id": learner_id,
        "levels": ["foundations", "cross-axis", "epistemic-audit"],
        "modules": [dict(m) for m in LEARNING_MODULES],
        "progress": store.list_progress(learner_id),
    }


@router.post("/paths/progress")
def update_path_progress(req: ProgressUpdateRequest) -> dict[str, Any]:
    valid_ids = {m["id"] for m in LEARNING_MODULES}
    if req.module_id not in valid_ids:
        raise HTTPException(status_code=404, detail=f"Unknown learning module: {req.module_id}")
    store = _get_store()
    return store.upsert_progress(req.learner_id, req.module_id, req.status, req.completion_pct)


@router.get("/atlas/{domain}")
def get_atlas_domain(domain: str) -> dict[str, Any]:
    allowed = {"cells", "pathways", "cytokines"}
    if domain not in allowed:
        raise HTTPException(status_code=404, detail=f"Unknown atlas domain: {domain}")
    return {
        "domain": domain,
        "items": [],
        "governance": {
            "requires_perturbation_for_causality": True,
            "supported_tiers": ["LOW", "MODERATE", "HIGH"],
        },
    }


@router.get("/cases")
def get_cases() -> dict[str, Any]:
    return {"cases": [], "abstention_policy": "explicit"}


@router.get("/visuals")
def get_visuals() -> dict[str, Any]:
    return {"timelines": [], "diagrams": []}


@router.get("/quiz")
def get_quiz(quiz_id: str = Query(default="epistemic-guardrails-v1")) -> dict[str, Any]:
    quiz = QUIZ_BANK.get(quiz_id)
    if not quiz:
        raise HTTPException(status_code=404, detail=f"Unknown quiz_id: {quiz_id}")
    return {
        "quiz_id": quiz["quiz_id"],
        "title": quiz["title"],
        "questions": [
            {k: v for k, v in q.items() if k != "correct_option"}
            for q in quiz["questions"]
        ],
    }


@router.post("/quiz/submit")
def submit_quiz(req: QuizSubmitRequest) -> dict[str, Any]:
    quiz = QUIZ_BANK.get(req.quiz_id)
    if not quiz:
        raise HTTPException(status_code=404, detail=f"Unknown quiz_id: {req.quiz_id}")
    questions = quiz["questions"]
    correct = 0
    feedback: list[dict[str, Any]] = []
    for q in questions:
        qid = q["id"]
        chosen = req.answers.get(qid)
        is_correct = chosen == q["correct_option"]
        if is_correct:
            correct += 1
        feedback.append(
            {
                "id": qid,
                "correct": is_correct,
                "evidence_tier": q["evidence_tier"],
                "rationale": q["rationale"],
            }
        )
    store = _get_store()
    attempt = store.record_quiz_attempt(
        req.learner_id,
        req.quiz_id,
        float(correct),
        float(len(questions)),
        req.answers,
    )
    return {"attempt": attempt, "feedback": feedback}


@router.get("/glossary")
def get_glossary(q: str = Query(default="")) -> dict[str, Any]:
    terms = [
        {
            "term": "Epistemic Uncertainty",
            "definition": "Reducible model or knowledge uncertainty that can trigger abstention or targeted follow-up experiments.",
        },
        {
            "term": "Perturbation Boundary",
            "definition": "Rule preventing causal claims from observational-only measurements.",
        },
    ]
    needle = q.strip().lower()
    if needle:
        terms = [t for t in terms if needle in t["term"].lower() or needle in t["definition"].lower()]
    return {"terms": terms}


@router.post("/bookmarks/toggle")
def toggle_bookmark(req: BookmarkToggleRequest) -> dict[str, Any]:
    store = _get_store()
    return store.toggle_bookmark(req.learner_id, req.entity_type, req.entity_id)
