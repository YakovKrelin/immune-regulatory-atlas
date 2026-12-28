from pathlib import Path


def test_experiment_planner_functional_exports_and_hygiene() -> None:
    comp = Path("web/src/components/ExperimentPlanner.tsx")
    assert comp.exists(), "ExperimentPlanner.tsx missing"
    raw = comp.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    assert b"\r\n" not in raw
    text = raw.decode("utf-8")

    for symbol in (
        "ResolutionPolicy",
        "PlannerConflictCandidate",
        "ExperimentPlanPayload",
        "buildExperimentPlannerPayload",
        "selectPlannerConflictIds",
        "should_abstain",
        "DROP_CONFLICTING",
        "PREFER_HIGHER_SCORE",
        "ABSTAIN",
    ):
        assert symbol in text, f"Missing expected symbol: {symbol}"
