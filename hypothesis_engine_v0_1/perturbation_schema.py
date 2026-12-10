from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import math
from typing import Any, Sequence


class PerturbationType(str, Enum):
    """Canonical experimental perturbation modalities."""

    KNOCKDOWN = "knockdown"
    KNOCKOUT = "knockout"
    CRISPR = "crispr"
    BLOCKING_ANTIBODY = "blocking_antibody"
    INHIBITOR = "inhibitor"
    ACTIVATION = "activation"


_PERTURBATION_ALIASES: dict[str, PerturbationType] = {
    "knockdown": PerturbationType.KNOCKDOWN,
    "kd": PerturbationType.KNOCKDOWN,
    "sirna": PerturbationType.KNOCKDOWN,
    "si_rna": PerturbationType.KNOCKDOWN,
    "shrna": PerturbationType.KNOCKDOWN,
    "sh_rna": PerturbationType.KNOCKDOWN,
    "aso": PerturbationType.KNOCKDOWN,
    "knockout": PerturbationType.KNOCKOUT,
    "ko": PerturbationType.KNOCKOUT,
    "gene_ko": PerturbationType.KNOCKOUT,
    "null_mutant": PerturbationType.KNOCKOUT,
    "crispr": PerturbationType.CRISPR,
    "crispr_cas9": PerturbationType.CRISPR,
    "crispri": PerturbationType.CRISPR,
    "crispra": PerturbationType.CRISPR,
    "base_editing": PerturbationType.CRISPR,
    "prime_editing": PerturbationType.CRISPR,
    "blocking_antibody": PerturbationType.BLOCKING_ANTIBODY,
    "blocking antibody": PerturbationType.BLOCKING_ANTIBODY,
    "neutralizing_antibody": PerturbationType.BLOCKING_ANTIBODY,
    "neutralizing antibody": PerturbationType.BLOCKING_ANTIBODY,
    "antagonist_ab": PerturbationType.BLOCKING_ANTIBODY,
    "mab_block": PerturbationType.BLOCKING_ANTIBODY,
    "inhibitor": PerturbationType.INHIBITOR,
    "small_molecule_inhibitor": PerturbationType.INHIBITOR,
    "chemical_inhibitor": PerturbationType.INHIBITOR,
    "antagonist": PerturbationType.INHIBITOR,
    "activation": PerturbationType.ACTIVATION,
    "agonist": PerturbationType.ACTIVATION,
    "overexpression": PerturbationType.ACTIVATION,
    "gain_of_function": PerturbationType.ACTIVATION,
    "gof": PerturbationType.ACTIVATION,
    "stimulation": PerturbationType.ACTIVATION,
}


@dataclass(frozen=True)
class TimeCourseSpec:
    """Temporal sampling specification for an experiment."""

    timepoints: tuple[float, ...] = ()
    unit: str | None = None

    @property
    def is_time_course(self) -> bool:
        """Return True when more than one timepoint is sampled."""
        return len(self.timepoints) > 1


@dataclass(frozen=True)
class ReplicationSpec:
    """Experimental replication counts."""

    biological_replicates: int = 0
    technical_replicates: int = 0
    independent_runs: int = 1


@dataclass(frozen=True)
class PerturbationSpec:
    """Structured specification of a perturbation or observation-only state."""

    perturbation_type: PerturbationType | None
    target: str | None = None
    agent: str | None = None
    time_course: TimeCourseSpec = field(default_factory=TimeCourseSpec)
    replication: ReplicationSpec = field(default_factory=ReplicationSpec)
    has_perturbation: bool = True


@dataclass(frozen=True)
class PerturbationValidationResult:
    """Outcome of validating a PerturbationSpec."""

    is_valid: bool
    spec: PerturbationSpec | None
    errors: tuple[str, ...] = field(default_factory=tuple)
    warnings: tuple[str, ...] = field(default_factory=tuple)


def normalize_perturbation_type(raw_type: Any) -> PerturbationType | None:
    """Normalize raw perturbation type strings or enum instances to PerturbationType."""
    if isinstance(raw_type, PerturbationType):
        return raw_type

    if isinstance(raw_type, bool) or not isinstance(raw_type, str):
        return None

    cleaned = " ".join(raw_type.strip().lower().replace("-", "_").split())
    if not cleaned:
        return None

    if cleaned in _PERTURBATION_ALIASES:
        return _PERTURBATION_ALIASES[cleaned]

    underscored = cleaned.replace(" ", "_")
    return _PERTURBATION_ALIASES.get(underscored)


