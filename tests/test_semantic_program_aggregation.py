from __future__ import annotations

import pytest

from hypothesis_engine_v0_1.program_aggregation import (
    AggregatedProgramStatus,
    MarkerStatus,
    aggregate_program_markers,
)


def test_single_marker_up() -> None:
    result = aggregate_program_markers([MarkerStatus.UP])
    assert result.status == AggregatedProgramStatus.UP
    assert result.up_count == 1
    assert result.is_partial is False
    assert result.has_conflict is False


def test_two_markers_up() -> None:
    result = aggregate_program_markers([MarkerStatus.UP, MarkerStatus.UP])
    assert result.status == AggregatedProgramStatus.UP
    assert result.up_count == 2
    assert result.is_partial is False
    assert result.has_conflict is False


def test_one_up_one_down_mixed_direction() -> None:
    result = aggregate_program_markers([MarkerStatus.UP, MarkerStatus.DOWN])
    assert result.status == AggregatedProgramStatus.MIXED_DIRECTION
    assert result.up_count == 1
    assert result.down_count == 1
    assert result.has_conflict is True


def test_all_markers_not_measured() -> None:
    result = aggregate_program_markers(
        [MarkerStatus.NOT_MEASURED, MarkerStatus.NOT_MEASURED]
    )
    assert result.status == AggregatedProgramStatus.NOT_MEASURED
    assert result.not_measured_count == 2
    assert result.is_partial is False
    assert result.has_conflict is False


def test_mixed_statuses_with_unmeasured_and_opposing_signals() -> None:
    result = aggregate_program_markers(
        [MarkerStatus.UP, MarkerStatus.DOWN, MarkerStatus.NOT_MEASURED]
    )
    assert result.status == AggregatedProgramStatus.MIXED_DIRECTION
    assert result.is_partial is True
    assert result.has_conflict is True
    assert result.not_measured_count == 1


def test_conflicting_directions_explicit_marker() -> None:
    result = aggregate_program_markers([MarkerStatus.UP, MarkerStatus.CONFLICTING])
    assert result.status == AggregatedProgramStatus.CONFLICT
    assert result.has_conflict is True


def test_empty_markers_list() -> None:
    result = aggregate_program_markers([])
    assert result.status == AggregatedProgramStatus.NO_MARKERS
    assert result.total_markers == 0
    assert result.is_partial is False
    assert result.has_conflict is False


def test_partial_aggregation_when_subset_measured() -> None:
    result = aggregate_program_markers([MarkerStatus.UP, MarkerStatus.NOT_MEASURED])
    assert result.status == AggregatedProgramStatus.PARTIAL_UP
    assert result.is_partial is True
    assert result.has_conflict is False


def test_conflict_aggregation_with_partial_measurements() -> None:
    result = aggregate_program_markers(
        [MarkerStatus.CONFLICTING, MarkerStatus.NOT_MEASURED]
    )
    assert result.status == AggregatedProgramStatus.CONFLICT
    assert result.is_partial is True
    assert result.has_conflict is True


@pytest.mark.parametrize("bad_status", ["", "   "])
def test_blank_marker_status_raises_value_error(bad_status: str) -> None:
    with pytest.raises(ValueError, match="cannot be empty"):
        aggregate_program_markers([bad_status])
