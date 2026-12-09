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
    monkeypatch.setattr(sys, "path", [repo_root, *[p for p in sys.path if p != repo_root]])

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

# Boundary valid values: 0.0 and 1.0 + non-empty source_weights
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

def test_helper_functions_and_freeze_mapping_branches() -> None:
    from types import MappingProxyType
    import pytest
    import rules_loader as rl

    frozen = rl._freeze_mapping({"nested": {"a": 1}, "items": [{"k": "v"}, "plain"], "num": 5})
    assert isinstance(frozen, MappingProxyType)
    assert frozen["items"] == (MappingProxyType({"k": "v"}), "plain")

    with pytest.raises(rl.RulesValidationError, match="must be a list of strings"):
        rl._require_str_list("not-a-list", "field")

    with pytest.raises(rl.RulesValidationError, match="must not be empty"):
        rl._require_str_list([], "field", allow_empty=False)

    with pytest.raises(rl.RulesValidationError, match="must be a number"):
        rl._require_number(True, "weight")


def test_load_yaml_file_missing_invalid_syntax_and_schema_version(tmp_path: Path) -> None:
    import pytest
    import yaml
    import rules_loader as rl

    rules_src = Path(__file__).resolve().parent.parent / "rules"
    copied = _copy_rules(rules_src, tmp_path)

    (copied / "conflicts.yaml").unlink()
    with pytest.raises(rl.RulesValidationError, match="Required rule file not found"):
        rl.load_rules_bundle(copied)

    restored = _copy_rules(rules_src, tmp_path)
    (restored / "programs.yaml").write_text("programs: [unclosed\n", encoding="utf-8")
    with pytest.raises(rl.RulesValidationError, match="Invalid YAML syntax"):
        rl.load_rules_bundle(restored)

    fixed = _copy_rules(rules_src, tmp_path)
    hyp_data = yaml.safe_load((fixed / "hypotheses.yaml").read_text(encoding="utf-8"))
    hyp_data["schema_version"] = 2
    (fixed / "hypotheses.yaml").write_text(yaml.safe_dump(hyp_data), encoding="utf-8")
    with pytest.raises(rl.RulesValidationError, match="schema_version must be 1"):
        rl.load_rules_bundle(fixed)


def test_measurements_and_context_dimensions_validation_branches(tmp_path: Path) -> None:
    import pytest
    import yaml
    import rules_loader as rl

    rules_src = Path(__file__).resolve().parent.parent / "rules"

    bad_cases: list[tuple[dict, str]] = []

    base = yaml.safe_load((rules_src / "measurements.yaml").read_text(encoding="utf-8"))
    first_dim = next(iter(base["context_dimensions"]))
    first_marker = next(iter(base["markers"]))

    c1 = yaml.safe_load(yaml.safe_dump(base))
    c1["context_dimensions"][first_dim]["missing_values"] = "not-a-list"
    bad_cases.append((c1, "missing_values must be a list"))

    c2 = yaml.safe_load(yaml.safe_dump(base))
    c2["context_dimensions"][first_dim]["missing_values"] = [123]
    bad_cases.append((c2, "must be string or null"))

    c3 = yaml.safe_load(yaml.safe_dump(base))
    c3["context_dimensions"][first_dim]["required_for_strong_inference"] = "yes"
    bad_cases.append((c3, "required_for_strong_inference must be a boolean"))

    c4 = yaml.safe_load(yaml.safe_dump(base))
    c4["markers"][first_marker]["default_missing_status"] = "UNKNOWN_STATUS_XYZ"
    bad_cases.append((c4, "not in allowed_statuses"))

    for payload, err_match in bad_cases:
        copied = _copy_rules(rules_src, tmp_path / f"case_{abs(hash(err_match))}")
        (copied / "measurements.yaml").write_text(yaml.safe_dump(payload), encoding="utf-8")
        with pytest.raises(rl.RulesValidationError, match=err_match):
            rl.load_rules_bundle(copied)

