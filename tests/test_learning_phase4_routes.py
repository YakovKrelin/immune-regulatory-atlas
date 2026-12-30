"""Tests for Phase 4 learning_store.py and learning_router.py."""
from __future__ import annotations
import importlib, sys
from pathlib import Path
import pytest
REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path: sys.path.insert(0, str(SRC_DIR))
from bioos import learning_router
from bioos.learning_store import LearningStore
def test_learning_store_progress_quiz_and_bookmarks(tmp_path: Path) -> None:
    store = LearningStore(tmp_path / "learning_store.sqlite3")
    assert store.upsert_progress("learner-1", "student-path", "in_progress", 145.0)["completion_pct"] == 100.0
    updated = store.upsert_progress("learner-1", "student-path", "completed", -5.0)
    assert updated["status"] == "completed" and updated["completion_pct"] == 0.0
    rows = store.list_progress("learner-1")
    assert len(rows) == 1 and rows[0]["module_id"] == "student-path"
    attempt = store.record_quiz_attempt("learner-1", "epistemic-guardrails-v1", 2.0, 2.0, {"q1": "perturbation_verified", "q2": "abstention"})
    assert attempt["id"] is not None and attempt["score"] == 2.0
    assert store.toggle_bookmark("learner-1", "cell", "treg")["bookmarked"] is True
    assert store.toggle_bookmark("learner-1", "cell", "treg")["bookmarked"] is False
def test_learning_router_endpoints_and_guards(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_path = tmp_path / "router_learning.sqlite3"
    monkeypatch.setenv("BIOOS_LEARNING_DB", str(db_path))
    monkeypatch.setattr(learning_router, "DEFAULT_DB_PATH", db_path)
    importlib.reload(learning_router)
    monkeypatch.setattr(learning_router, "DEFAULT_DB_PATH", db_path)
    overview = learning_router.get_overview(learner_id="learner-a")
    assert overview["phase"] == 4 and overview["baseline"] == "main @ 6b04163" and len(overview["modules"]) == 8
    prog = learning_router.update_path_progress(learning_router.ProgressUpdateRequest(learner_id="learner-a", module_id="cell-atlas", status="in_progress", completion_pct=35.0))
    assert prog["completion_pct"] == 35.0
    with pytest.raises(learning_router.HTTPException) as exc_mod: learning_router.update_path_progress(learning_router.ProgressUpdateRequest(learner_id="learner-a", module_id="nonexistent-module"))
    assert exc_mod.value.status_code == 404
    assert learning_router.get_atlas_domain("cells")["governance"]["requires_perturbation_for_causality"] is True
    with pytest.raises(learning_router.HTTPException) as exc_dom: learning_router.get_atlas_domain("unknown-domain")
    assert exc_dom.value.status_code == 404
    assert "cases" in learning_router.get_cases() and "timelines" in learning_router.get_visuals()
    quiz = learning_router.get_quiz("epistemic-guardrails-v1")
    assert len(quiz["questions"]) == 2 and all("correct_option" not in q for q in quiz["questions"])
    sub = learning_router.submit_quiz(learning_router.QuizSubmitRequest(learner_id="learner-a", quiz_id="epistemic-guardrails-v1", answers={"q1": "perturbation_verified", "q2": "wrong_option"}))
    assert sub["attempt"]["score"] == 1.0 and sub["feedback"][0]["correct"] is True and sub["feedback"][1]["correct"] is False
    terms = learning_router.get_glossary(q="perturbation")["terms"]
    assert len(terms) == 1 and terms[0]["term"] == "Perturbation Boundary"
    assert learning_router.toggle_bookmark(learning_router.BookmarkToggleRequest(learner_id="learner-a", entity_type="pathway", entity_id="inflammation_hypoxia_integration"))["bookmarked"] is True
