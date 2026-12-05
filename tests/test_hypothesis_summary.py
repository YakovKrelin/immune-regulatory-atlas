"""Branch-complete tests for hypothesis_summary."""

from __future__ import annotations

import pytest

from src.hypothesis_summary import evaluate_bundle_verdict, summarize_rule_outcomes


def test_summarize_rule_outcomes_all_statuses() -> None:
    rows = [
        {"status": "PASS"},
        {"status": " fail "},
        {"status": "NOT_MEASURED"},
    ]
    result = summarize_rule_outcomes(rows)
    assert result == {
        "total": 3,
        "passed": 1,
        "failed": 1,
        "not_measured": 1,
    }


def test_summarize_rule_outcomes_empty_and_invalid_status() -> None:
    with pytest.raises(ValueError, match="must not be empty"):
        summarize_rule_outcomes([])

    with pytest.raises(ValueError, match="Unsupported outcome status"):
        summarize_rule_outcomes([{"status": "UNKNOWN"}])


def test_evaluate_bundle_verdict_branches() -> None:
    assert evaluate_bundle_verdict({"failed": 1, "not_measured": 0}) == "FAIL"
    assert evaluate_bundle_verdict({"failed": 0, "not_measured": 2}, allow_not_measured=False) == "INCOMPLETE"
    assert evaluate_bundle_verdict({"failed": 0, "not_measured": 2}, allow_not_measured=True) == "PASS"
    assert evaluate_bundle_verdict({"failed": 0, "not_measured": 0}) == "PASS"
