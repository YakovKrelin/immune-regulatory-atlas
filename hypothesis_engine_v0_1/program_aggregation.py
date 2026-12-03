from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Iterable


class MarkerStatus(str, Enum):
    """Supported status values for individual biological markers."""

    UP = "UP"
    DOWN = "DOWN"
    NOT_MEASURED = "NOT_MEASURED"
    CONFLICTING = "CONFLICTING"
    AMBIGUOUS = "AMBIGUOUS"


class AggregatedProgramStatus(str, Enum):
    """Semantic aggregation outcomes for a biological program."""

    UP = "UP"
    DOWN = "DOWN"
    PARTIAL_UP = "PARTIAL_UP"
    PARTIAL_DOWN = "PARTIAL_DOWN"
    MIXED_DIRECTION = "MIXED_DIRECTION"
    CONFLICT = "CONFLICT"
    NOT_MEASURED = "NOT_MEASURED"
    NO_MARKERS = "NO_MARKERS"


@dataclass(frozen=True)
class ProgramAggregationResult:
    """Aggregated state and diagnostic counts across program markers."""

    status: AggregatedProgramStatus
    is_partial: bool
    has_conflict: bool
    up_count: int
    down_count: int
    not_measured_count: int
    total_markers: int


def _normalize_status(raw_status: MarkerStatus | str) -> str:
    if isinstance(raw_status, MarkerStatus):
        return raw_status.value
    normalized = str(raw_status).strip().upper()
    if not normalized:
        raise ValueError("Marker status cannot be empty")
    return normalized


def aggregate_program_markers(
    markers: Iterable[MarkerStatus | str],
) -> ProgramAggregationResult:
    """Aggregate marker statuses into a semantic biological program outcome."""
    marker_list = list(markers)
    total_markers = len(marker_list)

    if total_markers == 0:
        return ProgramAggregationResult(
            status=AggregatedProgramStatus.NO_MARKERS,
            is_partial=False,
            has_conflict=False,
            up_count=0,
            down_count=0,
            not_measured_count=0,
            total_markers=0,
        )

    normalized = [_normalize_status(item) for item in marker_list]
    up_count = sum(1 for item in normalized if item == MarkerStatus.UP.value)
    down_count = sum(1 for item in normalized if item == MarkerStatus.DOWN.value)
    not_measured_count = sum(
        1 for item in normalized if item == MarkerStatus.NOT_MEASURED.value
    )
    explicit_conflict_count = sum(
        1
        for item in normalized
        if item in {MarkerStatus.CONFLICTING.value, MarkerStatus.AMBIGUOUS.value}
    )

    has_conflict = explicit_conflict_count > 0 or (up_count > 0 and down_count > 0)
    is_partial = (not_measured_count > 0) and (
        (up_count + down_count + explicit_conflict_count) > 0
    )

    if explicit_conflict_count > 0:
        return ProgramAggregationResult(
            status=AggregatedProgramStatus.CONFLICT,
            is_partial=is_partial,
            has_conflict=True,
            up_count=up_count,
            down_count=down_count,
            not_measured_count=not_measured_count,
            total_markers=total_markers,
        )

    if up_count > 0 and down_count > 0:
        return ProgramAggregationResult(
            status=AggregatedProgramStatus.MIXED_DIRECTION,
            is_partial=is_partial,
            has_conflict=True,
            up_count=up_count,
            down_count=down_count,
            not_measured_count=not_measured_count,
            total_markers=total_markers,
        )

    if not_measured_count == total_markers:
        return ProgramAggregationResult(
            status=AggregatedProgramStatus.NOT_MEASURED,
            is_partial=False,
            has_conflict=False,
            up_count=0,
            down_count=0,
            not_measured_count=not_measured_count,
            total_markers=total_markers,
        )

    if up_count > 0 and down_count == 0:
        status = (
            AggregatedProgramStatus.PARTIAL_UP
            if is_partial
            else AggregatedProgramStatus.UP
        )
        return ProgramAggregationResult(
            status=status,
            is_partial=is_partial,
            has_conflict=False,
            up_count=up_count,
            down_count=0,
            not_measured_count=not_measured_count,
            total_markers=total_markers,
        )

    if down_count > 0 and up_count == 0:
        status = (
            AggregatedProgramStatus.PARTIAL_DOWN
            if is_partial
            else AggregatedProgramStatus.DOWN
        )
        return ProgramAggregationResult(
            status=status,
            is_partial=is_partial,
            has_conflict=False,
            up_count=0,
            down_count=down_count,
            not_measured_count=not_measured_count,
            total_markers=total_markers,
        )

    raise ValueError(f"Unsupported marker status combination: {normalized}")
