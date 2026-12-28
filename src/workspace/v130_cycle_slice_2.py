from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json

from src.workspace.v130_cycle_slice import (
    BASELINE_RELEASE_TAG,
    PARITY_REPORT_SHA256,
    build_v130_slice_manifest,
)

@dataclass(frozen=True)
class V130Slice2Report:
    cycle_id: str
    slice_id: str
    baseline_tag: str
    parity_sha256: str
    slice_1_digest: str
    reconciled_count: int
    reconciliation_digest: str

def build_v130_slice_2_report(
    slice_id: str,
    slice_1_records: list[dict[str, object]],
    delta_records: list[dict[str, object]],
    cycle_id: str = "v130",
) -> V130Slice2Report:
    if not isinstance(slice_id, str) or not slice_id.strip():
        raise ValueError("slice_id must be a non-empty string")
    if not isinstance(delta_records, list) or not all(isinstance(r, dict) for r in delta_records):
        raise ValueError("delta_records must be a list of objects")
    slice_1 = build_v130_slice_manifest(
        slice_id="S1-BASELINE",
        records=slice_1_records,
        cycle_id=cycle_id,
    )
    merged_by_id: dict[str, dict[str, object]] = {}
    for idx, rec in enumerate(slice_1_records + delta_records):
        norm = json.loads(json.dumps(rec, sort_keys=True, separators=(",", ":")))
        key = str(norm.get("id", f"idx:{idx}"))
        merged_by_id[key] = norm
    ordered_keys = sorted(merged_by_id.keys())
    reconciled = [merged_by_id[k] for k in ordered_keys]
    payload = {
        "cycle_id": cycle_id.strip(),
        "slice_id": slice_id.strip(),
        "baseline_tag": BASELINE_RELEASE_TAG,
        "parity_sha256": PARITY_REPORT_SHA256,
        "slice_1_digest": slice_1.slice_digest,
        "reconciled": reconciled,
    }
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return V130Slice2Report(
        cycle_id=cycle_id.strip(),
        slice_id=slice_id.strip(),
        baseline_tag=BASELINE_RELEASE_TAG,
        parity_sha256=PARITY_REPORT_SHA256,
        slice_1_digest=slice_1.slice_digest,
        reconciled_count=len(reconciled),
        reconciliation_digest=digest,
    )
