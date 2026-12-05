"""Validation and normalization helpers for declarative rule bundles."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

ALLOWED_OPERATORS: tuple[str, ...] = (">=", "<=", ">", "<", "==", "!=")
REQUIRED_RULE_KEYS: tuple[str, ...] = ("id", "signal", "operator", "threshold")


def validate_rule_definition(rule: Any) -> dict[str, Any]:
    """Validate a single rule mapping and return normalized fields."""
    if not isinstance(rule, Mapping):
        raise TypeError(f"Rule must be a mapping, got {type(rule).__name__}.")

    missing = [key for key in REQUIRED_RULE_KEYS if key not in rule]
    if missing:
        raise ValueError(f"Rule missing required keys: {', '.join(missing)}.")

    rule_id = str(rule["id"]).strip()
    signal = str(rule["signal"]).strip()
    operator = str(rule["operator"]).strip()
    if not rule_id:
        raise ValueError("Rule 'id' must not be empty.")
    if not signal:
        raise ValueError("Rule 'signal' must not be empty.")
    if operator not in ALLOWED_OPERATORS:
        raise ValueError(f"Unsupported rule operator: {operator!r}.")

    raw_threshold = rule["threshold"]
    if isinstance(raw_threshold, bool) or not isinstance(raw_threshold, (int, float)):
        raise TypeError("Rule 'threshold' must be a numeric value.")

    return {
        "id": rule_id,
        "signal": signal,
        "operator": operator,
        "threshold": float(raw_threshold),
        "allow_zero": bool(rule.get("allow_zero", True)),
        "default": rule.get("default"),
    }


def validate_rule_bundle(rules: Sequence[Any]) -> list[dict[str, Any]]:
    """Validate an ordered sequence of rules and reject duplicate rule IDs."""
    if not rules:
        raise ValueError("Rule bundle must contain at least one rule.")

    seen_ids: set[str] = set()
    validated: list[dict[str, Any]] = []

    for raw_rule in rules:
        parsed = validate_rule_definition(raw_rule)
        rule_id = parsed["id"]
        if rule_id in seen_ids:
            raise ValueError(f"Duplicate rule id detected: {rule_id!r}.")
        seen_ids.add(rule_id)
        validated.append(parsed)

    return validated
