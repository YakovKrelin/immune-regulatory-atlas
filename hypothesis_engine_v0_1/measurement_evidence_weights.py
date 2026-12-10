from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Any, Mapping

from hypothesis_engine_v0_1.measurement_level import (
    MeasurementLevel,
    normalize_measurement_level,
    validate_measurement_level,
)

DEFAULT_MEASUREMENT_LEVEL_WEIGHTS: dict[MeasurementLevel, float] = {
    MeasurementLevel.MRNA: 0.50,
    MeasurementLevel.PROTEIN: 0.75,
    MeasurementLevel.SECRETION: 0.85,
    MeasurementLevel.ACTIVITY: 1.00,
}


@dataclass(frozen=True)
class WeightedEvidenceResult:
    """Evidence score adjusted by biological measurement-level weight."""

    level: MeasurementLevel | None
    raw_score: float | None
    measurement_weight: float | None
    weighted_score: float | None
    is_valid: bool
    errors: tuple[str, ...] = field(default_factory=tuple)
    warnings: tuple[str, ...] = field(default_factory=tuple)


def _validate_weight_value(weight: Any, label: str) -> float:
    if isinstance(weight, bool) or not isinstance(weight, (int, float)):
        raise ValueError(f"{label} must be numeric, got {type(weight).__name__}")
    numeric = float(weight)
    if not math.isfinite(numeric) or numeric <= 0.0 or numeric > 1.0:
        raise ValueError(f"{label} must be finite and in (0.0, 1.0], got {weight!r}")
    return numeric


def build_measurement_weight_map(
    custom_weights: Mapping[Any, Any] | None = None,
) -> dict[MeasurementLevel, float]:
    """Build a complete measurement-level weight mapping with optional overrides."""
    resolved = dict(DEFAULT_MEASUREMENT_LEVEL_WEIGHTS)
    if custom_weights is None:
        return resolved

    for raw_key, raw_val in custom_weights.items():
        level = normalize_measurement_level(raw_key)
        if level is None:
            raise ValueError(f"Unsupported measurement level key in weights: {raw_key!r}")
        resolved[level] = _validate_weight_value(raw_val, f"Weight for {level.value}")

    return resolved


def get_measurement_level_weight(
    raw_level: Any,
    *,
    weights: Mapping[Any, Any] | None = None,
) -> float:
    """Return the evidence weight for a canonical or alias measurement level."""
    level = normalize_measurement_level(raw_level)
    if level is None:
        raise ValueError(f"Unsupported or invalid measurement level: {raw_level!r}")

    weight_map = build_measurement_weight_map(weights)
    return weight_map[level]


def apply_measurement_weight_to_evidence(
    evidence_score: Any,
    raw_level: Any,
    *,
    weights: Mapping[Any, Any] | None = None,
    unit: str | None = None,
    allow_negative_score: bool = False,
) -> WeightedEvidenceResult:
    """Validate an evidence score and measurement level, returning a weighted score."""
    errors: list[str] = []
    warnings: list[str] = []

    raw_score_num: float | None = None
    if isinstance(evidence_score, bool) or not isinstance(evidence_score, (int, float)):
        errors.append(
            f"Evidence score must be numeric, got {type(evidence_score).__name__}"
        )
    else:
        raw_score_num = float(evidence_score)
        if not math.isfinite(raw_score_num):
            errors.append("Evidence score must be finite (not NaN or inf)")
            raw_score_num = None
        elif not allow_negative_score and raw_score_num < 0.0:
            errors.append("Evidence score must be non-negative")

    level_check = validate_measurement_level(raw_level, unit=unit)
    if not level_check.is_valid:
        errors.extend(level_check.errors)
    warnings.extend(level_check.warnings)

    weight_map: dict[MeasurementLevel, float] | None = None
    try:
        weight_map = build_measurement_weight_map(weights)
    except ValueError as exc:
        errors.append(str(exc))

    if errors or level_check.level is None or raw_score_num is None or weight_map is None:
        return WeightedEvidenceResult(
            level=None,
            raw_score=raw_score_num,
            measurement_weight=None,
            weighted_score=None,
            is_valid=False,
            errors=tuple(errors),
            warnings=tuple(warnings),
        )

    weight = weight_map[level_check.level]
    weighted = raw_score_num * weight

    return WeightedEvidenceResult(
        level=level_check.level,
        raw_score=raw_score_num,
        measurement_weight=weight,
        weighted_score=weighted,
        is_valid=True,
        errors=(),
        warnings=tuple(warnings),
    )