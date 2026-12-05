import importlib.util as ilu
from pathlib import Path
from types import SimpleNamespace

from bioos.engine.dataset_engine import evaluate_cross_axis_for_dataset
from hypothesis_engine_v0_1.cli import _extract_cli_observations


def test_dataset_engine_explicit_rules_path_and_signal_parsing(tmp_path: Path):
    rules_file = tmp_path / "custom_cross_axis.draft.yaml"
    rules_file.write_text("edges: []\n", encoding="utf-8")

    result = evaluate_cross_axis_for_dataset(
        organism="human",
        tissue="lung",
        cell_type="macrophage",
        modality="rna_seq",
        measurement_level="mRNA",
        signals=["   ", "IL6", "TNF down"],
        active_state_names=["hypoxia", "acute inflammation"],
        order="inflammation_first",
        oxygen_level="1%",
        timepoint="6h",
        rules_path=str(rules_file),
    )
    assert isinstance(result, dict)


def test_dataset_engine_missing_rules_returns_abstention(tmp_path: Path):
    missing_yaml = tmp_path / "missing_rules.yaml"
    result = evaluate_cross_axis_for_dataset(
        signals=["IL6 up"],
        rules_path=str(missing_yaml),
    )
    assert result == {
        "enabled": False,
        "reason": "cross_axis_rules_or_module_missing",
        "outcome": "abstention",
        "definitive": False,
        "false_definitive_claims": 0,
    }


def test_dataset_engine_spec_loader_none_returns_load_failed(tmp_path: Path, monkeypatch):
    rules_file = tmp_path / "cross_axis_edges.draft.yaml"
    rules_file.write_text("edges: []\n", encoding="utf-8")

    class DummySpec:
        loader = None

    real_spec_from_file_location = ilu.spec_from_file_location

    def _fake_spec(name, location, *args, **kwargs):
        if name == "bioos_cross_axis_evaluator":
            return DummySpec()
        return real_spec_from_file_location(name, location, *args, **kwargs)

    monkeypatch.setattr(ilu, "spec_from_file_location", _fake_spec)

    result = evaluate_cross_axis_for_dataset(
        signals=["IL6 up"],
        rules_path=str(rules_file),
    )
    assert result == {
        "enabled": False,
        "reason": "cross_axis_module_load_failed",
        "outcome": "abstention",
        "definitive": False,
        "false_definitive_claims": 0,
    }


def test_extract_cli_observations_variants():
    assert _extract_cli_observations({}) == {}
    assert _extract_cli_observations(SimpleNamespace(observations=None)) == {}
    assert _extract_cli_observations({"observations": {"IL6": "UP", "TNF": "DOWN"}}) == {
        "IL6": "UP",
        "TNF": "DOWN",
    }

    payload = {
        "observations": [
            {"gene": "IL1B", "direction": "up"},
            {"marker": "STAT1", "status": "MEASURED"},
            SimpleNamespace(symbol="CXCL8", state="DOWN"),
            {"marker": "   ", "status": "UP"},
        ]
    }
    assert _extract_cli_observations(payload) == {
        "IL1B": "up",
        "STAT1": "MEASURED",
        "CXCL8": "DOWN",
    }

from types import SimpleNamespace
import pytest

from hypothesis_engine_v0_1 import cli as v01_cli


def test_extract_cli_observations_non_dict_marker_and_status_exhaustion():
    obs_no_marker = SimpleNamespace(
        gene="   ",
        marker=123,
        direction=None,
        status=None,
        state=None,
        level=None,
        value=None,
    )
    assert v01_cli._extract_cli_observations(SimpleNamespace(observations=[obs_no_marker])) == {}

    obs_default_status = SimpleNamespace(
        target="STAT3",
        direction=None,
        status=None,
        state=None,
        level=None,
        value=None,
    )
    assert v01_cli._extract_cli_observations({"observations": [obs_default_status]}) == {"STAT3": "MEASURED"}

@pytest.mark.parametrize(
    "raw_item",
    [
        SimpleNamespace(direction="DOWN"),
        {"status": "UP", "marker": ""},
    ],
)
def test_extract_cli_observations_missing_marker_skips_obs_map(raw_item):
    assert v01_cli._extract_cli_observations([raw_item]) == {}




def test_extract_cli_observations_dict_missing_status_defaults_measured():
    payload = {"observations": [{"gene": "IL6", "status": None}]}
    assert v01_cli._extract_cli_observations(payload) == {"IL6": "MEASURED"}
