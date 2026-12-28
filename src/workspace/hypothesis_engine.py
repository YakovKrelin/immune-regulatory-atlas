from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import math

ALLOWED_INFERENCE_MODES = (
    "abstention",
    "weak_inference",
    "partial_conditional",
    "conditional",
)

@dataclass(frozen=True)
class HypothesisSpec:
    hypothesis_id: str
    claim: str
    axis: str
    evidence_score: float
    has_perturbation: bool
    inference_mode: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    def digest(self) -> str:
        raw = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

def _check_unit_float(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number in [0.0, 1.0]")
    num = float(value)
    if not math.isfinite(num) or num < 0.0 or num > 1.0:
        raise ValueError(f"{name} out of range [0.0, 1.0]: {num}")
    return num

def validate_hypothesis_payload(payload: dict[str, object]) -> HypothesisSpec:
    required = ("hypothesis_id", "claim", "axis", "evidence_score", "has_perturbation")
    missing = [k for k in required if k not in payload]
    if missing:
        raise ValueError(f"Missing required hypothesis fields: {missing}")
    text_fields: dict[str, str] = {}
    for field in ("hypothesis_id", "claim", "axis"):
        val = payload[field]
        if not isinstance(val, str) or not val.strip():
            raise ValueError(f"Invalid string field {field!r}")
        text_fields[field] = val.strip()
    score = _check_unit_float(payload["evidence_score"], "evidence_score")
    pert = payload["has_perturbation"]
    if not isinstance(pert, bool):
        raise ValueError("has_perturbation must be a bool")
    if score < 0.25:
        mode = "abstention"
    elif not pert:
        mode = "weak_inference" if score < 0.75 else "partial_conditional"
    else:
        mode = "partial_conditional" if score < 0.75 else "conditional"
    return HypothesisSpec(
        hypothesis_id=text_fields["hypothesis_id"],
        claim=text_fields["claim"],
        axis=text_fields["axis"],
        evidence_score=score,
        has_perturbation=pert,
        inference_mode=mode,
    )
