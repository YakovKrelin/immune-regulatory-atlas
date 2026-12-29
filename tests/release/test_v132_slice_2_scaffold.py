from immune_atlas.v132_slice_1 import Slice1Record
from immune_atlas.v132_slice_2 import compare_v132_slice_2


def test_v132_slice_2_comparison_is_deterministic() -> None:
    baseline = [
        Slice1Record(record_id="r1", axis="ifng", score=0.40, evidence_count=2),
        Slice1Record(record_id="r2", axis="il6", score=0.60, evidence_count=1),
    ]
    candidate = [
        Slice1Record(record_id="r2", axis="il6", score=0.80, evidence_count=2),
        Slice1Record(record_id="r1", axis="ifng", score=0.40, evidence_count=2),
    ]
    first = compare_v132_slice_2(baseline, candidate)
    second = compare_v132_slice_2(reversed(baseline), reversed(candidate))

    assert first == second
    assert first["slice"] == "v132_slice_2"
    assert [d["axis"] for d in first["axis_deltas"]] == ["ifng", "il6"]
    assert first["axis_deltas"][0]["delta_mean_score"] == 0.0
    assert first["axis_deltas"][1]["delta_mean_score"] == 0.2
    assert len(first["payload_sha256"]) == 64