def _is_strict_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _validate_time_course(
    time_course: Any,
    errors: list[str],
    warnings: list[str],
) -> TimeCourseSpec | None:
    if not isinstance(time_course, TimeCourseSpec):
        errors.append(
            f"time_course must be a TimeCourseSpec instance, got {type(time_course).__name__}"
        )
        return None

    raw_points = time_course.timepoints
    if not isinstance(raw_points, Sequence) or isinstance(raw_points, (str, bytes)):
        errors.append("time_course.timepoints must be a sequence of numbers")
        return None

    parsed_points: list[float] = []
    points_valid = True
    for pt in raw_points:
        if isinstance(pt, bool) or not isinstance(pt, (int, float)):
            errors.append(f"Timepoint must be numeric, got {type(pt).__name__}")
            points_valid = False
            continue
        num_pt = float(pt)
        if not math.isfinite(num_pt) or num_pt < 0.0:
            errors.append(f"Timepoint must be finite and non-negative, got {pt!r}")
            points_valid = False
            continue
        parsed_points.append(num_pt)

    if points_valid:
        for idx in range(1, len(parsed_points)):
            if parsed_points[idx] <= parsed_points[idx - 1]:
                errors.append(
                    "time_course.timepoints must be strictly increasing"
                )
                points_valid = False
                break

    unit_valid = True
    normalized_unit: str | None = None
    if time_course.unit is not None:
        if not isinstance(time_course.unit, str) or not time_course.unit.strip():
            errors.append("time_course.unit must be a non-empty string when provided")
            unit_valid = False
        else:
            normalized_unit = time_course.unit.strip()

    if parsed_points and normalized_unit is None and unit_valid:
        errors.append("time_course.unit is required when timepoints are provided")
        unit_valid = False

    if not points_valid or not unit_valid:
        return None

    cleaned_points = tuple(parsed_points)
    if len(cleaned_points) == 1:
        warnings.append("Single timepoint provided; longitudinal time course is absent")

    return TimeCourseSpec(timepoints=cleaned_points, unit=normalized_unit)


def _validate_replication(
    replication: Any,
    errors: list[str],
    warnings: list[str],
    *,
    require_perturbation_replicates: bool,
) -> ReplicationSpec | None:
    if not isinstance(replication, ReplicationSpec):
        errors.append(
            f"replication must be a ReplicationSpec instance, got {type(replication).__name__}"
        )
        return None

    bio = replication.biological_replicates
    tech = replication.technical_replicates
    runs = replication.independent_runs

    valid = True
    for name, val in (
        ("biological_replicates", bio),
        ("technical_replicates", tech),
    ):
        if not _is_strict_int(val) or val < 0:
            errors.append(f"replication.{name} must be a non-negative integer, got {val!r}")
            valid = False

    if not _is_strict_int(runs) or runs < 1:
        errors.append(f"replication.independent_runs must be an integer >= 1, got {runs!r}")
        valid = False

    if not valid:
        return None

    if require_perturbation_replicates and bio < 2:
        warnings.append(
            f"Low biological replicate count ({bio}) for perturbation analysis"
        )

    return ReplicationSpec(
        biological_replicates=bio,
        technical_replicates=tech,
        independent_runs=runs,
    )


def validate_perturbation(spec: Any) -> PerturbationValidationResult:
    """Validate a PerturbationSpec and return a structured validation outcome."""
    if not isinstance(spec, PerturbationSpec):
        return PerturbationValidationResult(
            is_valid=False,
            spec=None,
            errors=(f"Expected PerturbationSpec, got {type(spec).__name__}",),
            warnings=(),
        )

    if isinstance(spec.has_perturbation, bool) is False:
        return PerturbationValidationResult(
            is_valid=False,
            spec=None,
            errors=("has_perturbation must be a boolean",),
            warnings=(),
        )

    errors: list[str] = []
    warnings: list[str] = []

    tc_clean = _validate_time_course(spec.time_course, errors, warnings)
    rep_clean = _validate_replication(
        spec.replication,
        errors,
        warnings,
        require_perturbation_replicates=spec.has_perturbation,
    )

    if not spec.has_perturbation:
        if spec.perturbation_type is not None:
            errors.append("perturbation_type must be None when has_perturbation is False")
        if spec.target is not None and spec.target.strip():
            warnings.append("target is ignored when has_perturbation is False")

        if errors or tc_clean is None or rep_clean is None:
            return PerturbationValidationResult(
                is_valid=False,
                spec=None,
                errors=tuple(errors),
                warnings=tuple(warnings),
            )

        clean_obs = PerturbationSpec(
            perturbation_type=None,
            target=None,
            agent=None,
            time_course=tc_clean,
            replication=rep_clean,
            has_perturbation=False,
        )
        return PerturbationValidationResult(
            is_valid=True,
            spec=clean_obs,
            errors=(),
            warnings=tuple(warnings),
        )

    ptype = normalize_perturbation_type(spec.perturbation_type)
    if ptype is None:
        errors.append(
            f"Unsupported or invalid perturbation_type: {spec.perturbation_type!r}"
        )

    clean_target: str | None = None
    if not isinstance(spec.target, str) or not spec.target.strip():
        errors.append("target must be a non-empty string when has_perturbation is True")
    else:
        clean_target = spec.target.strip()

    clean_agent: str | None = None
    if spec.agent is not None:
        if not isinstance(spec.agent, str) or not spec.agent.strip():
            errors.append("agent must be a non-empty string when provided")
        else:
            clean_agent = spec.agent.strip()

    if errors or ptype is None or clean_target is None or tc_clean is None or rep_clean is None:
        return PerturbationValidationResult(
            is_valid=False,
            spec=None,
            errors=tuple(errors),
            warnings=tuple(warnings),
        )

    clean_spec = PerturbationSpec(
        perturbation_type=ptype,
        target=clean_target,
        agent=clean_agent,
        time_course=tc_clean,
        replication=rep_clean,
        has_perturbation=True,
    )
    return PerturbationValidationResult(
        is_valid=True,
        spec=clean_spec,
        errors=(),
        warnings=tuple(warnings),
    )