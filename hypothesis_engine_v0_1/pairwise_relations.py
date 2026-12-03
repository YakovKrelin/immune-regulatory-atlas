from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Mapping


class PairwiseRelationType(str, Enum):
    """Canonical pairwise relation types between two hypotheses."""

    NON_EXCLUSIVE_NOT_SEPARABLE = "NON_EXCLUSIVE_NOT_SEPARABLE"
    MUTUALLY_EXCLUSIVE = "MUTUALLY_EXCLUSIVE"
    COMPLEMENTARY = "COMPLEMENTARY"
    INDEPENDENT = "INDEPENDENT"
    UNDERDETERMINED = "UNDERDETERMINED"


@dataclass(frozen=True)
class PairwiseRelationResult:
    """Result of evaluating the relation between two hypotheses given programs."""

    hypothesis_a: str
    hypothesis_b: str
    relation: PairwiseRelationType
    shared_programs: tuple[str, ...]
    conflicting_programs: tuple[str, ...]
    reason: str


def _extract_hypothesis_id(hypothesis: Any) -> str:
    if isinstance(hypothesis, str):
        value = hypothesis.strip()
        if not value:
            raise ValueError("Hypothesis identifier must be non-empty")
        return value
    if isinstance(hypothesis, Mapping):
        for key in ("hypothesis_id", "id", "name"):
            raw = hypothesis.get(key)
            if isinstance(raw, str) and raw.strip():
                return raw.strip()
    for attr in ("hypothesis_id", "id", "name"):
        raw = getattr(hypothesis, attr, None)
        if isinstance(raw, str) and raw.strip():
            return raw.strip()
    raise ValueError(f"Unable to extract hypothesis identifier from: {hypothesis!r}")


def _extract_program_state(program_entry: Any) -> tuple[str | None, tuple[str, ...]]:
    """Return (direction, hypotheses_list) from a program mapping or object."""
    if isinstance(program_entry, Mapping):
        direction_raw = program_entry.get("direction") or program_entry.get("status")
        direction = str(direction_raw).strip().upper() if direction_raw is not None else None
        hyps_raw = program_entry.get("hypotheses") or program_entry.get("associated_hypotheses") or ()
        hyps = tuple(str(h).strip() for h in hyps_raw if str(h).strip())
        return direction, hyps

    direction_raw = getattr(program_entry, "direction", None) or getattr(program_entry, "status", None)
    direction = str(direction_raw).strip().upper() if direction_raw is not None else None
    hyps_raw = (
        getattr(program_entry, "hypotheses", None)
        or getattr(program_entry, "associated_hypotheses", None)
        or ()
    )
    hyps = tuple(str(h).strip() for h in hyps_raw if str(h).strip())
    return direction, hyps


def evaluate_pairwise_relation(
    h1: Any,
    h2: Any,
    programs: Mapping[str, Any],
) -> PairwiseRelationResult:
    """Evaluate the pairwise relation between two hypotheses across programs.

    Centralizes NON_EXCLUSIVE_NOT_SEPARABLE detection in a single canonical function.
    """
    id_a = _extract_hypothesis_id(h1)
    id_b = _extract_hypothesis_id(h2)

    if id_a == id_b:
        raise ValueError("Cannot evaluate pairwise relation between identical hypotheses")

    shared_programs: list[str] = []
    conflicting_programs: list[str] = []
    directions_by_prog: dict[str, str | None] = {}

    for prog_name, prog_data in sorted(programs.items()):
        direction, associated_hyps = _extract_program_state(prog_data)
        if id_a in associated_hyps and id_b in associated_hyps:
            shared_programs.append(str(prog_name))
            directions_by_prog[str(prog_name)] = direction
            if direction in {"CONFLICT", "CONFLICTING", "OPPOSING"}:
                conflicting_programs.append(str(prog_name))

    shared_tuple = tuple(shared_programs)
    conflicting_tuple = tuple(conflicting_programs)

    if conflicting_tuple:
        return PairwiseRelationResult(
            hypothesis_a=id_a,
            hypothesis_b=id_b,
            relation=PairwiseRelationType.MUTUALLY_EXCLUSIVE,
            shared_programs=shared_tuple,
            conflicting_programs=conflicting_tuple,
            reason="Conflicting program direction across shared hypotheses",
        )

    if shared_tuple:
        return PairwiseRelationResult(
            hypothesis_a=id_a,
            hypothesis_b=id_b,
            relation=PairwiseRelationType.NON_EXCLUSIVE_NOT_SEPARABLE,
            shared_programs=shared_tuple,
            conflicting_programs=(),
            reason="Hypotheses share active programs and are not separable by current programs",
        )

    if not programs:
        return PairwiseRelationResult(
            hypothesis_a=id_a,
            hypothesis_b=id_b,
            relation=PairwiseRelationType.UNDERDETERMINED,
            shared_programs=(),
            conflicting_programs=(),
            reason="No programs provided to separate or relate hypotheses",
        )

    return PairwiseRelationResult(
        hypothesis_a=id_a,
        hypothesis_b=id_b,
        relation=PairwiseRelationType.INDEPENDENT,
        shared_programs=(),
        conflicting_programs=(),
        reason="Hypotheses map to disjoint programs without shared non-separable evidence",
    )
