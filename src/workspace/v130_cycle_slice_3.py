from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json

from src.workspace.v130_cycle_slice import (
    BASELINE_RELEASE_TAG,
    PARITY_REPORT_SHA256,
)
from src.workspace.v130_cycle_slice_2 import build_v130_slice_2_report

@dataclass(frozen=True)
class V130Slice3Summary:
    cycle_id: str
    slice_id: str
    baseline_tag: str
    parity_sha256: str
    slice_1_digest: str
    reconciliation_digest: str
    reconciled_count: int
    parity_verified: bool
    summary_digest: str

def build_v130_slice_3_summary(
    slice_id: str,
    slice_1_records: list[dict[str, object]],
    delta_records: list[dict[str, object]],
    expected_parity_sha256: str = PARITY_REPORT_SHA256,
    cycle_id: str = "v130",
) -> V130Slice3Summary:
    if not isinstance(slice_id, str) or not slice_id.strip():
        raise ValueError("slice_id must be a non-empty string")
    report = build_v130_slice_2_report(
        slice_id="S2-RECONCILED",
        slice_1_records=slice_1_records,
        delta_records=delta_records,
        cycle_id=cycle_id,
    )
    parity_ok = (
        isinstance(expected_parity_sha256, str)
        and expected_parity_sha256.strip().lower() == PARITY_REPORT_SHA256
    )
    payload = {
        "cycle_id": cycle_id.strip(),
        "slice_id": slice_id.strip(),
        "baseline_tag": BASELINE_RELEASE_TAG,
        "parity_sha256": PARITY_REPORT_SHA256,
        "slice_1_digest": report.slice_1_digest,
        "reconciliation_digest": report.reconciliation_digest,
        "reconciled_count": report.reconciled_count,
        "parity_verified": parity_ok,
    }
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return V130Slice3Summary(
        cycle_id=cycle_id.strip(),
        slice_id=slice_id.strip(),
        baseline_tag=BASELINE_RELEASE_TAG,
        parity_sha256=PARITY_REPORT_SHA256,
        slice_1_digest=report.slice_1_digest,
        reconciliation_digest=report.reconciliation_digest,
        reconciled_count=report.reconciled_count,
        parity_verified=parity_ok,
        summary_digest=digest,
    )
