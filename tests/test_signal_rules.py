"""Branch-complete tests for signal_rules."""

from __future__ import annotations

import math
import pytest

from src.signal_rules import (
    evaluate_rule_condition,
    normalize_signal_value,
    resolve_hypothesis_signals,
    summarize_evaluation_result,
)


def test_normalize_signal_value_none_and_markers() -> None:
    assert normalize_signal_value(None) is None
    assert normalize_signal_value(None, default=1.5) == 1.5
    assert normalize_signal_value("NOT_MEASURED", default=0.0) == 0.0
    assert normalize_signal_value("  n/a ", default=-1.0) == -1.0
    assert normalize_signal_value("2.5") == 2.5


def test_normalize_signal_value_numbers_zero_and_non_finite() -> None:
    assert normalize_signal_value(3) == 3.0
    assert normalize_signal_value(0.0, allow_zero=True) == 0.0
    assert normalize_signal_value(0.0, default=5.0, allow_zero=False) == 5.0
    assert normalize_signal_value(float("nan"), default=2.0) == 2.0
    assert normalize_signal_value(float("inf"), default=2.0) == 2.0


def test_normalize_signal_value_invalid_types_and_strings() -> None:
    with pytest.raises(ValueError, match="Non-numeric signal string"):
        normalize_signal_value("bad_token")
    with pytest.raises(TypeError, match="Boolean value"):
        normalize_signal_value(True)
    with pytest.raises(TypeError, match="Unsupported signal value type"):
        normalize_signal_value([1, 2])


@pytest.mark.parametrize(
    ("actual", "threshold", "operator", "expected"),
    [
        (5.0, 5.0, ">=", True),
        (4.9, 5.0, ">=", False),
        (5.0, 5.0, "<=", True),
        (5.1, 5.0, "<=", False),
        (5.1, 5.0, ">", True),
        (5.0, 5.0, ">", False),
        (4.9, 5.0, "<", True),
        (5.0, 5.0, "<", False),
        (2.0, 2.0, "==", True),
        (2.0, 3.0, "==", False),
        (2.0, 3.0, "!=", True),
        (2.0, 2.0, "!=", False),
    ],
)
def test_evaluate_rule_condition_operators(
    actual: float, threshold: float, operator: str, expected: bool
) -> None:
    assert evaluate_rule_condition(actual, threshold, operator) is expected


def test_evaluate_rule_condition_invalid_operator() -> None:
    with pytest.raises(ValueError, match="Unsupported operator"):
        evaluate_rule_condition(1.0, 1.0, "~~")


def test_resolve_hypothesis_signals_all_paths() -> None:
    signals = {
        "il6": "4.5",
        "tnf": "NOT_MEASURED",
        "ifng": 0.0,
    }
    rules = [
        {"id": "R1", "signal": "il6", "operator": ">=", "threshold": 4.5},
        {"id": "R2", "signal": "il6", "operator": ">", "threshold": 10.0},
        {"id": "R3", "signal": "tnf", "operator": ">=", "threshold": 1.0},
        {"id": "R4", "signal": "missing_sig", "operator": ">=", "threshold": 1.0},
        {
            "id": "R5",
            "signal": "ifng",
            "operator": ">=",
            "threshold": 1.0,
            "default": 2.0,
            "allow_zero": False,
        },
    ]

    outcomes = resolve_hypothesis_signals(signals, rules)
    assert [o["status"] for o in outcomes] == [
        "PASSED",
        "FAILED",
        "NOT_MEASURED",
        "NOT_MEASURED",
        "PASSED",
    ]
    assert outcomes[0]["value"] == 4.5
    assert outcomes[1]["passed"] is False
    assert outcomes[3]["value"] is None
    assert outcomes[4]["value"] == 2.0


def test_summarize_evaluation_result_modes() -> None:
    empty_summary = summarize_evaluation_result([])
    assert empty_summary == {
        "total": 0,
        "passed": 0,
        "failed": 0,
        "not_measured": 0,
        "all_passed": False,
    }

    mixed_outcomes = [
        {"status": "PASSED"},
        {"status": "FAILED"},
        {"status": "NOT_MEASURED"},
    ]
    mixed_summary = summarize_evaluation_result(mixed_outcomes, strict=False)
    assert mixed_summary == {
        "total": 3,
        "passed": 1,
        "failed": 1,
        "not_measured": 1,
        "all_passed": False,
    }

    with pytest.raises(ValueError, match="Strict evaluation failed"):
        summarize_evaluation_result(mixed_outcomes, strict=True)

    passing_outcomes = [{"status": "PASSED"}, {"status": "PASSED"}]
    strict_summary = summarize_evaluation_result(passing_outcomes, strict=True)
    assert strict_summary["all_passed"] is True
