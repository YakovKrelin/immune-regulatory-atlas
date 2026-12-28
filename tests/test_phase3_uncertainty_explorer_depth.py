from __future__ import annotations

import importlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

def test_phase3_ui_architecture_doc_hygiene() -> None:
    doc = REPO_ROOT / 'docs/release/PHASE3_UI_ARCHITECTURE.md'
    assert doc.is_file(), 'Missing docs/release/PHASE3_UI_ARCHITECTURE.md'
    raw = doc.read_bytes()
    assert not raw.startswith(b'\xef\xbb\xbf')
    assert b'\r\n' not in raw
    text = raw.decode('utf-8')
    assert 'Uncertainty Explorer' in text

def test_uncertainty_explorer_modules_hygiene_and_import() -> None:
    src_root = REPO_ROOT / 'src'
    matches = sorted(
        p for p in src_root.rglob('*.py')
        if 'uncertainty' in p.stem.lower() or 'uncertainty' in str(p).lower()
    )
    assert matches, 'Expected at least one Uncertainty Explorer module under src/'
    for path in matches:
        raw = path.read_bytes()
        assert not raw.startswith(b'\xef\xbb\xbf'), f'BOM in {path}'
        assert b'\r\n' not in raw, f'CRLF in {path}'
        rel_parts = path.relative_to(src_root).with_suffix('').parts
        mod_name = '.'.join(('src',) + rel_parts)
        try:
            importlib.import_module(mod_name)
        except ModuleNotFoundError:
            importlib.import_module('.'.join(rel_parts))
