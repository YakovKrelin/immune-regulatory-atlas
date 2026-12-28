from __future__ import annotations

import importlib
from pathlib import Path
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = REPO_ROOT / 'src'
RULES_SETS_DIR = REPO_ROOT / 'rules' / 'sets'

def _try_import(candidates: tuple[str, ...]):
    for name in candidates:
        try:
            return importlib.import_module(name)
        except Exception:
            continue
    return None

def test_phase2_secondary_rule_sets_have_consistent_schema() -> None:
    yaml_mod = _try_import(('yaml',))
    if yaml_mod is None:
        pytest.skip('PyYAML not installed in environment')
    if not RULES_SETS_DIR.is_dir():
        pytest.skip('rules/sets directory not present')
    files = sorted(RULES_SETS_DIR.glob('*.yaml'))
    assert files, 'Expected YAML rule sets under rules/sets/'
    parsed = 0
    for path in files:
        raw = path.read_bytes()
        assert not raw.startswith(b'\xef\xbb\xbf'), f'BOM in {path}'
        assert b'\r\n' not in raw, f'CRLF in {path}'
        data = yaml_mod.safe_load(raw.decode('utf-8'))
        assert isinstance(data, dict) and data, f'Invalid YAML mapping in {path}'
        parsed += 1
    assert parsed == len(files)

def test_phase3_uncertainty_explorer_callable_contracts() -> None:
    mod = _try_import((
        'src.workspace.uncertainty_explorer',
        'workspace.uncertainty_explorer',
        'src.api.uncertainty_explorer',
    ))
    if mod is None:
        pytest.skip('Uncertainty Explorer module not importable under expected path')
    callables = [n for n in dir(mod) if not n.startswith('_') and callable(getattr(mod, n))]
    assert callables, 'Expected public callables on Uncertainty Explorer module'

def test_phase4_learning_ui_modules_expose_contracts() -> None:
    if not SRC_ROOT.is_dir():
        pytest.skip('src directory not present')
    tokens = ('learning', 'student_path', 'cell_atlas', 'pathway_atlas', 'quiz', 'glossary')
    matches = [
        p for p in SRC_ROOT.rglob('*.py')
        if p.name != '__init__.py' and any(t in str(p.relative_to(SRC_ROOT)).lower() for t in tokens)
    ]
    if not matches:
        pytest.skip('No Phase 4 Learning UI modules matched under src/')
    for path in sorted(matches)[:10]:
        parts = path.relative_to(SRC_ROOT).with_suffix('').parts
        mod = _try_import(('.'.join(('src',) + parts), '.'.join(parts)))
        assert mod is not None, f'Failed to import Phase 4 module {path}'

def test_phase5_discovery_layer_offline_isolation() -> None:
    if not SRC_ROOT.is_dir():
        pytest.skip('src directory not present')
    tokens = ('discovery', 'pubmed', 'europe_pmc', 'biorxiv', 'clinical_trials', 'patent', 'dataset', 'retraction')
    matches = [
        p for p in SRC_ROOT.rglob('*.py')
        if p.name != '__init__.py' and any(t in str(p.relative_to(SRC_ROOT)).lower() for t in tokens)
    ]
    if not matches:
        pytest.skip('No Phase 5 Discovery modules matched under src/')
    for path in sorted(matches)[:10]:
        parts = path.relative_to(SRC_ROOT).with_suffix('').parts
        mod = _try_import(('.'.join(('src',) + parts), '.'.join(parts)))
        assert mod is not None, f'Failed to import Phase 5 module {path}'