def test_programs_and_limitations_validation_branches(tmp_path: Path) -> None:
    import copy
    import pytest
    import yaml
    import rules_loader as rl

    rules_src = Path(__file__).resolve().parent.parent / "rules"
    base_prog = yaml.safe_load((rules_src / "programs.yaml").read_text(encoding="utf-8"))
    base_meas = yaml.safe_load((rules_src / "measurements.yaml").read_text(encoding="utf-8"))
    base_lim = yaml.safe_load((rules_src / "limitations.yaml").read_text(encoding="utf-8"))

    first_prog_id = next(iter(base_prog["programs"]))
    first_marker = next(iter(base_meas["markers"]))

    prog_cases: list[tuple[dict, str]] = []

    p1 = copy.deepcopy(base_prog)
    p1["programs"][first_prog_id]["aggregation"] = "bad_agg"
    prog_cases.append((p1, "aggregation 'bad_agg' is not supported"))

    p2 = copy.deepcopy(base_prog)
    p2["programs"][first_prog_id]["min_active_markers"] = 0
    prog_cases.append((p2, "min_active_markers must be an integer >= 1"))

    p3 = copy.deepcopy(base_prog)
    p3["programs"][first_prog_id]["allow_partial"] = "true"
    prog_cases.append((p3, "allow_partial must be a boolean"))

    p4 = copy.deepcopy(base_prog)
    p4["programs"][first_prog_id]["on_conflict"] = "bad_policy"
    prog_cases.append((p4, "on_conflict 'bad_policy' is not supported"))

    p5 = copy.deepcopy(base_prog)
    p5["programs"][first_prog_id]["markers"] = []
    prog_cases.append((p5, "markers must be a non-empty list"))

    p6 = copy.deepcopy(base_prog)
    p6["programs"][first_prog_id]["markers"][0]["name"] = "NO_SUCH_MARKER"
    prog_cases.append((p6, "not defined in measurements.yaml"))

    p7 = copy.deepcopy(base_prog)
    p7["programs"][first_prog_id]["markers"].append(
        {"name": first_marker, "expected_direction": "UP", "weight": 1.0}
    )
    prog_cases.append((p7, "Duplicate marker"))

    p8 = copy.deepcopy(base_prog)
    p8["programs"][first_prog_id]["markers"][0]["expected_direction"] = "SIDEWAYS"
    prog_cases.append((p8, "must be UP or DOWN"))

    for idx, (payload, match) in enumerate(prog_cases):
        copied = _copy_rules(rules_src, tmp_path / f"prog_{idx}")
        (copied / "programs.yaml").write_text(yaml.safe_dump(payload), encoding="utf-8")
        with pytest.raises(rl.RulesValidationError, match=match):
            rl.load_rules_bundle(copied)

    lim_cases: list[tuple[dict, str]] = []

    l1 = copy.deepcopy(base_lim)
    l1["limitations"] = []
    lim_cases.append((l1, "limitations.limitations must be a non-empty list"))

    l2 = copy.deepcopy(base_lim)
    l2["limitations"].append(copy.deepcopy(l2["limitations"][0]))
    lim_cases.append((l2, "Duplicate limitation_id"))

    l3 = copy.deepcopy(base_lim)
    l3["limitations"][0]["affects_mode"] = 1
    lim_cases.append((l3, "affects_mode must be a boolean"))

    l4 = copy.deepcopy(base_lim)
    l4["limitations"][0]["blocks_conditional_inference"] = "no"
    lim_cases.append((l4, "blocks_conditional_inference must be a boolean"))

    l5 = copy.deepcopy(base_lim)
    l5["limitations"][0]["severity"] = "critical"
    lim_cases.append((l5, "severity 'critical' is invalid"))

    l6 = copy.deepcopy(base_lim)
    l6["limitations"][0]["affects_mode"] = False
    l6["limitations"][0]["target_mode"] = "bad_mode"
    lim_cases.append((l6, "target_mode 'bad_mode' is invalid"))

    for idx, (payload, match) in enumerate(lim_cases):
        copied = _copy_rules(rules_src, tmp_path / f"lim_{idx}")
        (copied / "limitations.yaml").write_text(yaml.safe_dump(payload), encoding="utf-8")
        with pytest.raises(rl.RulesValidationError, match=match):
            rl.load_rules_bundle(copied)


