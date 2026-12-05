"""Deterministic signal normalization and rule evaluation helpers."""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence


def normalize_signal_value(
    value: Any,
    *,
    default: float | None = None,
    allow_zero: bool = True,
) -> float | None:
    """Normalize a raw signal value to a finite float or fallback default."""
    if value is None:
        return default

    if isinstance(value, str):
        cleaned = value.strip().upper()
        if cleaned in {"", "NA", "N/A", "NONE", "NULL", "NOT_MEASURED"}:
            return default
        try:
            numeric = float(cleaned)
        except ValueError as exc:
            raise ValueError(f"Non-numeric signal string: {value!r}") from exc
    elif isinstance(value, bool):
        raise TypeError("Boolean value is not a valid signal measurement.")
    elif isinstance(value, (int, float)):
        numeric = float(value)
    else:
        raise TypeError(f"Unsupported signal value type: {type(value).__name__}")

    if math.isnan(numeric) or math.isinf(numeric):
        return default

    if numeric == 0.0 and not allow_zero:
        return default

    return numeric


def evaluate_rule_condition(actual: float, threshold: float, operator: str) -> bool:
    """Evaluate a comparison operator between actual and threshold."""
    op = operator.strip()
    if op == ">=":
        return actual >= threshold
    if op == "<=":
        return actual <= threshold
    if op == ">":
        return actual > threshold
    if op == "<":
        return actual < threshold
    if op == "==":
        return actual == threshold
    if op == "!=":
        return actual != threshold
    raise ValueError(f"Unsupported operator: {operator!r}")


def resolve_hypothesis_signals(
    signals: Mapping[str, Any],
    rules: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Evaluate ordered rule definitions against raw signal measurements."""
    results: list[dict[str, Any]] = []

    for rule in rules:
        rule_id = str(rule["id"])
        signal_key = str(rule["signal"])
        operator = str(rule["operator"])
        threshold = float(rule["threshold"])
        default_val = rule.get("default")
        allow_zero = bool(rule.get("allow_zero", True))

        if signal_key not in signals:
            results.append(
                {
                    "id": rule_id,
                    "signal": signal_key,
                    "status": "NOT_MEASURED",
                    "value": None,
                    "passed": False,
                }
            )
            continue

        normalized = normalize_signal_value(
            signals[signal_key],
            default=default_val,
            allow_zero=allow_zero,
        )
        if normalized is None:
            results.append(
                {
                    "id": rule_id,
                    "signal": signal_key,
                    "status": "NOT_MEASURED",
                    "value": None,
                    "passed": False,
                }
            )
            continue

        passed = evaluate_rule_condition(normalized, threshold, operator)
        results.append(
            {
                "id": rule_id,
                "signal": signal_key,
                "status": "PASSED" if passed else "FAILED",
                "value": normalized,
                "passed": passed,
            }
        )

    return results


def summarize_evaluation_result(
    outcomes: Sequence[Mapping[str, Any]],
    *,
    strict: bool = False,
) -> dict[str, int | bool]:
    """Summarize evaluated rule outcomes and optionally enforce strict pass."""
    total = len(outcomes)
    passed_count = 0
    failed_count = 0
    not_measured_count = 0

    for item in outcomes:
        status = item.get("status")
        if status == "PASSED":
            passed_count += 1
        elif status == "FAILED":
            failed_count += 1
        else:
            not_measured_count += 1

    all_passed = total > 0 and passed_count == total
    if strict and not all_passed:
        raise ValueError(
            f"Strict evaluation failed: passed={passed_count}, failed={failed_count}, "
            f"not_measured={not_measured_count}, total={total}"
        )

    return {
        "total": total,
        "passed": passed_count,
        "failed": failed_count,
        "not_measured": not_measured_count,
        "all_passed": all_passed,
    }
