"""Deterministic scaffold for v132 analytical cycle slice 3."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from typing import Iterable

from immune_atlas.v132_slice_1 import Slice1Record
from immune_atlas.v132_slice_2 import compare_v132_slice_2


@dataclass(frozen=True)
class Slice3GateSummary:
    """Release-gate verdict summarizing deterministic axis deltas."""

    axis: str
    delta_mean_score: float
    abs_delta: float
    within_threshold: bool


def evaluate_v132_slice_3_gate(
    baseline_records: Iterable[Slice1Record],
    candidate_records: Iterable[Slice1Record],
    *,
    max_abs_delta: float = 0.25,
    baseline_sha: str = "1dfc5e3",
    closeout_tag: str = "v132-slice-2-closeout-1dfc5e3",
) -> dict[str, object]:
    """Evaluate deterministic gate verdicts from slice-2 axis comparisons."""
    if max_abs_delta < 0.0:
        raise ValueError("max_abs_delta must be non-negative")

    comparison = compare_v132_slice_2(baseline_records, candidate_records)
    raw_deltas = comparison["axis_deltas"]  # type: ignore[index]

    summaries: list[dict[str, object]] = []
    overall_pass = True
    for row in raw_deltas:  # type: ignore[union-attr]
        axis = str(row["axis"])
        delta = float(row["delta_mean_score"])
        abs_delta = round(abs(delta), 6)
        passed = abs_delta <= max_abs_delta
        if not passed:
            overall_pass = False
        gate = Slice3GateSummary(
            axis=axis,
            delta_mean_score=delta,
            abs_delta=abs_delta,
            within_threshold=passed,
        )
        summaries.append(
            {
                "axis": gate.axis,
                "delta_mean_score": gate.delta_mean_score,
                "abs_delta": gate.abs_delta,
                "within_threshold": gate.within_threshold,
            }
        )

    payload: dict[str, object] = {
        "slice": "v132_slice_3",
        "baseline_sha": baseline_sha,
        "closeout_tag": closeout_tag,
        "max_abs_delta": max_abs_delta,
        "overall_pass": overall_pass,
        "slice_2_payload_sha256": comparison["payload_sha256"],
        "axis_gates": summaries,
    }
    payload["payload_sha256"] = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return payload
