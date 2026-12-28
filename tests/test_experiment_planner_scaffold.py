from pathlib import Path


def test_experiment_planner_component_and_doc_hygiene() -> None:
    comp = Path("web/src/components/ExperimentPlanner.tsx")
    assert comp.exists(), "ExperimentPlanner.tsx missing"
    text = comp.read_text(encoding="utf-8")
    assert "buildExperimentPlannerPayload" in text
    assert "PREFER_HIGHER_SCORE" in text

    doc = Path("docs/PHASE3_UI_ARCHITECTURE.md")
    raw = doc.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    doc_text = raw.decode("utf-8")
    assert "(?" not in doc_text and "(-" not in doc_text
