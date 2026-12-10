from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Any, Literal

from hypothesis_engine_v0_1.context_schema import (
    ALLOWED_MEASUREMENT_LEVELS,
    BiologicalContext,
    MeasurementLevel,
)

ValidationOutcome = Literal["valid", "partial", "invalid"]

_COMPARTMENT_TOKENS: dict[str, set[str]] = {
    "secreted": {"supernatant", "serum", "plasma", "extracellular", "media", "medium", "secreted"},
    "lysate": {"lysate", "whole_cell", "intracellular", "cytoplasm", "nuclear", "cell"},
}


@dataclass(frozen=True)
class MeasurementValidationResult:
    """Result of validating an observed readout and BiologicalContext for a measurement level."""

    measurement_level: MeasurementLevel
    outcome: ValidationOutcome
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return self.outcome != "invalid"


def _is_finite_number(value: Any) -> bool:
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(float(value))


def _has_token(text: str | None, allowed_tokens: set[str]) -> bool:
    if text is None:
        return False
    normalized = text.strip().lower()
    return normalized in allowed_tokens or any(tok in normalized for tok in allowed_tokens)


def _validate_numeric_readout(
    level: MeasurementLevel,
    value: Any,
    value_unit: str | None,
    errors: list[str],
) -> None:
    if not _is_finite_number(value):
        errors.append(f"{level}: readout value must be a finite number")
        return

    num = float(value)
    if level == "cell_proportion":
        unit_norm = (value_unit or "").strip().lower()
        if unit_norm in {"percent", "%"}:
            if num < 0.0 or num > 100.0:
                errors.append("cell_proportion percentage must be between 0 and 100")
        elif unit_norm in {"fraction", "proportion", "ratio", ""}:
            if num < 0.0 or num > 1.0:
                errors.append("cell_proportion fraction must be between 0.0 and 1.0")
        else:
            errors.append(f"cell_proportion: unsupported unit '{value_unit}'")
    elif level in {"total_protein", "secreted_protein"} and num < 0.0:
        errors.append(f"{level}: protein abundance cannot be negative")


def _validate_level_context(
    level: MeasurementLevel,
    context: BiologicalContext,
    supports_direct_claim: bool,
    errors: list[str],
    warnings: list[str],
) -> None:
    if level == "mrna":
        if not supports_direct_claim:
            warnings.append("mrna: transcript abundance alone does not prove protein or pathway activity")
        return

    if level == "total_protein":
        if _has_token(context.tissue, _COMPARTMENT_TOKENS["secreted"]):
            warnings.append("total_protein: secreted/extracellular compartment specified for whole-cell/lysate level")
        return

    if level == "secreted_protein":
        if _has_token(context.tissue, _COMPARTMENT_TOKENS["lysate"]) and not _has_token(
            context.tissue, _COMPARTMENT_TOKENS["secreted"]
        ):
            errors.append("secreted_protein: intracellular/lysate compartment conflicts with secreted readout")
        elif context.tissue is None:
            warnings.append("secreted_protein: extracellular/supernatant/serum compartment not specified")
        return

    if level == "pathway_activity":
        if not supports_direct_claim:
            warnings.append("pathway_activity: derived signature score lacks direct mechanistic assay confirmation")
        return

    if context.cell_type is None and context.tissue is None:
        warnings.append("cell_proportion: neither cell_type nor tissue specified for compositional fraction")


def validate_measurement_level(
    context: BiologicalContext,
    measurement_level: object,
    *,
    value: Any = None,
    value_unit: str | None = None,
    has_comparator_control: bool | None = None,
    supports_direct_claim: bool = True,
) -> MeasurementValidationResult:
    """Validate context, optional readout value/unit, and claim scope for a measurement level."""
    if not isinstance(measurement_level, str) or measurement_level.strip().lower() not in ALLOWED_MEASUREMENT_LEVELS:
        raise ValueError(
            f"Unsupported measurement_level '{measurement_level}'; "
            f"expected one of {sorted(ALLOWED_MEASUREMENT_LEVELS)}"
        )

    level: MeasurementLevel = measurement_level.strip().lower()  # type: ignore[assignment]
    errors: list[str] = []
    warnings: list[str] = []

    if context.measurement_level is not None and context.measurement_level != level:
        errors.append(
            f"context measurement_level '{context.measurement_level}' conflicts with target '{level}'"
        )

    effective_control = has_comparator_control if has_comparator_control is not None else (context.control is not None)
    if not effective_control:
        warnings.append(f"{level}: missing matched control or baseline comparator")

    if value is not None:
        _validate_numeric_readout(level, value, value_unit, errors)

    _validate_level_context(level, context, supports_direct_claim, errors, warnings)

    if errors:
        outcome: ValidationOutcome = "invalid"
    elif warnings:
        outcome = "partial"
    else:
        outcome = "valid"

    return MeasurementValidationResult(
        measurement_level=level,
        outcome=outcome,
        errors=errors,
        warnings=warnings,
    )
