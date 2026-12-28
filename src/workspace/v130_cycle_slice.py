from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json

BASELINE_RELEASE_TAG = "v129-phase3-closeout-46af054"
PARITY_REPORT_SHA256 = "b378d5d51eae745ef5c7a4cd8691cd7066ddbb26"

@dataclass(frozen=True)
class V130SliceManifest:
    cycle_id: str
    slice_id: str
    baseline_tag: str
    parity_sha256: str
    record_count: int
    slice_digest: str

def build_v130_slice_manifest(
    slice_id: str,
    records: list[dict[str, object]],
    cycle_id: str = "v130",
) -> V130SliceManifest:
    if not isinstance(slice_id, str) or not slice_id.strip():
        raise ValueError("slice_id must be a non-empty string")
    if not isinstance(records, list) or not all(isinstance(r, dict) for r in records):
        raise ValueError("records must be a list of objects")
    normalized = sorted(
        [json.loads(json.dumps(r, sort_keys=True, separators=(",", ":"))) for r in records],
        key=lambda item: json.dumps(item, sort_keys=True, separators=(",", ":")),
    )
    envelope = {
        "cycle_id": cycle_id.strip(),
        "slice_id": slice_id.strip(),
        "baseline_tag": BASELINE_RELEASE_TAG,
        "parity_sha256": PARITY_REPORT_SHA256,
        "records": normalized,
    }
    raw = json.dumps(envelope, sort_keys=True, separators=(",", ":")).encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    return V130SliceManifest(
        cycle_id=cycle_id.strip(),
        slice_id=slice_id.strip(),
        baseline_tag=BASELINE_RELEASE_TAG,
        parity_sha256=PARITY_REPORT_SHA256,
        record_count=len(normalized),
        slice_digest=digest,
    )
