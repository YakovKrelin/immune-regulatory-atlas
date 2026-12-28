from __future__ import annotations

from src.workspace.v130_cycle_slice import build_v130_slice_manifest

def run_v130_slice_scaffold(
    slice_id: str,
    records: list[dict[str, object]],
) -> dict[str, object]:
    manifest = build_v130_slice_manifest(slice_id=slice_id, records=records)
    return {
        "status": "ok",
        "cycle_id": manifest.cycle_id,
        "slice_id": manifest.slice_id,
        "baseline_tag": manifest.baseline_tag,
        "parity_sha256": manifest.parity_sha256,
        "record_count": manifest.record_count,
        "slice_digest": manifest.slice_digest,
    }
