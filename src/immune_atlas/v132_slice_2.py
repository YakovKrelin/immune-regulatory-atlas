"""Deterministic scaffold for v132 analytical cycle slice 2."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from typing import Iterable

from immune_atlas.v132_slice_1 import Slice1Record, summarize_v132_slice_1


@dataclass(frozen=True)
class Slice2Delta:
    """Delta comparison between slice 1 baseline and a candidate cohort."""

    axis: str
    baseline_mean_score: float
    candidate_mean_score: float
    delta_mean_score: float
    record_count: int


def compare_v132_slice_2(
    baseline_records: Iterable[Slice1Record],
    candidate_records: Iterable[Slice1Record],
    *,
    baseline_sha: str = "fdf3800",
    closeout_tag: str = "v132-slice-1-closeout-fdf3800",
) -> dict[str, object]:
    """Compare candidate slice-1 records against baseline per axis deterministically."""
    base_summary = summarize_v132_slice_1(
        baseline_records,
        baseline_sha=baseline_sha,
        closeout_tag=closeout_tag,
    )
    cand_summary = summarize_v132_slice_1(
        candidate_records,
        baseline_sha=baseline_sha,
        closeout_tag=closeout_tag,
    )

    by_axis: dict[str, dict[str, list[float]]] = {}
    for row in base_summary["records"]:  # type: ignore[attr-defined]
        axis = str(row["axis"])
        by_axis.setdefault(axis, {"base": [], "cand": []})["base"].append(float(row["score"]))
    for row in cand_summary["records"]:  # type: ignore[attr-defined]
        axis = str(row["axis"])
        by_axis.setdefault(axis, {"base": [], "cand": []})["cand"].append(float(row["score"]))

    deltas: list[dict[str, object]] = []
    for axis in sorted(by_axis.keys()):
        base_scores = by_axis[axis]["base"]
        cand_scores = by_axis[axis]["cand"]
        base_mean = round(sum(base_scores) / len(base_scores), 6) if base_scores else 0.0
        cand_mean = round(sum(cand_scores) / len(cand_scores), 6) if cand_scores else 0.0
        entry = Slice2Delta(
            axis=axis,
            baseline_mean_score=base_mean,
            candidate_mean_score=cand_mean,
            delta_mean_score=round(cand_mean - base_mean, 6),
            record_count=max(len(base_scores), len(cand_scores)),
        )
        deltas.append(
            {
                "axis": entry.axis,
                "baseline_mean_score": entry.baseline_mean_score,
                "candidate_mean_score": entry.candidate_mean_score,
                "delta_mean_score": entry.delta_mean_score,
                "record_count": entry.record_count,
            }
        )

    payload: dict[str, object] = {
        "slice": "v132_slice_2",
        "baseline_sha": baseline_sha,
        "closeout_tag": closeout_tag,
        "baseline_payload_sha256": base_summary["payload_sha256"],
        "candidate_payload_sha256": cand_summary["payload_sha256"],
        "axis_deltas": deltas,
    }
    payload["payload_sha256"] = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return payload
