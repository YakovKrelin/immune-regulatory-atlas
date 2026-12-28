from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import math

ALLOWED_CONFLICT_SEVERITIES = ("NONE", "MINOR", "MODERATE", "MAJOR")

@dataclass(frozen=True)
class ConflictRecord:
    conflict_id: str
    axis: str
    left_ref: str
    right_ref: str
    delta_score: float
    severity: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    def digest(self) -> str:
        raw = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

def _check_score(val: object, name: str) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ValueError(f"{name} must be a finite number in [0.0, 1.0]")
    num = float(val)
    if not math.isfinite(num) or num < 0.0 or num > 1.0:
        raise ValueError(f"{name} out of range [0.0, 1.0]: {num}")
    return num

def classify_conflict(left_score: float, right_score: float, opposite_polarity: bool) -> tuple[float, str]:
    left = _check_score(left_score, "left_score")
    right = _check_score(right_score, "right_score")
    if not isinstance(opposite_polarity, bool):
        raise ValueError("opposite_polarity must be a bool")
    delta = round(abs(left - right), 6)
    if not opposite_polarity:
        return delta, "NONE"
    magnitude = max(left, right)
    if magnitude < 0.35:
        return delta, "MINOR"
    if magnitude < 0.75:
        return delta, "MODERATE"
    return delta, "MAJOR"

def validate_conflict_payload(payload: dict[str, object]) -> ConflictRecord:
    required = ("conflict_id", "axis", "left_ref", "right_ref", "left_score", "right_score", "opposite_polarity")
    missing = [k for k in required if k not in payload]
    if missing:
        raise ValueError(f"Missing required conflict fields: {missing}")
    cleaned: dict[str, str] = {}
    for field in ("conflict_id", "axis", "left_ref", "right_ref"):
        val = payload[field]
        if not isinstance(val, str) or not val.strip():
            raise ValueError(f"Invalid string field {field!r}")
        cleaned[field] = val.strip()
    delta, severity = classify_conflict(
        payload["left_score"],
        payload["right_score"],
        payload["opposite_polarity"],
    )
    return ConflictRecord(
        conflict_id=cleaned["conflict_id"],
        axis=cleaned["axis"],
        left_ref=cleaned["left_ref"],
        right_ref=cleaned["right_ref"],
        delta_score=delta,
        severity=severity,
    )
