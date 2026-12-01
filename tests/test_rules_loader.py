from __future__ import annotations

from pathlib import Path
import pytest

from rules_loader import LoadedRulesBundle, RulesValidationError, load_rules_bundle


def test_load_real_rules_bundle() -> None:
    rules_dir = Path(__file__).resolve().parent.parent / "rules"
    bundle = load_rules_bundle(rules_dir)

    assert isinstance(bundle, LoadedRulesBundle)
    assert bundle.schema_version == 1
    assert bundle.model_id == "il6_hypoxia_macrophage"
    assert set(bundle.rules.keys()) == {"R001", "R002", "R003", "R004", "R005"}
    assert set(bundle.hypotheses.keys()) == {"H1", "H2", "H3", "H4"}
    assert set(bundle.programs.keys()) == {
        "NFKB_ACTIVITY",
        "HIF_PROGRAM",
        "ORTHOGONAL_MACROPHAGE_STATE_PROGRAM",
    }
    assert set(bundle.conflicts.keys()) == {"C001", "C002", "C003"}
    assert set(bundle.limitations.keys()) == {"L001", "L002", "L003", "L004"}
    assert bundle.limitations["L001"].affects_mode is True
    assert bundle.limitations["L001"].blocks_conditional_inference is True
    assert bundle.limitations["L001"].target_mode == "weak_inference"


def _copy_rules(src: Path, dst: Path) -> Path:
    target = dst / "rules"
    target.mkdir(parents=True, exist_ok=True)
    for yaml_file in src.glob("*.yaml"):
        (target / yaml_file.name).write_text(yaml_file.read_text(encoding="utf-8"), encoding="utf-8")
    return target


def test_missing_rules_directory_raises(tmp_path: Path) -> None:
    with pytest.raises(RulesValidationError, match="Rules directory does not exist"):
        load_rules_bundle(tmp_path / "missing_rules")


def test_unknown_program_in_rule_raises(tmp_path: Path) -> None:
    src = Path(__file__).resolve().parent.parent / "rules"
    copied = _copy_rules(src, tmp_path)
    model_file = copied / "il6_hypoxia_macrophage.yaml"
    updated = model_file.read_text(encoding="utf-8").replace("NFKB_ACTIVITY", "NON_EXISTENT_PROGRAM", 1)
    model_file.write_text(updated, encoding="utf-8")

    with pytest.raises(RulesValidationError, match="unknown program"):
        load_rules_bundle(copied)


def test_limitation_affects_mode_without_target_mode_raises(tmp_path: Path) -> None:
    src = Path(__file__).resolve().parent.parent / "rules"
    copied = _copy_rules(src, tmp_path)
    lim_file = copied / "limitations.yaml"
    updated = lim_file.read_text(encoding="utf-8").replace("target_mode: weak_inference", "target_mode: null", 1)
    lim_file.write_text(updated, encoding="utf-8")

    with pytest.raises(RulesValidationError, match="target_mode is null"):
        load_rules_bundle(copied)

def test_engine_rules_bundle_override_and_helpers(monkeypatch: pytest.MonkeyPatch) -> None:
    import hypothesis_engine_v0_1.engine as eng
    from hypothesis_engine_v0_1.schemas import (
        BiologicalContext,
        ConditionContext,
        DataType,
        HypothesisEngineInput,
        Observation,
        SignalDirection,
        StudyDesignContext,
        TargetSpec,
    )

    rules_dir = Path(__file__).resolve().parent.parent / "rules"
    bundle = load_rules_bundle(rules_dir)

    monkeypatch.setattr(eng, "_DEFAULT_RULES_BUNDLE", None)
    resolved_explicit = eng.get_default_rules_bundle(bundle)
    assert resolved_explicit is bundle
    assert eng._DEFAULT_RULES_BUNDLE is None

    resolved_default = eng.get_default_rules_bundle(None)
    assert resolved_default.model_id == "il6_hypoxia_macrophage"
    assert eng._DEFAULT_RULES_BUNDLE is resolved_default

    assert eng._rule_rationale(bundle, "R001", "fallback-msg") == "fallback-msg"
    assert eng._rule_rationale(bundle, "UNKNOWN_RULE", "fallback-msg") == "fallback-msg"
    assert eng._limitation_text(bundle, "L001", "lim-fallback") == "lim-fallback"
    assert eng._limitation_text(bundle, "UNKNOWN_LIM", "lim-fallback") == "lim-fallback"

    payload = HypothesisEngineInput(
        query_id="Q-BUNDLE-OVERRIDE-1",
        data_type=DataType.PURIFIED_MACROPHAGE_CULTURE,
        cell_composition_changed=False,
        timepoint_known=True,
        target=TargetSpec(entity="IL6"),
        context=BiologicalContext(
            organism="Homo sapiens",
            cell_type="macrophage",
            timepoint="6h",
            condition=ConditionContext(stimulus="hypoxia", oxygen="1% O2", duration="6h"),
            study_design=StudyDesignContext(control="normoxia"),
        ),
        observations=[
            Observation(
                observation_id="obs_1",
                entity="IL6",
                assay="RNA-seq",
                direction=SignalDirection.UP,
                value=2.0,
                fdr=0.01,
            )
        ],
    )
    out = eng.run_hypothesis_engine(payload, rules_bundle=bundle)
    assert out.query_id == "Q-BUNDLE-OVERRIDE-1"


