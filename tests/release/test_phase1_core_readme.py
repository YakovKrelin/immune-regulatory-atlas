from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_phase1_core_readme_hygiene_and_sections() -> None:
    readme_path = REPO_ROOT / "docs" / "core" / "README.md"
    assert readme_path.is_file(), f"Missing core README: {readme_path}"

    raw = readme_path.read_bytes()
    assert raw, "docs/core/README.md is empty"
    assert not raw.startswith(b"\xef\xbb\xbf"), "UTF-8 BOM detected in docs/core/README.md"
    assert b"\r\n" not in raw, "CRLF detected in docs/core/README.md"

    text = raw.decode("utf-8")
    for token in (
        "# Core Architecture & Backup Guide",
        "29–30",
        "git bundle verify",
        "v121_contract/parity_report.json",
    ):
        assert token in text, f"Missing expected content in docs/core/README.md: {token}"


def test_rules_sets_directory_present() -> None:
    sets_dir = REPO_ROOT / "rules" / "sets"
    assert sets_dir.is_dir(), f"Missing rules/sets directory: {sets_dir}"
