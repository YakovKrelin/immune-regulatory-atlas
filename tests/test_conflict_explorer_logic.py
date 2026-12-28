from pathlib import Path


def test_conflict_explorer_functional_exports_and_hygiene() -> None:
    comp = Path("web/src/components/ConflictExplorer.tsx")
    assert comp.exists(), "ConflictExplorer.tsx missing"
    raw = comp.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    assert b"\r\n" not in raw
    text = raw.decode("utf-8")

    for symbol in (
        "ConflictSeverity",
        "ConflictStatusTag",
        "ConflictSummaryCounts",
        "buildConflictResolutionPayload",
        "filterUnresolvedConflicts",
        "summarizeConflicts",
        "accepted_risk",
        "deferred",
        "resolved",
    ):
        assert symbol in text, f"Missing expected symbol: {symbol}"