def test_model_rules_hypotheses_and_conflicts_validation_branches(tmp_path: Path) -> None:
    import copy
    import pytest
    import yaml
    import rules_loader as rl

    rules_src = Path(__file__).resolve().parent.parent / "rules"
    base_model = yaml.safe_load((rules_src / "il6_hypoxia_macrophage.yaml").read_text(encoding="utf-8"))
    base_hyp = yaml.safe_load((rules_src / "hypotheses.yaml").read_text(encoding="utf-8"))
    base_conf = yaml.safe_load((rules_src / "conflicts.yaml").read_text(encoding="utf-8"))

    ok_dir = _copy_rules(rules_src, tmp_path / "ok_case")
    m_ok = copy.deepcopy(base_model)
    m_ok["rules"][0]["attach_limitation"] = None
    c_ok = copy.deepcopy(base_conf)
    c_ok["conflicts"][0]["left"] = None
    c_ok["conflicts"][0]["right"] = None
    (ok_dir / "il6_hypoxia_macrophage.yaml").write_text(yaml.safe_dump(m_ok), encoding="utf-8")
    (ok_dir / "conflicts.yaml").write_text(yaml.safe_dump(c_ok), encoding="utf-8")
    loaded_ok = rl.load_rules_bundle(ok_dir)
    assert loaded_ok.rules[m_ok["rules"][0]["id"]].attach_limitation is None

    model_bad: list[tuple[dict, str]] = []

    m1 = copy.deepcopy(base_model)
    m1["context"]["required_fields"] = ["unknown_ctx_dim"]
    model_bad.append((m1, "is not in measurements.context_dimensions"))

    m2 = copy.deepcopy(base_model)
    first_mode_key = next(iter(m2["inference_modes"]))
    m2["inference_modes"][first_mode_key] = "invalid_mode"
    model_bad.append((m2, "is invalid"))

    m3 = copy.deepcopy(base_model)
    m3["rules"] = []
    model_bad.append((m3, "model.rules must be a non-empty list"))

    m4 = copy.deepcopy(base_model)
    m4["rules"].append(copy.deepcopy(m4["rules"][0]))
    model_bad.append((m4, "Duplicate rule id"))

    m5 = copy.deepcopy(base_model)
    m5["rules"][0]["when_all"] = "not-a-list"
    model_bad.append((m5, "when_all must be a list"))

    m6 = copy.deepcopy(base_model)
    m6["rules"][0]["when_all"] = [{"program": m6["rules"][0]["when_all"][0]["program"], "direction": "BAD"}]
    model_bad.append((m6, "has invalid direction 'BAD'"))

    m7 = copy.deepcopy(base_model)
    m7["rules"][0]["when_missing_context"] = ["no_such_ctx"]
    model_bad.append((m7, "references unknown context field 'no_such_ctx'"))

    m8 = copy.deepcopy(base_model)
    m8["rules"][0]["when_conflict"] = "yes"
    model_bad.append((m8, "when_conflict must be a boolean"))

    m9 = copy.deepcopy(base_model)
    m9["rules"][0]["attach_limitation"] = "L_NO_SUCH"
    model_bad.append((m9, "references unknown limitation 'L_NO_SUCH'"))

    m10 = copy.deepcopy(base_model)
    m10["rules"][0]["supports_hypotheses"] = ["H_UNKNOWN"]
    model_bad.append((m10, "supports unknown hypothesis 'H_UNKNOWN'"))

    for idx, (payload, match) in enumerate(model_bad):
        copied = _copy_rules(rules_src, tmp_path / f"model_bad_{idx}")
        (copied / "il6_hypoxia_macrophage.yaml").write_text(yaml.safe_dump(payload), encoding="utf-8")
        with pytest.raises(rl.RulesValidationError, match=match):
            rl.load_rules_bundle(copied)

    hyp_bad: list[tuple[dict, str]] = []

    h1 = copy.deepcopy(base_hyp)
    h1["hypotheses"] = []
    hyp_bad.append((h1, "hypotheses.hypotheses must be a non-empty list"))

    h2 = copy.deepcopy(base_hyp)
    h2["hypotheses"].append(copy.deepcopy(h2["hypotheses"][0]))
    hyp_bad.append((h2, "Duplicate hypothesis id"))

    h3 = copy.deepcopy(base_hyp)
    h3["hypotheses"][0]["supporting_rules"] = ["R_UNKNOWN"]
    hyp_bad.append((h3, "references unknown supporting rule 'R_UNKNOWN'"))

    h4 = copy.deepcopy(base_hyp)
    h4["hypotheses"][0]["programs"] = ["P_UNKNOWN"]
    hyp_bad.append((h4, "references unknown program 'P_UNKNOWN'"))

    h5 = copy.deepcopy(base_hyp)
    h5["hypotheses"][0]["conflicting_hypotheses"] = ["H_UNKNOWN"]
    hyp_bad.append((h5, "conflicts with unknown hypothesis 'H_UNKNOWN'"))

    for idx, (payload, match) in enumerate(hyp_bad):
        copied = _copy_rules(rules_src, tmp_path / f"hyp_bad_{idx}")
        (copied / "hypotheses.yaml").write_text(yaml.safe_dump(payload), encoding="utf-8")
        with pytest.raises(rl.RulesValidationError, match=match):
            rl.load_rules_bundle(copied)

    conf_bad: list[tuple[dict, str]] = []

    c1 = copy.deepcopy(base_conf)
    c1["conflicts"] = "not-a-list"
    conf_bad.append((c1, "conflicts.conflicts must be a list"))

    c2 = copy.deepcopy(base_conf)
    c2["conflicts"].append(copy.deepcopy(c2["conflicts"][0]))
    conf_bad.append((c2, "Duplicate conflict id"))

    c3 = copy.deepcopy(base_conf)
    c3["conflicts"][0]["kind"] = "unknown_kind"
    conf_bad.append((c3, "kind 'unknown_kind' is not supported"))

    c4 = copy.deepcopy(base_conf)
    c4["conflicts"][0]["blocks_conditional_inference"] = "no"
    conf_bad.append((c4, "blocks_conditional_inference must be a boolean"))

    c5 = copy.deepcopy(base_conf)
    c5["conflicts"][0]["target_mode"] = "bad_target_mode"
    conf_bad.append((c5, "target_mode 'bad_target_mode' is invalid"))

    c6 = copy.deepcopy(base_conf)
    c6["conflicts"][0]["left"] = {"program": "P_UNKNOWN"}
    conf_bad.append((c6, "references unknown program 'P_UNKNOWN' in left"))

    c7 = copy.deepcopy(base_conf)
    c7["conflicts"][0]["right"] = {"hypothesis": "H_UNKNOWN"}
    conf_bad.append((c7, "references unknown hypothesis 'H_UNKNOWN' in right"))

    for idx, (payload, match) in enumerate(conf_bad):
        copied = _copy_rules(rules_src, tmp_path / f"conf_bad_{idx}")
        (copied / "conflicts.yaml").write_text(yaml.safe_dump(payload), encoding="utf-8")
        with pytest.raises(rl.RulesValidationError, match=match):
            rl.load_rules_bundle(copied)
