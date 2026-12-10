from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import math
from typing import Any


class MeasurementLevel(str, Enum):
    """Canonical biological measurement levels supported by the engine."""

    MRNA = "mrna"
    PROTEIN = "protein"
    SECRETION = "secretion"
    ACTIVITY = "activity"


_LEVEL_ALIASES: dict[str, MeasurementLevel] = {
    "mrna": MeasurementLevel.MRNA,
    "m_rna": MeasurementLevel.MRNA,
    "transcript": MeasurementLevel.MRNA,
    "transcriptomic": MeasurementLevel.MRNA,
    "protein": MeasurementLevel.PROTEIN,
    "prot": MeasurementLevel.PROTEIN,
    "secretion": MeasurementLevel.SECRETION,
    "secreted": MeasurementLevel.SECRETION,
    "supernatant": MeasurementLevel.SECRETION,
    "activity": MeasurementLevel.ACTIVITY,
    "functional_activity": MeasurementLevel.ACTIVITY,
}

_TYPICAL_UNITS: dict[MeasurementLevel, frozenset[str]] = {
    MeasurementLevel.MRNA: frozenset({"tpm", "fpkm", "rpkm", "cpm", "log2fc", "fc", "normalized_counts"}),
    MeasurementLevel.PROTEIN: frozenset({"pg/ml", "ng/ml", "ug/ml", "mfi", "log2fc", "fc", "au"}),
    MeasurementLevel.SECRETION: frozenset({"pg/ml", "ng/ml", "ug/ml", "pm", "nm", "au", "fold_change"}),
    MeasurementLevel.ACTIVITY: frozenset({"au", "percent_activity", "%_activity", "fold_change", "ic50", "ec50", "luminescence", "absorbance"}),
}


@dataclass(frozen=True)
class MeasurementValidationResult:
    """Result of validating a measurement level and optional measurement payload."""

    level: MeasurementLevel | None
    raw_level: Any
    is_valid: bool
    errors: tuple[str, ...] = field(default_factory=tuple)
    warnings: tuple[str, ...] = field(default_factory=tuple)


def normalize_measurement_level(raw_level: Any) -> MeasurementLevel | None:
    """Normalize a known measurement level representation or return None if invalid."""
    if isinstance(raw_level, MeasurementLevel):
        return raw_level

    if isinstance(raw_level, bool) or not isinstance(raw_level, str):
        return None

    cleaned = raw_level.strip().lower().replace("-", "_").replace(" ", "_")
    if not cleaned:
        return None

    return _LEVEL_ALIASES.get(cleaned)


def validate_measurement_level(
    raw_level: Any,
    *,
    value: Any = None,
    unit: str | None = None,
    allow_negative_value: bool = True,
) -> MeasurementValidationResult:
    """Validate measurement level, optional numeric reading, and optional unit."""
    errors: list[str] = []
    warnings: list[str] = []

    level = normalize_measurement_level(raw_level)
    if level is None:
        errors.append(f"Unsupported or invalid measurement level: {raw_level!r}")

    if value is not None:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            errors.append(f"Measurement value must be numeric or None, got {type(value).__name__}")
        else:
            numeric_val = float(value)
            if not math.isfinite(numeric_val):
                errors.append("Measurement value must be finite (not NaN or inf)")
            elif not allow_negative_value and numeric_val < 0.0:
                errors.append("Measurement value must be non-negative")

    if unit is not None:
        if not isinstance(unit, str) or not unit.strip():
            errors.append("Measurement unit must be a non-empty string when provided")
        elif level is not None:
            normalized_unit = unit.strip().lower()
            if normalized_unit not in _TYPICAL_UNITS[level]:
                warnings.append(
                    f"Unit {unit!r} is non-standard for measurement level {level.value!r}"
                )

    return MeasurementValidationResult(
        level=level if not errors else None,
        raw_level=raw_level,
        is_valid=len(errors) == 0,
        errors=tuple(errors),
        warnings=tuple(warnings),
    )