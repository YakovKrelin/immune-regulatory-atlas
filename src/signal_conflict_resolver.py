"""Deterministic resolution for conflicting immune signal evaluations."""

from __future__ import annotations

from typing import Mapping, Sequence


def resolve_signal_polarity(
    observations: Sequence[Mapping[str, object]],
    tie_breaker: str = "CONSERVATIVE",
) -> str:
    """Resolve conflicting activation/inhibition signals into a deterministic polarity."""
    normalized_tie = tie_breaker.strip().upper()
    if normalized_tie not in {"CONSERVATIVE", "ACTIVATING", "INHIBITING"}:
        raise ValueError(f"Unsupported tie_breaker: {tie_breaker!r}.")

    if not observations:
        return "UNKNOWN"

    activating = 0
    inhibiting = 0

    for obs in observations:
        direction = str(obs.get("direction", "")).strip().upper()
        if direction == "ACTIVATING":
            activating += 1
        elif direction == "INHIBITING":
            inhibiting += 1
        elif direction == "NEUTRAL":
            continue
        else:
            raise ValueError(f"Unsupported signal direction: {direction!r}.")

    if activating > inhibiting:
        return "ACTIVATING"
    if inhibiting > activating:
        return "INHIBITING"
    if activating == 0 and inhibiting == 0:
        return "NEUTRAL"
    if normalized_tie == "CONSERVATIVE":
        return "CONFLICTED"
    return normalized_tie
