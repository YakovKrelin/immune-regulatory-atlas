from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import math
from typing import Any, Sequence


class UncertaintyCategory(str, Enum):
    """Top-level uncertainty categories."""

    ALEATORIC = "aleatoric"
    EPISTEMIC = "epistemic"


class UncertaintySource(str, Enum):
    """Canonical uncertainty drivers across aleatoric and epistemic dimensions."""

    BIOLOGICAL_VARIABILITY = "biological_variability"
    ASSAY_NOISE = "assay_noise"
    REPLICATE_DISPERSION = "replicate_dispersion"
    TECHNICAL_VARIANCE = "technical_variance"

    MISSING_PERTURBATION = "missing_perturbation"
    INSUFFICIENT_REPLICATES = "insufficient_replicates"
    SINGLE_TIMEPOINT_ONLY = "single_timepoint_only"
    INDIRECT_MEASUREMENT_LEVEL = "indirect_measurement_level"
    INCOMPLETE_PATHWAY_COVERAGE = "incomplete_pathway_coverage"


_SOURCE_ALIASES: dict[str, UncertaintySource] = {
    "biological_variability": UncertaintySource.BIOLOGICAL_VARIABILITY,
    "bio_variability": UncertaintySource.BIOLOGICAL_VARIABILITY,
    "assay_noise": UncertaintySource.ASSAY_NOISE,
    "measurement_noise": UncertaintySource.ASSAY_NOISE,
    "replicate_dispersion": UncertaintySource.REPLICATE_DISPERSION,
    "replicate_spread": UncertaintySource.REPLICATE_DISPERSION,
    "technical_variance": UncertaintySource.TECHNICAL_VARIANCE,
    "missing_perturbation": UncertaintySource.MISSING_PERTURBATION,
    "no_perturbation": UncertaintySource.MISSING_PERTURBATION,
    "insufficient_replicates": UncertaintySource.INSUFFICIENT_REPLICATES,
    "low_replicates": UncertaintySource.INSUFFICIENT_REPLICATES,
    "single_timepoint_only": UncertaintySource.SINGLE_TIMEPOINT_ONLY,
    "single_timepoint": UncertaintySource.SINGLE_TIMEPOINT_ONLY,
    "indirect_measurement_level": UncertaintySource.INDIRECT_MEASUREMENT_LEVEL,
    "indirect_measurement": UncertaintySource.INDIRECT_MEASUREMENT_LEVEL,
    "incomplete_pathway_coverage": UncertaintySource.INCOMPLETE_PATHWAY_COVERAGE,
    "pathway_gap": UncertaintySource.INCOMPLETE_PATHWAY_COVERAGE,
}

_ALEATORIC_SOURCES: frozenset[UncertaintySource] = frozenset(
    {
        UncertaintySource.BIOLOGICAL_VARIABILITY,
        UncertaintySource.ASSAY_NOISE,
        UncertaintySource.REPLICATE_DISPERSION,
        UncertaintySource.TECHNICAL_VARIANCE,
    }
)

_EPISTEMIC_SOURCES: frozenset[UncertaintySource] = frozenset(
    {
        UncertaintySource.MISSING_PERTURBATION,
        UncertaintySource.INSUFFICIENT_REPLICATES,
        UncertaintySource.SINGLE_TIMEPOINT_ONLY,
        UncertaintySource.INDIRECT_MEASUREMENT_LEVEL,
        UncertaintySource.INCOMPLETE_PATHWAY_COVERAGE,
    }
)


@dataclass(frozen=True)
class AleatoricUncertaintySpec:
    """Irreducible stochastic/noise uncertainty component."""

    score: float = 0.0
    replicate_cv: float | None = None
    sources: tuple[Any, ...] = ()
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class EpistemicUncertaintySpec:
    """Reducible knowledge/data/model-coverage uncertainty component."""

    score: float = 0.0
    missing_evidence_factors: tuple[str, ...] = ()
    sources: tuple[Any, ...] = ()
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class UncertaintyProfile:
    """Combined structured representation of aleatoric and epistemic uncertainty."""

    aleatoric: AleatoricUncertaintySpec = field(default_factory=AleatoricUncertaintySpec)
    epistemic: EpistemicUncertaintySpec = field(default_factory=EpistemicUncertaintySpec)


@dataclass(frozen=True)
class UncertaintyValidationResult:
    """Result of validating an UncertaintyProfile."""

    is_valid: bool
    profile: UncertaintyProfile | None
    errors: tuple[str, ...] = field(default_factory=tuple)
    warnings: tuple[str, ...] = field(default_factory=tuple)


def normalize_uncertainty_source(raw_source: Any) -> UncertaintySource | None:
    """Normalize an uncertainty source enum or alias string to UncertaintySource."""
    if isinstance(raw_source, UncertaintySource):
        return raw_source

    if isinstance(raw_source, bool) or not isinstance(raw_source, str):
        return None

    cleaned = " ".join(raw_source.strip().lower().replace("-", "_").split()).replace(" ", "_")
    if not cleaned:
        return None

    return _SOURCE_ALIASES.get(cleaned)


def get_source_category(source: UncertaintySource) -> UncertaintyCategory:
    """Return the canonical UncertaintyCategory for a validated UncertaintySource."""
    if source in _ALEATORIC_SOURCES:
        return UncertaintyCategory.ALEATORIC
    return UncertaintyCategory.EPISTEMIC


def _validate_unit_score(score: Any, field_name: str, errors: list[str]) -> float | None:
    if isinstance(score, bool) or not isinstance(score, (int, float)):
        errors.append(f"{field_name} must be numeric, got {type(score).__name__}")
        return None

    num = float(score)
    if not math.isfinite(num) or num < 0.0 or num > 1.0:
        errors.append(f"{field_name} must be finite and in [0.0, 1.0], got {score!r}")
        return None

    return num


