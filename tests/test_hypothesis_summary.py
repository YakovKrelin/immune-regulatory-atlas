"""Branch-complete tests for hypothesis_summary."""

from __future__ import annotations

import pytest

from src.hypothesis_summary import format_hypothesis_line, summarize_hypothesis_scores


def test_summarize_hypothesis_scores_statuses() -> None:
    assert summarize_hypothesis_scores(" H-01 ", []) == {
        "hypothesis_id": "H-01",
        "count": 0,
        "mean": 0.0,
        "above_threshold": 0,
        "status": "NO_EVIDENCE",
    }

    supported = summarize_hypothesis_scores("H-02", [0.8, 0.9], threshold=0.75)
    assert supported["status"] == "SUPPORTED"
    assert supported["above_threshold"] == 2

    partial = summarize_hypothesis_scores("H-03", [0.9, 0.4], threshold=0.75)
    assert partial["status"] == "PARTIAL"
    assert partial["above_threshold"] == 1

    unsupported = summarize_hypothesis_scores("H-04", [0.2, 0.5], threshold=0.75)
    assert unsupported["status"] == "UNSUPPORTED"
    assert unsupported["above_threshold"] == 0


def test_summarize_hypothesis_scores_validation_errors() -> None:
    with pytest.raises(ValueError, match="hypothesis_id"):
        summarize_hypothesis_scores("   ", [0.5])

    with pytest.raises(ValueError, match="threshold"):
        summarize_hypothesis_scores("H-05", [0.5], threshold=1.5)

    with pytest.raises(ValueError, match="Score out of"):
        summarize_hypothesis_scores("H-06", [-0.1])


def test_format_hypothesis_line_branches() -> None:
    summary = summarize_hypothesis_scores("H-07", [0.85, 0.95], threshold=0.75)
    line = format_hypothesis_line(summary)
    assert line == "[H-07] status=SUPPORTED n=2 mean=0.9000"

    fallback_line = format_hypothesis_line({"hypothesis_id": "H-08", "status": ""})
    assert fallback_line == "[H-08] status=UNKNOWN n=0 mean=0.0000"

    with pytest.raises(ValueError, match="hypothesis_id"):
        format_hypothesis_line({})
