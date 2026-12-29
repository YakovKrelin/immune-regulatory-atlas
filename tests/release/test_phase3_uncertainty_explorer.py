from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_phase3_ui_architecture_doc_hygiene_and_sections() -> None:
    doc_path = REPO_ROOT / "docs" / "release" / "PHASE3_UI_ARCHITECTURE.md"
    assert doc_path.is_file(), f"Missing architecture doc: {doc_path}"

    raw = doc_path.read_bytes()
    assert raw, "PHASE3_UI_ARCHITECTURE.md is empty"
    assert not raw.startswith(b"\xef\xbb\xbf"), "UTF-8 BOM detected in PHASE3_UI_ARCHITECTURE.md"
    assert b"\r\n" not in raw, "CRLF detected in PHASE3_UI_ARCHITECTURE.md"

    text = raw.decode("utf-8")
    for heading in (
        "# Phase 3 UI Architecture",
        "Uncertainty Explorer",
        "76–77",
        "82",
        "v121_contract/parity_report.json",
    ):
        assert heading in text, f"Missing expected content: {heading}"


def test_phase3_uncertainty_explorer_packages_present() -> None:
    src_pkg = REPO_ROOT / "src" / "immune_atlas"
    assert src_pkg.is_dir(), f"Missing source package: {src_pkg}"
    assert any(src_pkg.glob("*.py")), "Expected Python modules in src/immune_atlas"
