from pathlib import Path


def test_conflict_explorer_ui_component_hygiene() -> None:
    comp = Path("web/src/components/ConflictExplorer.tsx")
    assert comp.exists(), "ConflictExplorer.tsx missing"
    raw = comp.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    assert b"\r\n" not in raw
    text = raw.decode("utf-8")
    assert "buildConflictResolutionPayload" in text
    assert "filterUnresolvedConflicts" in text
