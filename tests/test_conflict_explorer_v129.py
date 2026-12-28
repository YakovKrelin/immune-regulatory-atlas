import pytest

from src.workspace.conflict_explorer import ALLOWED_CONFLICT_SEVERITIES, validate_conflict_payload
from src.workspace.conflict_explorer_api import detect_conflicts_payload

def _item(cid: str, left: float, right: float, opp: bool) -> dict[str, object]:
    return {
        "conflict_id": cid,
        "axis": "ifng",
        "left_ref": "PMID:39000001",
        "right_ref": "PMID:39000002",
        "left_score": left,
        "right_score": right,
        "opposite_polarity": opp,
    }

def test_conflict_explorer_severity_and_filter() -> None:
    rows = [
        _item("C-2", 0.90, 0.10, True),
        _item("C-1", 0.80, 0.78, False),
        _item("C-3", 0.50, 0.10, True),
    ]
    res = detect_conflicts_payload(rows, min_severity="MODERATE")
    assert res["status"] == "ok"
    assert res["count"] == 2
    assert [r["conflict_id"] for r in res["conflicts"]] == ["C-2", "C-3"]
    assert [r["severity"] for r in res["conflicts"]] == ["MAJOR", "MODERATE"]
    assert all(r["severity"] in ALLOWED_CONFLICT_SEVERITIES for r in res["conflicts"])

def test_conflict_explorer_rejects_bad_score() -> None:
    with pytest.raises(ValueError):
        validate_conflict_payload(_item("C-9", 1.2, 0.1, True))
