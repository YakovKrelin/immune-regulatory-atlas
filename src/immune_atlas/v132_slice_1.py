"""Deterministic scaffold for v132 analytical cycle slice 1."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class Slice1Record:
    """Normalized record evaluated by v132 slice 1."""

    record_id: str
    axis: str
    score: float
    evidence_count: int

    def to_dict(self) -> dict[str, object]:
        return {
            "record_id": self.record_id,
            "axis": self.axis,
            "score": round(float(self.score), 6),
            "evidence_count": int(self.evidence_count),
        }


def summarize_v132_slice_1(
    records: Iterable[Slice1Record],
    *,
    baseline_sha: str = "ea6fc8f",
    closeout_tag: str = "v132-closeout-ea6fc8f",
) -> dict[str, object]:
    """Return a deterministic, JSON-serializable summary for v132 slice 1."""
    ordered = sorted(records, key=lambda r: (r.axis, r.record_id))
    serialized = [r.to_dict() for r in ordered]
    mean_score = (
        round(sum(float(r.score) for r in ordered) / len(ordered), 6)
        if ordered
        else 0.0
    )
    total_evidence = sum(int(r.evidence_count) for r in ordered)
    payload = {
        "slice": "v132_slice_1",
        "baseline_sha": baseline_sha,
        "closeout_tag": closeout_tag,
        "record_count": len(ordered),
        "total_evidence_count": total_evidence,
        "mean_score": mean_score,
        "records": serialized,
    }
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    payload["payload_sha256"] = digest
    return payload


def verify_v132_contract_manifest(repo_root: Path) -> dict[str, str]:
    """Verify v132_contract/SHA256SUMS_v132.csv matches file digests."""
    contract_dir = repo_root / "v132_contract"
    sums_path = contract_dir / "SHA256SUMS_v132.csv"
    if not sums_path.is_file():
        raise FileNotFoundError(f"Missing contract manifest: {sums_path}")

    verified: dict[str, str] = {}
    lines = [
        line.strip()
        for line in sums_path.read_text(encoding="utf-8").splitlines()[1:]
        if line.strip()
    ]
    for line in lines:
        filename, expected_sha = line.split(",", 1)
        target = contract_dir / filename.strip()
        raw = target.read_bytes()
        actual_sha = hashlib.sha256(raw).hexdigest()
        if actual_sha != expected_sha.strip().lower():
            raise ValueError(
                f"Manifest SHA-256 mismatch for {filename}: expected={expected_sha} actual={actual_sha}"
            )
        verified[filename.strip()] = actual_sha
    return verified