def test_custom_oxygen_thresholds_and_negative_evidence_tokens_yaml(tmp_path: Path) -> None:
    import shutil
    from rules_loader import RulesValidationError, load_rules_bundle

    repo_root = Path(__file__).resolve().parent.parent
    rules_dir = tmp_path / "rules"
    shutil.copytree(repo_root / "rules", rules_dir)

    meas_text = (rules_dir / "measurements.yaml").read_text(encoding="utf-8")
    meas_text = meas_text.replace("detector_low_pct_max: 5.0", "detector_low_pct_max: 8.0")
    meas_text = meas_text.replace("engine_hypoxia_pct_min: 10.0", "engine_hypoxia_pct_min: 12.0")
    (rules_dir / "measurements.yaml").write_text(meas_text, encoding="utf-8")

    conf_text = (rules_dir / "conflicts.yaml").read_text(encoding="utf-8")
    conf_text = conf_text.replace('- "retract"', '- "retract"\n    - "withdrawn_paper"')
    (rules_dir / "conflicts.yaml").write_text(conf_text, encoding="utf-8")

    bundle = load_rules_bundle(rules_dir)
    assert bundle.oxygen_thresholds.detector_low_pct_max == 8.0
    assert bundle.oxygen_thresholds.engine_hypoxia_pct_min == 12.0
    assert "withdrawn_paper" in bundle.negative_evidence_tokens.retracted

    bad_dir = tmp_path / "bad_rules"
    shutil.copytree(rules_dir, bad_dir)
    bad_meas = (bad_dir / "measurements.yaml").read_text(encoding="utf-8")
    (bad_dir / "measurements.yaml").write_text(
        bad_meas.replace("detector_low_pct_max: 8.0", "detector_low_pct_max: -1.0"),
        encoding="utf-8",
    )
    try:
        load_rules_bundle(bad_dir)
        raise AssertionError("Expected RulesValidationError for negative detector_low_pct_max")
    except RulesValidationError:
        pass
