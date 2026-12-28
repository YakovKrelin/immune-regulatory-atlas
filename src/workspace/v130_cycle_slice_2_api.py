from __future__ import annotations

from src.workspace.v130_cycle_slice_2 import build_v130_slice_2_report

def run_v130_slice_2_reconciliation(
    slice_id: str,
    slice_1_records: list[dict[str, object]],
    delta_records: list[dict[str, object]],
) -> dict[str, object]:
    report = build_v130_slice_2_report(
        slice_id=slice_id,
        slice_1_records=slice_1_records,
        delta_records=delta_records,
    )
    return {
        "status": "ok",
        "cycle_id": report.cycle_id,
        "slice_id": report.slice_id,
        "baseline_tag": report.baseline_tag,
        "parity_sha256": report.parity_sha256,
        "slice_1_digest": report.slice_1_digest,
        "reconciled_count": report.reconciled_count,
        "reconciliation_digest": report.reconciliation_digest,
    }
