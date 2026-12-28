from __future__ import annotations

from src.workspace.v130_cycle_slice_3 import build_v130_slice_3_summary

def run_v130_slice_3_summary(
    slice_id: str,
    slice_1_records: list[dict[str, object]],
    delta_records: list[dict[str, object]],
    expected_parity_sha256: str = "b378d5d51eae745ef5c7a4cd8691cd7066ddbb26",
) -> dict[str, object]:
    summary = build_v130_slice_3_summary(
        slice_id=slice_id,
        slice_1_records=slice_1_records,
        delta_records=delta_records,
        expected_parity_sha256=expected_parity_sha256,
    )
    return {
        "status": "ok",
        "cycle_id": summary.cycle_id,
        "slice_id": summary.slice_id,
        "baseline_tag": summary.baseline_tag,
        "parity_sha256": summary.parity_sha256,
        "slice_1_digest": summary.slice_1_digest,
        "reconciliation_digest": summary.reconciliation_digest,
        "reconciled_count": summary.reconciled_count,
        "parity_verified": summary.parity_verified,
        "summary_digest": summary.summary_digest,
    }
