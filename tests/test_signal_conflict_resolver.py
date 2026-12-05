"""Branch-complete tests for signal_conflict_resolver."""

from __future__ import annotations

import pytest

from src.signal_conflict_resolver import resolve_signal_polarity


def test_resolve_signal_polarity_majority_and_neutral() -> None:
    assert resolve_signal_polarity([{"direction": "activating"}]) == "ACTIVATING"
    assert resolve_signal_polarity([{"direction": " INHIBITING "}]) == "INHIBITING"
    assert resolve_signal_polarity([{"direction": "neutral"}]) == "NEUTRAL"
    assert resolve_signal_polarity([]) == "UNKNOWN"


def test_resolve_signal_polarity_ties_and_breakers() -> None:
    tied = [{"direction": "ACTIVATING"}, {"direction": "INHIBITING"}]
    assert resolve_signal_polarity(tied) == "CONFLICTED"
    assert resolve_signal_polarity(tied, tie_breaker="activating") == "ACTIVATING"
    assert resolve_signal_polarity(tied, tie_breaker="INHIBITING") == "INHIBITING"


def test_resolve_signal_polarity_invalid_inputs() -> None:
    with pytest.raises(ValueError, match="Unsupported tie_breaker"):
        resolve_signal_polarity([], tie_breaker="INVALID")

    with pytest.raises(ValueError, match="Unsupported signal direction"):
        resolve_signal_polarity([{"direction": "BOGUS"}])
