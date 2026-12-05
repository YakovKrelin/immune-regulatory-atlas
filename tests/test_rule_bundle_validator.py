"""Branch-complete tests for rule_bundle_validator."""

from __future__ import annotations

import pytest

from src.rule_bundle_validator import (
    validate_rule_bundle,
    validate_rule_definition,
)


def test_validate_rule_definition_valid_and_defaults() -> None:
    rule = {
        "id": " R-101 ",
        "signal": " il6 ",
        "operator": " >= ",
        "threshold": 5,
    }
    parsed = validate_rule_definition(rule)
    assert parsed == {
        "id": "R-101",
        "signal": "il6",
        "operator": ">=",
        "threshold": 5.0,
        "allow_zero": True,
        "default": None,
    }

    custom = validate_rule_definition(
        {
            "id": "R-102",
            "signal": "tnf",
            "operator": "!=",
            "threshold": 1.5,
            "allow_zero": False,
            "default": 0.25,
        }
    )
    assert custom["allow_zero"] is False
    assert custom["default"] == 0.25


@pytest.mark.parametrize(
    ("bad_rule", "exc_type", "match"),
    [
        (["bad"], TypeError, "Rule must be a mapping"),
        ({"id": "R-1", "signal": "s1"}, ValueError, "missing required keys"),
        ({"id": "   ", "signal": "s1", "operator": ">=", "threshold": 1}, ValueError, "Rule 'id'"),
        ({"id": "R-1", "signal": "  ", "operator": ">=", "threshold": 1}, ValueError, "Rule 'signal'"),
        ({"id": "R-1", "signal": "s1", "operator": "??", "threshold": 1}, ValueError, "Unsupported rule operator"),
        ({"id": "R-1", "signal": "s1", "operator": ">=", "threshold": True}, TypeError, "must be a numeric value"),
        ({"id": "R-1", "signal": "s1", "operator": ">=", "threshold": "1.0"}, TypeError, "must be a numeric value"),
    ],
)
def test_validate_rule_definition_errors(
    bad_rule: object, exc_type: type[Exception], match: str
) -> None:
    with pytest.raises(exc_type, match=match):
        validate_rule_definition(bad_rule)


def test_validate_rule_bundle_valid_empty_and_duplicate() -> None:
    bundle = [
        {"id": "R-1", "signal": "sig_a", "operator": ">", "threshold": 2.0},
        {"id": "R-2", "signal": "sig_b", "operator": "<=", "threshold": 10},
    ]
    validated = validate_rule_bundle(bundle)
    assert len(validated) == 2
    assert validated[0]["id"] == "R-1"

    with pytest.raises(ValueError, match="at least one rule"):
        validate_rule_bundle([])

    with pytest.raises(ValueError, match="Duplicate rule id"):
        validate_rule_bundle(
            [
                {"id": "DUP-1", "signal": "sig_a", "operator": "==", "threshold": 1.0},
                {"id": " DUP-1 ", "signal": "sig_b", "operator": "<", "threshold": 3.0},
            ]
        )
