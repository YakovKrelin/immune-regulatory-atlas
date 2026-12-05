"""Summary helpers for validated immune regulatory rule evaluations."""

from __future__ import annotations

from typing import Mapping, Sequence


def summarize_rule_outcomes(outcomes: Sequence[Mapping[str, object]]) -> dict[str, int]:
    """Count passed, failed, and unmeasured rule outcomes deterministically."""
    if not outcomes:
        raise ValueError("Outcomes sequence must not be empty.")

    counts = {
        "total": 0,
        "passed": 0,
        "failed": 0,
        "not_measured": 0,
    }

    for item in outcomes:
        counts["total"] += 1
        status = str(item.get("status", "")).strip().upper()
        if status == "PASS":
            counts["passed"] += 1
        elif status == "FAIL":
            counts["failed"] += 1
        elif status == "NOT_MEASURED":
            counts["not_measured"] += 1
        else:
            raise ValueError(f"Unsupported outcome status: {status!r}.")

    return counts


def evaluate_bundle_verdict(summary: Mapping[str, int], allow_not_measured: bool = False) -> str:
    """Return a deterministic bundle verdict from a summary mapping."""
    failed = int(summary.get("failed", 0))
    not_measured = int(summary.get("not_measured", 0))

    if failed > 0:
        return "FAIL"
    if not_measured > 0 and not allow_not_measured:
        return "INCOMPLETE"
    return "PASS"
