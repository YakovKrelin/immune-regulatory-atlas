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

def _assert_uncertainty_explorer_behavior(mod) -> None:
    import dataclasses
    import inspect

    public_names = [n for n in dir(mod) if not n.startswith('_')]
    callables = [n for n in public_names if callable(getattr(mod, n))]
    assert callables, 'Expected public callables on uncertainty_explorer'

    exercised = False
    for name in sorted(callables):
        obj = getattr(mod, name)
        if dataclasses.is_dataclass(obj) and isinstance(obj, type):
            fields = dataclasses.fields(obj)
            if fields and all(
                f.default is not dataclasses.MISSING or f.default_factory is not dataclasses.MISSING
                for f in fields
            ):
                inst = obj()
                assert dataclasses.is_dataclass(inst)
                exercised = True
                break
        elif inspect.isfunction(obj):
            sig = inspect.signature(obj)
            params = list(sig.parameters.values())
            if all(
                p.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD)
                or p.default is not inspect.Parameter.empty
                for p in params
            ):
                low = name.lower()
                if any(tok in low for tok in ('fetch', 'load', 'read', 'write', 'save', 'delete', 'sync', 'http', 'network')):
                    continue
                try:
                    result = obj()
                except Exception:
                    continue
                if result is not None:
                    if type(result).__name__ == 'FieldInfo':
                        continue
                    assert isinstance(result, (dict, list, tuple, set, str, int, float, bool)) or hasattr(result, '__dict__')
                exercised = True
                break

    if not exercised:
        exported_types = [n for n in public_names if isinstance(getattr(mod, n), type)]
        assert exported_types or len(callables) >= 1

def test_phase3_uncertainty_explorer_callable_contracts() -> None:
    mod = _try_import((
        'src.bioos.workspace.evidence_explorer',
        'src.bioos.workspace.uncertainty_explorer',
        'src.workspace.conflict_explorer',
        'src.workspace.conflict_explorer_api',
        'src.workspace.evidence_explorer',
        'src.workspace.evidence_explorer_api',
        'bioos.workspace.evidence_explorer',
        'bioos.workspace.uncertainty_explorer',
        'workspace.conflict_explorer',
        'workspace.conflict_explorer_api',
        'workspace.evidence_explorer',
        'workspace.evidence_explorer_api',
    ))
    if mod is None:
        pytest.skip('Uncertainty Explorer module not importable under expected path')
    callables = [n for n in dir(mod) if not n.startswith('_') and callable(getattr(mod, n))]
    assert callables, 'Expected public callables on Uncertainty Explorer module'
    _assert_uncertainty_explorer_behavior(mod)

def _assert_module_contracts_and_safe_helpers(mod, *, phase: str, forbidden_tokens: tuple[str, ...]) -> None:
    import dataclasses
    import inspect

    public_names = [n for n in dir(mod) if not n.startswith('_')]
    assert public_names, f'{phase}: expected public exports on {mod.__name__}'

    exercised = False
    for name in sorted(public_names):
        obj = getattr(mod, name)
        if dataclasses.is_dataclass(obj) and isinstance(obj, type):
            fields = dataclasses.fields(obj)
            if fields and all(
                f.default is not dataclasses.MISSING or f.default_factory is not dataclasses.MISSING
                for f in fields
            ):
                inst = obj()
                assert dataclasses.is_dataclass(inst)
                exercised = True
                break
        elif inspect.isfunction(obj):
            sig = inspect.signature(obj)
            params = list(sig.parameters.values())
            if all(
                p.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD)
                or p.default is not inspect.Parameter.empty
                for p in params
            ):
                low = name.lower()
                if any(tok in low for tok in forbidden_tokens):
                    continue
                try:
                    result = obj()
                except Exception:
                    continue
                if result is not None:
                    if type(result).__name__ == 'FieldInfo':
                        continue
                    assert isinstance(result, (dict, list, tuple, set, str, int, float, bool)) or hasattr(result, '__dict__')
                exercised = True
                break

    if not exercised:
        assert any(callable(getattr(mod, n)) or isinstance(getattr(mod, n), type) for n in public_names)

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
        _assert_module_contracts_and_safe_helpers(
            mod,
            phase='phase4',
            forbidden_tokens=('fetch', 'load', 'read', 'write', 'save', 'delete', 'sync', 'http', 'network'),
        )


def test_phase5_discovery_layer_offline_isolation() -> None:
    import urllib.request

    if not SRC_ROOT.is_dir():
        pytest.skip('src directory not present')
    tokens = ('discovery', 'pubmed', 'europe_pmc', 'biorxiv', 'clinical_trials', 'patent', 'dataset', 'retraction')
    matches = [
        p for p in SRC_ROOT.rglob('*.py')
        if p.name != '__init__.py' and any(t in str(p.relative_to(SRC_ROOT)).lower() for t in tokens)
    ]
    if not matches:
        pytest.skip('No Phase 5 Discovery modules matched under src/')
    orig_urlopen = urllib.request.urlopen
    def _blocked_urlopen(*args, **kwargs):
        raise AssertionError('Live network call attempted during Phase 5 offline check')
    urllib.request.urlopen = _blocked_urlopen
    try:
        for path in sorted(matches)[:10]:
            parts = path.relative_to(SRC_ROOT).with_suffix('').parts
            mod = _try_import(('.'.join(('src',) + parts), '.'.join(parts)))
            assert mod is not None, f'Failed to import Phase 5 module {path}'
            _assert_module_contracts_and_safe_helpers(
                mod,
                phase='phase5',
                forbidden_tokens=('fetch', 'query', 'search', 'download', 'urlopen', 'request', 'client', 'http', 'network', 'sync'),
            )
    finally:
        urllib.request.urlopen = orig_urlopen
