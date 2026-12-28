from __future__ import annotations

import importlib
from pathlib import Path
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = REPO_ROOT / 'src'

LEARNING_TOKENS = (
    'learning',
    'student_path',
    'cell_atlas',
    'pathway_atlas',
    'cytokine_atlas',
    'case_library',
    'quiz',
    'glossary',
)

DISCOVERY_TOKENS = (
    'discovery',
    'pubmed',
    'europe_pmc',
    'biorxiv',
    'clinical_trials',
    'patent',
    'dataset',
    'knowledge_gap',
    'retraction',
)

def _discover_modules(tokens: tuple[str, ...]) -> list[Path]:
    if not SRC_ROOT.is_dir():
        return []
    hits: list[Path] = []
    for p in SRC_ROOT.rglob('*.py'):
        if p.name == '__init__.py':
            continue
        rel = str(p.relative_to(SRC_ROOT)).replace('\\', '/').lower()
        if any(tok in rel for tok in tokens):
            hits.append(p)
    return sorted(set(hits))

def _assert_hygiene_and_import(path: Path) -> None:
    raw = path.read_bytes()
    assert not raw.startswith(b'\xef\xbb\xbf'), f'BOM in {path}'
    assert b'\r\n' not in raw, f'CRLF in {path}'
    assert len(raw) > 0, f'Empty module: {path}'
    rel_parts = path.relative_to(SRC_ROOT).with_suffix('').parts
    try:
        importlib.import_module('.'.join(('src',) + rel_parts))
    except ModuleNotFoundError:
        importlib.import_module('.'.join(rel_parts))

def test_phase4_learning_ui_modules_present_and_healthy() -> None:
    matches = _discover_modules(LEARNING_TOKENS)
    assert matches, 'Expected Phase 4 Learning UI modules under src/'
    for path in matches:
        _assert_hygiene_and_import(path)

def test_phase5_discovery_layer_modules_present_and_healthy() -> None:
    matches = _discover_modules(DISCOVERY_TOKENS)
    assert matches, 'Expected Phase 5 Discovery Layer modules under src/'
    for path in matches:
        _assert_hygiene_and_import(path)