def test_oxygen_and_token_validation_and_bundle_hash(tmp_path: Path) -> None:
    import shutil
    from rules_loader import RulesValidationError, compute_rules_bundle_hash, load_rules_bundle

    repo_root = Path(__file__).resolve().parent.parent
    base_dir = tmp_path / "rules"
    shutil.copytree(repo_root / "rules", base_dir)

    b1 = load_rules_bundle(base_dir)
    b2 = load_rules_bundle(base_dir)
    h1 = compute_rules_bundle_hash(b1)
    assert len(h1) == 64
    assert h1 == compute_rules_bundle_hash(b2)

    # Conflicting detector thresholds: low >= high
    bad_ox_dir = tmp_path / "bad_ox"
    shutil.copytree(base_dir, bad_ox_dir)
    meas_txt = (bad_ox_dir / "measurements.yaml").read_text(encoding="utf-8")
    (bad_ox_dir / "measurements.yaml").write_text(
        meas_txt.replace("detector_low_pct_max: 5.0", "detector_low_pct_max: 20.0"),
        encoding="utf-8",
    )
    try:
        load_rules_bundle(bad_ox_dir)
        raise AssertionError("Expected RulesValidationError when detector_low_pct_max >= detector_high_pct_min")
    except RulesValidationError:
        pass

    # Duplicate negative evidence token across categories
    dup_tok_dir = tmp_path / "dup_tok"
    shutil.copytree(base_dir, dup_tok_dir)
    conf_txt = (dup_tok_dir / "conflicts.yaml").read_text(encoding="utf-8")
    (dup_tok_dir / "conflicts.yaml").write_text(
        conf_txt.replace('  refuted:\n    - "refut"', '  refuted:\n    - "retract"'),
        encoding="utf-8",
    )
    try:
        load_rules_bundle(dup_tok_dir)
        raise AssertionError("Expected RulesValidationError for duplicate negative evidence token")
    except RulesValidationError:
        pass


def test_remaining_loader_branches_governance_and_unknown_keys(tmp_path: Path) -> None:
    import yaml
    import copy
    import rules_loader as rl

    rules_src = Path(__file__).resolve().parent.parent / "rules"

    # Branch 219 & 285: omitted/null optional sections return defaults
    opt_dir = _copy_rules(rules_src, tmp_path / "optional_none")
    meas_data = yaml.safe_load((opt_dir / "measurements.yaml").read_text(encoding="utf-8"))
    meas_data.pop("oxygen_thresholds", None)
    (opt_dir / "measurements.yaml").write_text(yaml.safe_dump(meas_data), encoding="utf-8")

    conf_data = yaml.safe_load((opt_dir / "conflicts.yaml").read_text(encoding="utf-8"))
    conf_data.pop("negative_evidence_tokens", None)
    (opt_dir / "conflicts.yaml").write_text(yaml.safe_dump(conf_data), encoding="utf-8")

    opt_bundle = rl.load_rules_bundle(opt_dir)
    assert opt_bundle.oxygen_thresholds == rl.OxygenThresholdsSpec()
    assert opt_bundle.negative_evidence_tokens == rl.NegativeEvidenceTokensSpec()
    assert opt_bundle.governance.rule_set_id == "il6_hypoxia_macrophage_rules"

    # Branch 264: engine_normoxia_pct_max >= engine_hypoxia_pct_min raises RulesValidationError
    bad_eng_ox = _copy_rules(rules_src, tmp_path / "bad_eng_ox")
    m_bad = yaml.safe_load((bad_eng_ox / "measurements.yaml").read_text(encoding="utf-8"))
    m_bad["oxygen_thresholds"]["engine_normoxia_pct_max"] = 10.0
    m_bad["oxygen_thresholds"]["engine_hypoxia_pct_min"] = 10.0
    (bad_eng_ox / "measurements.yaml").write_text(yaml.safe_dump(m_bad), encoding="utf-8")
    with pytest.raises(rl.RulesValidationError, match="engine_normoxia_pct_max must be less than engine_hypoxia_pct_min"):
        rl.load_rules_bundle(bad_eng_ox)

    # Branch 275: blank/whitespace token in negative_evidence_tokens raises RulesValidationError
    blank_tok_dir = _copy_rules(rules_src, tmp_path / "blank_tok")
    c_blank = yaml.safe_load((blank_tok_dir / "conflicts.yaml").read_text(encoding="utf-8"))
    c_blank["negative_evidence_tokens"]["retracted"] = ["   "]
    (blank_tok_dir / "conflicts.yaml").write_text(yaml.safe_dump(c_blank), encoding="utf-8")
    with pytest.raises(rl.RulesValidationError, match="must be a non-empty string"):
        rl.load_rules_bundle(blank_tok_dir)

    # Strict unknown-key rejection
    unk_dir = _copy_rules(rules_src, tmp_path / "unknown_key")
    m_unk = copy.deepcopy(yaml.safe_load((unk_dir / "il6_hypoxia_macrophage.yaml").read_text(encoding="utf-8")))
    m_unk["unexpected_top_key"] = True
    (unk_dir / "il6_hypoxia_macrophage.yaml").write_text(yaml.safe_dump(m_unk), encoding="utf-8")
    with pytest.raises(rl.RulesValidationError, match="unknown key"):
        rl.load_rules_bundle(unk_dir)

