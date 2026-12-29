import pytest

from immune_atlas.v132_slice_1 import Slice1Record
from immune_atlas.v132_slice_3 import evaluate_v132_slice_3_gate


def test_v132_slice_3_gate_is_deterministic() -> None:
    baseline = [
        Slice1Record(record_id="r1", axis="ifng", score=0.40, evidence_count=2),
        Slice1Record(record_id="r2", axis="il6", score=0.60, evidence_count=1),
    ]
    candidate = [
        Slice1Record(record_id="r2", axis="il6", score=0.80, evidence_count=2),
        Slice1Record(record_id="r1", axis="ifng", score=0.40, evidence_count=2),
    ]

    first = evaluate_v132_slice_3_gate(baseline, candidate, max_abs_delta=0.25)
    second = evaluate_v132_slice_3_gate(reversed(baseline), reversed(candidate), max_abs_delta=0.25)

    assert first == second
    assert first["slice"] == "v132_slice_3"
    assert first["overall_pass"] is True
    assert [g["axis"] for g in first["axis_gates"]] == ["ifng", "il6"]
    assert first["axis_gates"][1]["within_threshold"] is True
    assert len(first["payload_sha256"]) == 64

    failing = evaluate_v132_slice_3_gate(baseline, candidate, max_abs_delta=0.10)
    assert failing["overall_pass"] is False
    assert failing["axis_gates"][1]["within_threshold"] is False


def test_v132_slice_3_rejects_negative_threshold() -> None:
    with pytest.raises(ValueError):
        evaluate_v132_slice_3_gate([], [], max_abs_delta=-0.01)