def test_engine_sys_path_fallback_on_missing_rules_loader(monkeypatch: pytest.MonkeyPatch) -> None:
    import builtins
    import importlib.util
    import sys

    engine_file = Path(__file__).resolve().parent.parent / "hypothesis_engine_v0_1" / "engine.py"
    repo_root = str(Path(__file__).resolve().parent.parent)
    real_import = builtins.__import__
    blocked_once = {"done": False}

    def _import_blocking_rules_loader(name: str, globals=None, locals=None, fromlist=(), level: int = 0):
        if name == "rules_loader" and not blocked_once["done"]:
            blocked_once["done"] = True
            raise ModuleNotFoundError("No module named 'rules_loader'")
        return real_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", _import_blocking_rules_loader)
    monkeypatch.setattr(sys, "path", [p for p in sys.path if p != repo_root])

    spec = importlib.util.spec_from_file_location("_engine_fallback_check", engine_file)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert hasattr(mod, "get_default_rules_bundle")

def test_engine_sys_path_fallback_when_root_already_in_path(monkeypatch: pytest.MonkeyPatch) -> None:
    import builtins
    import importlib.util
    import sys

    engine_file = Path(__file__).resolve().parent.parent / "hypothesis_engine_v0_1" / "engine.py"
    repo_root = str(Path(__file__).resolve().parent.parent)
    real_import = builtins.__import__
    blocked_once = {"done": False}

    def _import_blocking_rules_loader(name: str, globals=None, locals=None, fromlist=(), level: int = 0):
        if name == "rules_loader" and not blocked_once["done"]:
            blocked_once["done"] = True
            raise ModuleNotFoundError("No module named 'rules_loader'")
        return real_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", _import_blocking_rules_loader)
    if repo_root not in sys.path:
        monkeypatch.setattr(sys, "path", [repo_root, *sys.path])

    spec = importlib.util.spec_from_file_location("_engine_fallback_existing_path", engine_file)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert hasattr(mod, "get_default_rules_bundle")

