import json
import pytest

from src.workspace.workspace_export_api import build_workspace_export_payload

def test_workspace_export_digest_order_invariant() -> None:
    a = build_workspace_export_payload(
        "WS-IFNG",
        {
            "conflicts": [{"id": "C-2"}, {"id": "C-1"}],
            "evidence": [{"id": "E-1"}],
        },
        export_format="json",
    )
    b = build_workspace_export_payload(
        "WS-IFNG",
        {
            "evidence": [{"id": "E-1"}],
            "conflicts": [{"id": "C-1"}, {"id": "C-2"}],
        },
        export_format="json",
    )
    assert a["bundle_digest"] == b["bundle_digest"]
    parsed = json.loads(str(a["payload"]))
    assert parsed["bundle_digest"] == a["bundle_digest"]
    assert a["item_counts"] == {"hypotheses": 0, "evidence": 1, "conflicts": 2}

def test_workspace_export_jsonl_and_validation() -> None:
    res = build_workspace_export_payload(
        "WS-IFNG",
        {"hypotheses": [{"id": "H-1"}]},
        export_format="jsonl",
    )
    lines = str(res["payload"]).strip().splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0])["section"] == "hypotheses"
    with pytest.raises(ValueError):
        build_workspace_export_payload("WS-IFNG", {}, export_format="xml")