def test_rules_loader_governance_none_and_token_normalization_edge(tmp_path: Path, monkeypatch) -> None:
    import yaml
    import rules_loader as rl

    rules_src = Path(__file__).resolve().parent.parent / "rules"

    # Cover line 375: _parse_governance when raw_val is None
    none_gov_dir = _copy_rules(rules_src, tmp_path / "none_gov")
    model_data = yaml.safe_load((none_gov_dir / "il6_hypoxia_macrophage.yaml").read_text(encoding="utf-8"))
    model_data.pop("governance", None)
    (none_gov_dir / "il6_hypoxia_macrophage.yaml").write_text(yaml.safe_dump(model_data), encoding="utf-8")

    bundle = rl.load_rules_bundle(none_gov_dir)
    assert bundle.governance.rule_set_id == "default_rule_set"
    assert bundle.governance.version == "0.1.0"
    assert bundle.governance.status == "draft"

    # Cover line 297: blank token after strip().lower() inside _normalize_token_tuple
    monkeypatch.setattr(rl, "_require_str_list", lambda raw, label, allow_empty=False: ["   "])
    with pytest.raises(rl.RulesValidationError, match="cannot contain blank or whitespace-only tokens"):
        rl._normalize_token_tuple(["   "], "conflicts.negative_evidence_tokens.retracted", set())

