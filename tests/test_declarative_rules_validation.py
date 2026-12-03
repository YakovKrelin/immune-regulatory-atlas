import importlib.util, sys
from pathlib import Path
import pytest
repo = Path('C:/Users/Yakov Krelin/Documents/Immune Regulatory Atlas')
spec = importlib.util.spec_from_file_location('rules_loader', str(repo / 'rules_loader.py'))
rl = importlib.util.module_from_spec(spec)
sys.modules['rules_loader'] = rl
spec.loader.exec_module(rl)
def test_exports_and_yaml():
    assert issubclass(rl.RulesValidationError, Exception)
    assert len(list((repo / 'rules').glob('*.yaml'))) > 0
def test_callables_present():
    fns = [k for k, v in vars(rl).items() if not k.startswith('_') and callable(v)]
    assert len(fns) >= 1
