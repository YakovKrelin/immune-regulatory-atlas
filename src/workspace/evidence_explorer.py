from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import math

ALLOWED_EVIDENCE_TIERS = ("LOW", "MODERATE", "HIGH")
ALLOWED_MEASUREMENT_LEVELS = (
    "mrna",
    "total_protein",
    "secreted_protein",
    "pathway_activity",
    "cell_proportion",
)

@dataclass(frozen=True)
class EvidenceRecord:
    record_id: str
    axis: str
    measurement_level: str
    score: float
    tier: str
    source_ref: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    def digest(self) -> str:
        raw = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

def score_to_tier(score: float) -> str:
    if isinstance(score, bool) or not isinstance(score, (int, float)):
        raise ValueError("score must be a finite number in [0.0, 1.0]")
    val = float(score)
    if not math.isfinite(val) or val < 0.0 or val > 1.0:
        raise ValueError(f"score out of range [0.0, 1.0]: {val}")
    if val < 0.4:
        return "LOW"
    if val < 0.75:
        return "MODERATE"
    return "HIGH"

def validate_evidence_record(payload: dict[str, object]) -> EvidenceRecord:
    required = ("record_id", "axis", "measurement_level", "score", "source_ref")
    missing = [k for k in required if k not in payload]
    if missing:
        raise ValueError(f"Missing required evidence fields: {missing}")
    cleaned: dict[str, str] = {}
    for field in ("record_id", "axis", "measurement_level", "source_ref"):
        val = payload[field]
        if not isinstance(val, str) or not val.strip():
            raise ValueError(f"Invalid string field {field!r}")
        cleaned[field] = val.strip()
    level = cleaned["measurement_level"].lower()
    if level not in ALLOWED_MEASUREMENT_LEVELS:
        raise ValueError(f"Unsupported measurement_level: {level!r}")
    score = float(payload["score"]) if not isinstance(payload["score"], bool) else (_ for _ in ()).throw(ValueError("score cannot be bool"))
    tier = score_to_tier(score)
    return EvidenceRecord(
        record_id=cleaned["record_id"],
        axis=cleaned["axis"],
        measurement_level=level,
        score=score,
        tier=tier,
        source_ref=cleaned["source_ref"],
    )

def filter_evidence_records(
    records: list[EvidenceRecord],
    axis: str | None = None,
    tier: str | None = None,
) -> list[EvidenceRecord]:
    out = list(records)
    if axis is not None:
        axis_clean = axis.strip()
        out = [r for r in out if r.axis == axis_clean]
    if tier is not None:
        tier_clean = tier.strip().upper()
        if tier_clean not in ALLOWED_EVIDENCE_TIERS:
            raise ValueError(f"Invalid tier filter: {tier!r}")
        out = [r for r in out if r.tier == tier_clean]
    return sorted(out, key=lambda r: (r.record_id, r.digest()))
