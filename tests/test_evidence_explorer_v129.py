import pytest

from src.workspace.evidence_explorer import ALLOWED_EVIDENCE_TIERS, validate_evidence_record
from src.workspace.evidence_explorer_api import query_evidence_payload

def _rec(rid: str, score: float, level: str = "secreted_protein", axis: str = "ifng") -> dict[str, object]:
    return {
        "record_id": rid,
        "axis": axis,
        "measurement_level": level,
        "score": score,
        "source_ref": "PMID:39000001",
    }

def test_evidence_explorer_tier_and_filter() -> None:
    rows = [_rec("E-2", 0.85), _rec("E-1", 0.55), _rec("E-3", 0.15, axis="tnf")]
    res = query_evidence_payload(rows, axis="ifng")
    assert res["status"] == "ok"
    assert res["count"] == 2
    assert [r["record_id"] for r in res["records"]] == ["E-1", "E-2"]
    assert [r["tier"] for r in res["records"]] == ["MODERATE", "HIGH"]
    assert all(r["tier"] in ALLOWED_EVIDENCE_TIERS for r in res["records"])

def test_evidence_explorer_rejects_bad_level() -> None:
    with pytest.raises(ValueError):
        validate_evidence_record(_rec("E-9", 0.5, level="unknown_assay"))
