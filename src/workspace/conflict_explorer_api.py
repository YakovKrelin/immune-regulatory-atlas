from __future__ import annotations

from src.workspace.conflict_explorer import ALLOWED_CONFLICT_SEVERITIES, validate_conflict_payload

def detect_conflicts_payload(
    items: list[dict[str, object]],
    min_severity: str = "MINOR",
) -> dict[str, object]:
    sev_clean = min_severity.strip().upper()
    if sev_clean not in ALLOWED_CONFLICT_SEVERITIES:
        raise ValueError(f"Invalid min_severity: {min_severity!r}")
    min_idx = ALLOWED_CONFLICT_SEVERITIES.index(sev_clean)
    records = [validate_conflict_payload(item) for item in items]
    filtered = [
        r for r in records
        if ALLOWED_CONFLICT_SEVERITIES.index(r.severity) >= min_idx
    ]
    ordered = sorted(filtered, key=lambda r: (r.conflict_id, r.digest()))
    return {
        "status": "ok",
        "count": len(ordered),
        "conflicts": [r.to_dict() for r in ordered],
        "digests": [r.digest() for r in ordered],
    }