def _validate_string_tuple(
    raw_items: Any,
    field_name: str,
    errors: list[str],
) -> tuple[str, ...] | None:
    if not isinstance(raw_items, Sequence) or isinstance(raw_items, (str, bytes)):
        errors.append(f"{field_name} must be a sequence of strings")
        return None

    cleaned: list[str] = []
    valid = True
    for item in raw_items:
        if not isinstance(item, str) or not item.strip():
            errors.append(f"Each entry in {field_name} must be a non-empty string, got {item!r}")
            valid = False
            continue
        cleaned.append(item.strip())

    return tuple(cleaned) if valid else None


def _validate_sources(
    raw_sources: Any,
    expected_category: UncertaintyCategory,
    field_name: str,
    errors: list[str],
) -> tuple[UncertaintySource, ...] | None:
    if not isinstance(raw_sources, Sequence) or isinstance(raw_sources, (str, bytes)):
        errors.append(f"{field_name} must be a sequence of uncertainty sources")
        return None

    normalized: list[UncertaintySource] = []
    valid = True
    for raw_src in raw_sources:
        src = normalize_uncertainty_source(raw_src)
        if src is None:
            errors.append(f"Unsupported uncertainty source in {field_name}: {raw_src!r}")
            valid = False
            continue
        actual_cat = get_source_category(src)
        if actual_cat is not expected_category:
            errors.append(
                f"Source {src.value!r} belongs to {actual_cat.value}, not {expected_category.value}"
            )
            valid = False
            continue
        if src not in normalized:
            normalized.append(src)

    return tuple(normalized) if valid else None


def _validate_aleatoric(
    aleatoric: Any,
    errors: list[str],
    warnings: list[str],
) -> AleatoricUncertaintySpec | None:
    if not isinstance(aleatoric, AleatoricUncertaintySpec):
        errors.append(
            f"aleatoric must be an AleatoricUncertaintySpec instance, got {type(aleatoric).__name__}"
        )
        return None

    score = _validate_unit_score(aleatoric.score, "aleatoric.score", errors)

    cv_clean: float | None = None
    cv_valid = True
    if aleatoric.replicate_cv is not None:
        if isinstance(aleatoric.replicate_cv, bool) or not isinstance(
            aleatoric.replicate_cv, (int, float)
        ):
            errors.append(
                f"aleatoric.replicate_cv must be numeric or None, got {type(aleatoric.replicate_cv).__name__}"
            )
            cv_valid = False
        else:
            cv_num = float(aleatoric.replicate_cv)
            if not math.isfinite(cv_num) or cv_num < 0.0:
                errors.append(
                    f"aleatoric.replicate_cv must be finite and non-negative, got {aleatoric.replicate_cv!r}"
                )
                cv_valid = False
            else:
                cv_clean = cv_num

    sources_clean = _validate_sources(
        aleatoric.sources,
        UncertaintyCategory.ALEATORIC,
        "aleatoric.sources",
        errors,
    )
    notes_clean = _validate_string_tuple(aleatoric.notes, "aleatoric.notes", errors)

    if score is None or not cv_valid or sources_clean is None or notes_clean is None:
        return None

    if score >= 0.7:
        warnings.append("High aleatoric uncertainty (>= 0.70); replicate noise is substantial")

    return AleatoricUncertaintySpec(
        score=score,
        replicate_cv=cv_clean,
        sources=sources_clean,
        notes=notes_clean,
    )


def _validate_epistemic(
    epistemic: Any,
    errors: list[str],
    warnings: list[str],
) -> EpistemicUncertaintySpec | None:
    if not isinstance(epistemic, EpistemicUncertaintySpec):
        errors.append(
            f"epistemic must be an EpistemicUncertaintySpec instance, got {type(epistemic).__name__}"
        )
        return None

    score = _validate_unit_score(epistemic.score, "epistemic.score", errors)
    factors_clean = _validate_string_tuple(
        epistemic.missing_evidence_factors,
        "epistemic.missing_evidence_factors",
        errors,
    )
    sources_clean = _validate_sources(
        epistemic.sources,
        UncertaintyCategory.EPISTEMIC,
        "epistemic.sources",
        errors,
    )
    notes_clean = _validate_string_tuple(epistemic.notes, "epistemic.notes", errors)

    if score is None or factors_clean is None or sources_clean is None or notes_clean is None:
        return None

    if score >= 0.7:
        warnings.append("High epistemic uncertainty (>= 0.70); evidence or pathway coverage is limited")

    return EpistemicUncertaintySpec(
        score=score,
        missing_evidence_factors=factors_clean,
        sources=sources_clean,
        notes=notes_clean,
    )


def validate_uncertainty_profile(profile: Any) -> UncertaintyValidationResult:
    """Validate an UncertaintyProfile and return a structured result."""
    if not isinstance(profile, UncertaintyProfile):
        return UncertaintyValidationResult(
            is_valid=False,
            profile=None,
            errors=(f"Expected UncertaintyProfile, got {type(profile).__name__}",),
            warnings=(),
        )

    errors: list[str] = []
    warnings: list[str] = []

    alea_clean = _validate_aleatoric(profile.aleatoric, errors, warnings)
    epis_clean = _validate_epistemic(profile.epistemic, errors, warnings)

    if errors or alea_clean is None or epis_clean is None:
        return UncertaintyValidationResult(
            is_valid=False,
            profile=None,
            errors=tuple(errors),
            warnings=tuple(warnings),
        )

    return UncertaintyValidationResult(
        is_valid=True,
        profile=UncertaintyProfile(aleatoric=alea_clean, epistemic=epis_clean),
        errors=(),
        warnings=tuple(warnings),
    )