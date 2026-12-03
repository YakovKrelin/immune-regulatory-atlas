from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Iterable


class PerturbationType(str, Enum):
    """Supported biological perturbation modalities."""

    KNOCKOUT = "knockout"
    KNOCKDOWN = "knockdown"
    OVEREXPRESSION = "overexpression"
    CYTOKINE_STIMULATION = "cytokine_stimulation"
    SMALL_MOLECULE_INHIBITION = "small_molecule_inhibition"
    HYPOXIA_EXPOSURE = "hypoxia_exposure"


class ExpectedEffectDirection(str, Enum):
    """Expected directional response of a target program or marker under perturbation."""

    INCREASE = "increase"
    DECREASE = "decrease"
    NO_CHANGE = "no_change"
    CONTEXT_DEPENDENT = "context_dependent"


@dataclass(frozen=True)
class PerturbationSpec:
    """Specification of an experimental or in silico biological perturbation."""

    perturbation_id: str
    target_entity: str
    perturbation_type: PerturbationType
    expected_direction: ExpectedEffectDirection
    context: dict[str, Any] = field(default_factory=dict)
    dosage_or_duration: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.perturbation_id.strip():
            raise ValueError("perturbation_id must be non-empty")
        if not self.target_entity.strip():
            raise ValueError("target_entity must be non-empty")


@dataclass(frozen=True)
class PerturbationEvaluation:
    """Comparison between expected perturbation response and observed outcome."""

    perturbation_id: str
    hypothesis_id: str
    observed_direction: ExpectedEffectDirection
    matches_expectation: bool
    is_conclusive: bool
    notes: str = ""


@dataclass
class PerturbationLayer:
    """Registry and evaluator for perturbation specifications and hypothesis tests."""

    perturbations: dict[str, PerturbationSpec] = field(default_factory=dict)
    evaluations: list[PerturbationEvaluation] = field(default_factory=list)

    def register_perturbation(self, spec: PerturbationSpec) -> None:
        if spec.perturbation_id in self.perturbations:
            raise ValueError(f"Duplicate perturbation_id: {spec.perturbation_id}")
        self.perturbations[spec.perturbation_id] = spec

    def register_many(self, specs: Iterable[PerturbationSpec]) -> None:
        for spec in specs:
            self.register_perturbation(spec)

    def get_perturbation(self, perturbation_id: str) -> PerturbationSpec | None:
        return self.perturbations.get(perturbation_id)

    def evaluate_hypothesis(
        self,
        perturbation_id: str,
        hypothesis_id: str,
        observed_direction: ExpectedEffectDirection,
        *,
        notes: str = "",
    ) -> PerturbationEvaluation:
        spec = self.perturbations.get(perturbation_id)
        if spec is None:
            raise KeyError(f"Unknown perturbation_id: {perturbation_id}")
        if not hypothesis_id.strip():
            raise ValueError("hypothesis_id must be non-empty")

        conclusive = (
            spec.expected_direction != ExpectedEffectDirection.CONTEXT_DEPENDENT
            and observed_direction != ExpectedEffectDirection.CONTEXT_DEPENDENT
        )
        matched = conclusive and (spec.expected_direction == observed_direction)

        evaluation = PerturbationEvaluation(
            perturbation_id=perturbation_id,
            hypothesis_id=hypothesis_id,
            observed_direction=observed_direction,
            matches_expectation=matched,
            is_conclusive=conclusive,
            notes=notes,
        )
        self.evaluations.append(evaluation)
        return evaluation

    def evaluations_for_hypothesis(self, hypothesis_id: str) -> list[PerturbationEvaluation]:
        return [ev for ev in self.evaluations if ev.hypothesis_id == hypothesis_id]