def test_engine_helper_and_program_panel_branches() -> None:
    from types import SimpleNamespace
    import hypothesis_engine_v0_1.engine as eng
    from hypothesis_engine_v0_1.schemas import ProgramPanel

    non_dict_bundle = SimpleNamespace(rules="not-a-dict", limitations=None, programs=[])
    assert eng._extract_mapping(non_dict_bundle, "rules") == {}
    assert eng._rule_rationale(non_dict_bundle, "R001", "fb") == "fb"
    assert eng._limitation_text(non_dict_bundle, "L001", "lim-fb") == "lim-fb"

    dict_spec_bundle = SimpleNamespace(
        rules={
            "R_PLAIN": {"rationale_template": "Plain rationale text"},
            "R_BRACE": {"rationale_template": "Template with {placeholder}"},
            "R_EMPTY": {"rationale_template": "   "},
        },
        limitations={
            "L_PLAIN": {"message": "Plain limitation text"},
            "L_BRACE": {"description": "Limitation with {x}"},
            "L_EMPTY": {"text": ""},
        },
        programs={
            "P_DIFF": {
                "min_core_up": 2,
                "min_total_up": 3,
                "min_measured_for_unchanged": 2,
            },
            "P_SAME": {
                "min_core_up": 1,
                "min_total_up": 1,
                "min_measured_for_unchanged": 1,
            },
            "P_BOOL_AND_STR": {
                "min_core_up": True,
                "min_total_up": "bad",
                "min_measured_for_unchanged": None,
            },
        },
    )

    assert eng._rule_rationale(dict_spec_bundle, "R_PLAIN", "fb") == "Plain rationale text"
    assert eng._rule_rationale(dict_spec_bundle, "R_BRACE", "fb") == "fb"
    assert eng._rule_rationale(dict_spec_bundle, "R_EMPTY", "fb") == "fb"
    assert eng._rule_rationale(dict_spec_bundle, "R_MISSING", "fb") == "fb"

    assert eng._limitation_text(dict_spec_bundle, "L_PLAIN", "lim-fb") == "Plain limitation text"
    assert eng._limitation_text(dict_spec_bundle, "L_BRACE", "lim-fb") == "lim-fb"
    assert eng._limitation_text(dict_spec_bundle, "L_EMPTY", "lim-fb") == "lim-fb"
    assert eng._limitation_text(dict_spec_bundle, "L_MISSING", "lim-fb") == "lim-fb"

    base_panel = ProgramPanel(
        program_id="P_DIFF",
        core_markers=["G1"],
        supporting_markers=["G2"],
        min_core_up=1,
        min_total_up=1,
        min_measured_for_unchanged=1,
    )
    updated_panel = eng._resolve_program_panel(base_panel, dict_spec_bundle)
    assert updated_panel.min_core_up == 2
    assert updated_panel.min_total_up == 3
    assert updated_panel.min_measured_for_unchanged == 2

    same_panel = ProgramPanel(
        program_id="P_SAME",
        core_markers=["G1"],
        supporting_markers=[],
        min_core_up=1,
        min_total_up=1,
        min_measured_for_unchanged=1,
    )
    assert eng._resolve_program_panel(same_panel, dict_spec_bundle) is same_panel

    unchanged_type_panel = ProgramPanel(
        program_id="P_BOOL_AND_STR",
        core_markers=["G1"],
        supporting_markers=[],
        min_core_up=1,
        min_total_up=1,
        min_measured_for_unchanged=1,
    )
    assert eng._resolve_program_panel(unchanged_type_panel, dict_spec_bundle) is unchanged_type_panel

    missing_prog_panel = ProgramPanel(
        program_id="P_UNKNOWN",
        core_markers=["G1"],
        supporting_markers=[],
        min_core_up=1,
        min_total_up=1,
        min_measured_for_unchanged=1,
    )
    assert eng._resolve_program_panel(missing_prog_panel, dict_spec_bundle) is missing_prog_panel
def test_load_rules_bundle_scoring_policy_edge_and_error_cases(tmp_path: Path) -> None:
    import pytest
    import yaml
    from rules_loader import RulesValidationError, load_rules_bundle

    repo_rules = Path("rules")
    for fname in (
        "hypotheses.yaml",
        "programs.yaml",
        "conflicts.yaml",
        "limitations.yaml",
        "measurements.yaml",
    ):
        (tmp_path / fname).write_text((repo_rules / fname).read_text(encoding="utf-8"), encoding="utf-8")

    base_model = yaml.safe_load((repo_rules / "il6_hypoxia_macrophage.yaml").read_text(encoding="utf-8"))

    # Граничные валидные значения: 0.0 и 1.0 + непустые source_weights
    valid_model = {
        **base_model,
        "scoring_policy": {
            "default_source_weight": 0.0,
            "conflict_penalty_factor": 0.0,
            "min_support_threshold": 1.0,
            "source_weights": {"assay": 1.5},
        },
    }
    (tmp_path / "il6_hypoxia_macrophage.yaml").write_text(yaml.safe_dump(valid_model), encoding="utf-8")
    loaded = load_rules_bundle(tmp_path)
    assert loaded.scoring_policy.default_source_weight == pytest.approx(0.0)
    assert loaded.scoring_policy.conflict_penalty_factor == pytest.approx(0.0)
    assert loaded.scoring_policy.min_support_threshold == pytest.approx(1.0)
    assert loaded.scoring_policy.source_weights["assay"] == pytest.approx(1.5)

    invalid_cases = [
        {**base_model, "scoring_policy": "invalid"},
        {
            **base_model,
            "scoring_policy": {
                **base_model["scoring_policy"],
                "default_source_weight": -0.1,
            },
        },
        {
            **base_model,
            "scoring_policy": {
                **base_model["scoring_policy"],
                "conflict_penalty_factor": 1.2,
            },
        },
        {
            **base_model,
            "scoring_policy": {
                **base_model["scoring_policy"],
                "min_support_threshold": -0.01,
            },
        },
        {
            **base_model,
            "scoring_policy": {
                **base_model["scoring_policy"],
                "source_weights": {"": 1.0},
            },
        },
        {
            **base_model,
            "scoring_policy": {
                **base_model["scoring_policy"],
                "source_weights": {"assay": -2.0},
            },
        },
    ]

    for bad_data in invalid_cases:
        (tmp_path / "il6_hypoxia_macrophage.yaml").write_text(yaml.safe_dump(bad_data), encoding="utf-8")
        with pytest.raises(RulesValidationError):
            load_rules_bundle(tmp_path)