def test_rules_loader_precedence_measurements_and_decision_policy_branches(tmp_path: Path) -> None:
    import yaml
    import rules_loader as rl

    rules_src = Path(__file__).resolve().parent.parent / "rules"

    # Lines 450, 468, 491, 545: None defaults when optional sections/keys are omitted
    defaults_dir = _copy_rules(rules_src, tmp_path / "defaults")
    conflicts_data = yaml.safe_load((defaults_dir / "conflicts.yaml").read_text(encoding="utf-8"))
    conflicts_data.pop("target_mode_precedence", None)
    conflicts_data.pop("status_precedence", None)
    (defaults_dir / "conflicts.yaml").write_text(yaml.safe_dump(conflicts_data), encoding="utf-8")

    meas_data = yaml.safe_load((defaults_dir / "measurements.yaml").read_text(encoding="utf-8"))
    meas_data.pop("discriminating_measurements", None)
    (defaults_dir / "measurements.yaml").write_text(yaml.safe_dump(meas_data), encoding="utf-8")

    model_data = yaml.safe_load((defaults_dir / "il6_hypoxia_macrophage.yaml").read_text(encoding="utf-8"))
    model_data.pop("decision_status_policy", None)
    (defaults_dir / "il6_hypoxia_macrophage.yaml").write_text(yaml.safe_dump(model_data), encoding="utf-8")

    bundle = rl.load_rules_bundle(defaults_dir)
    assert bundle.target_mode_precedence == rl.DEFAULT_TARGET_MODE_PRECEDENCE
    assert bundle.status_precedence == rl.DEFAULT_STATUS_PRECEDENCE
    assert bundle.discriminating_measurements == ()
    assert isinstance(bundle.decision_status_policy, rl.DecisionStatusPolicySpec)

    # Line 457: unsupported target_mode
    bad_mode_dir = _copy_rules(rules_src, tmp_path / "bad_mode")
    c_bad_mode = yaml.safe_load((bad_mode_dir / "conflicts.yaml").read_text(encoding="utf-8"))
    c_bad_mode["target_mode_precedence"] = ["not_a_valid_mode"]
    (bad_mode_dir / "conflicts.yaml").write_text(yaml.safe_dump(c_bad_mode), encoding="utf-8")
    with pytest.raises(rl.RulesValidationError, match="Unsupported target_mode"):
        rl.load_rules_bundle(bad_mode_dir)

    # Line 459: duplicate target_mode
    dup_mode_dir = _copy_rules(rules_src, tmp_path / "dup_mode")
    c_dup_mode = yaml.safe_load((dup_mode_dir / "conflicts.yaml").read_text(encoding="utf-8"))
    c_dup_mode["target_mode_precedence"] = ["weak_inference", "weak_inference"]
    (dup_mode_dir / "conflicts.yaml").write_text(yaml.safe_dump(c_dup_mode), encoding="utf-8")
    with pytest.raises(rl.RulesValidationError, match="Duplicate target_mode"):
        rl.load_rules_bundle(dup_mode_dir)

    # Line 476: unsupported status in status_precedence
    bad_status_dir = _copy_rules(rules_src, tmp_path / "bad_status")
    c_bad_status = yaml.safe_load((bad_status_dir / "conflicts.yaml").read_text(encoding="utf-8"))
    c_bad_status["status_precedence"] = ["unknown_status_name"]
    (bad_status_dir / "conflicts.yaml").write_text(yaml.safe_dump(c_bad_status), encoding="utf-8")
    with pytest.raises(rl.RulesValidationError, match="Unsupported status"):
        rl.load_rules_bundle(bad_status_dir)

    # Line 480: duplicate status in status_precedence
    dup_status_dir = _copy_rules(rules_src, tmp_path / "dup_status")
    c_dup_status = yaml.safe_load((dup_status_dir / "conflicts.yaml").read_text(encoding="utf-8"))
    first_status = next(iter(rl.DEFAULT_STATUS_PRECEDENCE_ORDER))
    c_dup_status["status_precedence"] = [first_status, first_status.upper()]
    (dup_status_dir / "conflicts.yaml").write_text(yaml.safe_dump(c_dup_status), encoding="utf-8")
    with pytest.raises(rl.RulesValidationError, match="Duplicate status"):
        rl.load_rules_bundle(dup_status_dir)

    # Line 493: discriminating_measurements not a list
    non_list_meas_dir = _copy_rules(rules_src, tmp_path / "non_list_meas")
    m_non_list = yaml.safe_load((non_list_meas_dir / "measurements.yaml").read_text(encoding="utf-8"))
    m_non_list["discriminating_measurements"] = {"id": "not_a_list"}
    (non_list_meas_dir / "measurements.yaml").write_text(yaml.safe_dump(m_non_list), encoding="utf-8")
    with pytest.raises(rl.RulesValidationError, match="must be a list"):
        rl.load_rules_bundle(non_list_meas_dir)

    # Line 512: duplicate measurement_id in discriminating_measurements
    dup_meas_dir = _copy_rules(rules_src, tmp_path / "dup_meas")
    m_dup = yaml.safe_load((dup_meas_dir / "measurements.yaml").read_text(encoding="utf-8"))
    sample_entry = {
        "measurement_id": "DM_DUP_1",
        "measurement": "Phospho-NFkB assay",
        "recommended_assays": ["Western blot"],
        "discriminates": ["H1", "H2"],
        "rationale": "Separates pathway activation",
    }
    m_dup["discriminating_measurements"] = [dict(sample_entry), dict(sample_entry)]
    (dup_meas_dir / "measurements.yaml").write_text(yaml.safe_dump(m_dup), encoding="utf-8")
    with pytest.raises(rl.RulesValidationError, match="Duplicate measurement_id"):
        rl.load_rules_bundle(dup_meas_dir)

    # Line 564: non_separable_pair length != 2
    bad_pair_dir = _copy_rules(rules_src, tmp_path / "bad_pair")
    mod_bad_pair = yaml.safe_load((bad_pair_dir / "il6_hypoxia_macrophage.yaml").read_text(encoding="utf-8"))
    mod_bad_pair["decision_status_policy"] = {"non_separable_pair": ["H1"]}
    (bad_pair_dir / "il6_hypoxia_macrophage.yaml").write_text(yaml.safe_dump(mod_bad_pair), encoding="utf-8")
    with pytest.raises(rl.RulesValidationError, match="exactly 2 hypothesis IDs"):
        rl.load_rules_bundle(bad_pair_dir)
