from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace
import math
from typing import Any, Literal

MeasurementLevel = Literal[
    "mrna",
    "total_protein",
    "secreted_protein",
    "pathway_activity",
    "cell_proportion",
]

ALLOWED_MEASUREMENT_LEVELS: frozenset[str] = frozenset(
    {
        "mrna",
        "total_protein",
        "secreted_protein",
        "pathway_activity",
        "cell_proportion",
    }
)

ALLOWED_TIMEPOINT_UNITS: frozenset[str] = frozenset({"s", "min", "h", "d"})
ALLOWED_DOSE_UNITS: frozenset[str] = frozenset({"ng/ml", "ug/ml", "nm", "um", "mm", "moi"})


class ContextValidationError(ValueError):
    """Raised when a BiologicalContext fails schema or value validation."""


def _normalize_required_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str):
        raise ContextValidationError(f"{field_name} must be a non-empty string")
    normalized = value.strip().lower()
    if not normalized:
        raise ContextValidationError(f"{field_name} must be a non-empty string")
    return normalized


def _normalize_optional_str(value: Any, field_name: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ContextValidationError(f"{field_name} must be a string or None")
    normalized = value.strip().lower()
    if not normalized:
        raise ContextValidationError(f"{field_name} cannot be empty or whitespace")
    return normalized


def _normalize_optional_float(value: Any, field_name: str) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ContextValidationError(f"{field_name} must be a non-negative number or None")
    num = float(value)
    if not math.isfinite(num) or num < 0.0:
        raise ContextValidationError(f"{field_name} must be a finite non-negative number")
    return num


def _validate_paired_unit(
    numeric_value: float | None,
    unit_value: str | None,
    value_field: str,
    unit_field: str,
    allowed_units: frozenset[str],
) -> None:
    if numeric_value is not None and unit_value is None:
        raise ContextValidationError(f"{unit_field} is required when {value_field} is provided")
    if numeric_value is None and unit_value is not None:
        raise ContextValidationError(f"{unit_field} cannot be set when {value_field} is None")
    if unit_value is not None and unit_value not in allowed_units:
        raise ContextValidationError(
            f"Unsupported {unit_field} '{unit_value}'; allowed: {sorted(allowed_units)}"
        )


@dataclass(frozen=True)
class BiologicalContext:
    """Immutable biological context specification for hypothesis evaluation and matching."""

    organism: str
    cell_type: str | None = None
    cell_state: str | None = None
    tissue: str | None = None
    stimulus: str | None = None
    timepoint: float | None = None
    timepoint_unit: str | None = None
    dose: float | None = None
    dose_unit: str | None = None
    measurement_level: MeasurementLevel | None = None
    control: str | None = None

    def __post_init__(self) -> None:
        norm_organism = _normalize_required_str(self.organism, "organism")
        norm_cell_type = _normalize_optional_str(self.cell_type, "cell_type")
        norm_cell_state = _normalize_optional_str(self.cell_state, "cell_state")
        norm_tissue = _normalize_optional_str(self.tissue, "tissue")
        norm_stimulus = _normalize_optional_str(self.stimulus, "stimulus")
        norm_control = _normalize_optional_str(self.control, "control")

        norm_timepoint = _normalize_optional_float(self.timepoint, "timepoint")
        norm_timepoint_unit = _normalize_optional_str(self.timepoint_unit, "timepoint_unit")
        norm_dose = _normalize_optional_float(self.dose, "dose")
        norm_dose_unit = _normalize_optional_str(self.dose_unit, "dose_unit")

        norm_level = _normalize_optional_str(self.measurement_level, "measurement_level")
        if norm_level is not None and norm_level not in ALLOWED_MEASUREMENT_LEVELS:
            raise ContextValidationError(
                f"Unsupported measurement_level '{norm_level}'; "
                f"allowed: {sorted(ALLOWED_MEASUREMENT_LEVELS)}"
            )

        _validate_paired_unit(
            norm_timepoint,
            norm_timepoint_unit,
            "timepoint",
            "timepoint_unit",
            ALLOWED_TIMEPOINT_UNITS,
        )
        _validate_paired_unit(
            norm_dose,
            norm_dose_unit,
            "dose",
            "dose_unit",
            ALLOWED_DOSE_UNITS,
        )

        object.__setattr__(self, "organism", norm_organism)
        object.__setattr__(self, "cell_type", norm_cell_type)
        object.__setattr__(self, "cell_state", norm_cell_state)
        object.__setattr__(self, "tissue", norm_tissue)
        object.__setattr__(self, "stimulus", norm_stimulus)
        object.__setattr__(self, "timepoint", norm_timepoint)
        object.__setattr__(self, "timepoint_unit", norm_timepoint_unit)
        object.__setattr__(self, "dose", norm_dose)
        object.__setattr__(self, "dose_unit", norm_dose_unit)
        object.__setattr__(self, "measurement_level", norm_level)
        object.__setattr__(self, "control", norm_control)

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any]) -> BiologicalContext:
        if not isinstance(data, Mapping):
            raise ContextValidationError("Context payload must be a mapping")
        allowed_keys = {f for f in cls.__dataclass_fields__}
        unknown_keys = set(data.keys()) - allowed_keys
        if unknown_keys:
            raise ContextValidationError(f"Unknown context fields: {sorted(unknown_keys)}")
        return cls(**dict(data))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def with_updates(self, **changes: Any) -> BiologicalContext:
        allowed_keys = {f for f in self.__dataclass_fields__}
        unknown_keys = set(changes.keys()) - allowed_keys
        if unknown_keys:
            raise ContextValidationError(f"Unknown context fields: {sorted(unknown_keys)}")
        return replace(self, **changes)
