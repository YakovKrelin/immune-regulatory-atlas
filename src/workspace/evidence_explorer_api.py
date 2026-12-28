from __future__ import annotations

from src.workspace.evidence_explorer import filter_evidence_records, validate_evidence_record

def query_evidence_payload(
    records: list[dict[str, object]],
    axis: str | None = None,
    tier: str | None = None,
) -> dict[str, object]:
    validated = [validate_evidence_record(item) for item in records]
    matched = filter_evidence_records(validated, axis=axis, tier=tier)
    return {
        "status": "ok",
        "count": len(matched),
        "records": [r.to_dict() for r in matched],
        "digests": [r.digest() for r in matched],
    }
