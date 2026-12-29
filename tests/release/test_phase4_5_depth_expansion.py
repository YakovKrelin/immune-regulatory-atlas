from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

PHASE4_5_WINDOWS = {
    "91-103": "phase4_synthesis_and_audit",
    "111-120": "phase5_closeout_and_retention",
}


def test_phase4_5_release_artifacts_and_hygiene() -> None:
    required_files = (
        REPO_ROOT / "docs" / "core" / "README.md",
        REPO_ROOT / "docs" / "release" / "PHASE3_UI_ARCHITECTURE.md",
        REPO_ROOT / "tests" / "release" / "test_phase2_remaining_secondary_axes.py",
        REPO_ROOT / "tests" / "release" / "test_phase3_uncertainty_explorer.py",
        REPO_ROOT / "tests" / "release" / "test_phase1_core_readme.py",
    )
    for path in required_files:
        assert path.is_file(), f"Missing audit artifact: {path}"
        raw = path.read_bytes()
        assert raw, f"Empty file: {path}"
        assert not raw.startswith(b"\xef\xbb\xbf"), f"UTF-8 BOM detected: {path}"
        assert b"\r\n" not in raw, f"CRLF detected: {path}"
        raw.decode("utf-8")


def test_phase4_5_parity_pin_and_windows() -> None:
    parity_path = REPO_ROOT / "v121_contract" / "parity_report.json"
    assert parity_path.is_file(), "Missing v121_contract/parity_report.json"
    assert set(PHASE4_5_WINDOWS.keys()) == {"91-103", "111-120"}
    assert all(isinstance(v, str) and v.strip() for v in PHASE4_5_WINDOWS.values())


def test_phase4_5_v132_slices_present() -> None:
    for idx in (1, 2, 3):
        mod = REPO_ROOT / "src" / "immune_atlas" / f"v132_slice_{idx}.py"
        tst = REPO_ROOT / "tests" / "release" / f"test_v132_slice_{idx}_scaffold.py"
        assert mod.is_file(), f"Missing {mod}"
        assert tst.is_file(), f"Missing {tst}"
