from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from hypothesis_engine_v0_1.engine import DataStatus, _resolve_status_precedence
from hypothesis_engine_v0_1.scoring_rules import (
    ScoringPolicy,
    calculate_conflict_penalty,
    policy_from_rules_bundle,
)
import rules_loader as rl_mod
from rules_loader import (
    RulesValidationError,
    _parse_status_precedence,
    _parse_target_mode_precedence,
    compute_rules_bundle_hash,
    load_rules_bundle,
)


def test_policy_from_rules_bundle_applies_spec_and_overrides() -> None:
    bundle = SimpleNamespace(
        scoring_policy=SimpleNamespace(
            source_weights={"perturbation": 2.0, "observational": 0.5},
            default_source_weight=0.75,
            conflict_penalty_factor=0.25,
            min_support_threshold=0.6,
        )
    )

    policy = policy_from_rules_bundle(
        bundle,
        source_weights={"observational": 0.9},
        min_support_threshold=0.4,
    )
    assert isinstance(policy, ScoringPolicy)
    assert policy.source_weights == {"perturbation": 2.0, "observational": 0.9}
    assert policy.default_source_weight == 0.75
    assert policy.conflict_penalty_factor == 0.25
    assert policy.min_support_threshold == 0.4
    assert calculate_conflict_penalty(0.4, 0.5, policy.conflict_penalty_factor) == pytest.approx(0.1)


def test_parse_target_mode_precedence_rejects_invalid_and_duplicates() -> None:
    assert _parse_target_mode_precedence(None) == ("hard_abstention", "weak_inference")
    assert _parse_target_mode_precedence(["weak_inference", "hard_abstention"]) == (
        "weak_inference",
        "hard_abstention",
    )

    with pytest.raises((RulesValidationError, rl_mod.RulesValidationError)):
        _parse_target_mode_precedence(["invalid_mode"])

    with pytest.raises((RulesValidationError, rl_mod.RulesValidationError)):
        _parse_target_mode_precedence(["hard_abstention", "hard_abstention"])


def test_bundle_hash_changes_when_scoring_policy_changes(tmp_path) -> None:
    repo_rules = Path(__file__).resolve().parents[1] / "rules"
    if not repo_rules.is_dir():
        pytest.skip("Default rules directory not present")

    target_dir = tmp_path / "rules"
    target_dir.mkdir(parents=True, exist_ok=True)
    for child in repo_rules.iterdir():
        if child.is_file():
            (target_dir / child.name).write_text(child.read_text(encoding="utf-8"), encoding="utf-8")

    b1 = load_rules_bundle(target_dir)
    main_yaml = target_dir / "il6_hypoxia_macrophage.yaml"
    original_text = main_yaml.read_text(encoding="utf-8")
    if "min_support_threshold:" in original_text:
        mutated = original_text.replace("min_support_threshold: 0.5", "min_support_threshold: 0.85", 1)
        if mutated == original_text:
            pytest.skip("min_support_threshold literal not found for mutation check")
        main_yaml.write_text(mutated, encoding="utf-8")
        b2 = load_rules_bundle(target_dir)
        assert compute_rules_bundle_hash(b1) != compute_rules_bundle_hash(b2)


def test_parse_status_precedence_and_bundle_override() -> None:
    parsed = _parse_status_precedence(["supported", "contradicted", "compatible"])
    assert parsed["supported"] > parsed["contradicted"] > parsed["compatible"]

    with pytest.raises((RulesValidationError, rl_mod.RulesValidationError)):
        _parse_status_precedence(["not_a_real_status"])

    with pytest.raises((RulesValidationError, rl_mod.RulesValidationError)):
        _parse_status_precedence(["supported", "supported"])

    bundle = SimpleNamespace(status_precedence={"supported": 99, "contradicted": 1})
    resolved = _resolve_status_precedence(bundle)
    assert resolved[DataStatus.SUPPORTED] == 99
    assert resolved[DataStatus.CONTRADICTED] == 1

def test_hypothesis_titles_and_rule_set_version_from_bundle(tmp_path: Path, monkeypatch) -> None:
    import inspect
    import shutil
    from typing import get_args, get_origin
    from hypothesis_engine_v0_1 import engine
    from rules_loader import load_rules_bundle

    repo_rules = Path(__file__).resolve().parents[1] / "rules"
    rules_copy = tmp_path / "rules"
    shutil.copytree(repo_rules, rules_copy)

    hyp_text = (rules_copy / "hypotheses.yaml").read_text(encoding="utf-8")
    hyp_text = hyp_text.replace(
        "Hypoxia-potentiated IL-6 inflammatory state",
        "Custom YAML Title H1",
    )
    (rules_copy / "hypotheses.yaml").write_text(hyp_text, encoding="utf-8")

    model_text = (rules_copy / "il6_hypoxia_macrophage.yaml").read_text(encoding="utf-8")
    model_text = model_text.replace("rule_set_id: il6_hypoxia_macrophage_rules", "rule_set_id: custom_bundle_rules")
    model_text = model_text.replace("version: 0.1.0", "version: 2.3.0")
    (rules_copy / "il6_hypoxia_macrophage.yaml").write_text(model_text, encoding="utf-8")

    bundle = load_rules_bundle(rules_copy)
    monkeypatch.setattr(engine, "_DEFAULT_RULES_BUNDLE", bundle)

    def _build_sample_value(ann: object, field_name: str, *, missing_ctx: bool = False) -> object:
        origin = get_origin(ann)
        if origin is not None:
            args = [a for a in get_args(ann) if a is not type(None)]
            if origin is list:
                return []
            if origin is dict:
                return {}
            if args:
                return _build_sample_value(args[0], field_name, missing_ctx=missing_ctx)
        if isinstance(ann, type) and hasattr(ann, "model_fields"):
            sub_kwargs: dict[str, object] = {}
            for sub_name, sub_info in ann.model_fields.items():
                if not sub_info.is_required():
                    continue
                if sub_name == "timepoint":
                    sub_kwargs[sub_name] = None if missing_ctx else "6h"
                elif sub_name == "oxygen_level":
                    sub_kwargs[sub_name] = None if missing_ctx else "normoxia_21pct"
                else:
                    sub_kwargs[sub_name] = _build_sample_value(sub_info.annotation, sub_name, missing_ctx=missing_ctx)
            return ann(**sub_kwargs)
        if ann is str:
            return f"sample_{field_name}"
        if ann is int:
            return 1
        if ann is float:
            return 1.0
        if ann is bool:
            return False
        if callable(ann):
            try:
                sig = inspect.signature(ann)
                if all(p.default is not inspect.Parameter.empty or p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()):
                    return ann()
            except (TypeError, ValueError):
                pass
        return f"sample_{field_name}"

    def _make_input(query_id: str, *, missing_ctx: bool = False) -> object:
        input_cls = engine.HypothesisEngineInput
        kwargs: dict[str, object] = {}
        for fname, finfo in input_cls.model_fields.items():
            if fname == "query_id":
                kwargs[fname] = query_id
            elif fname == "scenario":
                kwargs[fname] = "missing_context" if missing_ctx else "normoxia_21pct_6h"
            elif fname == "observations":
                kwargs[fname] = []
            elif finfo.is_required():
                kwargs[fname] = _build_sample_value(finfo.annotation, fname, missing_ctx=missing_ctx)
        return input_cls(**kwargs)

    run_sig = inspect.signature(engine.run_hypothesis_engine)
    extra_kwargs: dict[str, object] = {}
    if "rules_bundle" in run_sig.parameters:
        extra_kwargs["rules_bundle"] = bundle

    out = engine.run_hypothesis_engine(_make_input("q-metadata-1", missing_ctx=False), **extra_kwargs)
    assert out.rule_set_version == "custom_bundle_rules_v2.3.0"
    assert out.hypotheses["H1"].name == "Custom YAML Title H1"

    abstention_out = engine.run_hypothesis_engine(_make_input("q-metadata-abstention", missing_ctx=True), **extra_kwargs)
    assert abstention_out.rule_set_version == "custom_bundle_rules_v2.3.0"
    assert abstention_out.hypotheses["H1"].name == "Custom YAML Title H1"

    assert engine._resolve_hypothesis_ids(None) == list(engine.HYPOTHESIS_NAMES.keys())
    assert engine._resolve_hypothesis_title("H1", type("B", (), {"hypotheses": {"H1": {"title": "Mapping Title"}}})()) == "Mapping Title"
    assert engine._resolve_hypothesis_title("H1", {"H1": object()}) == engine.HYPOTHESIS_NAMES["H1"]
    assert engine._resolve_rule_set_version(type("B", (), {"governance": type("G", (), {"rule_set_id": "only_id", "version": ""})()})()) == "only_id"
    assert engine._resolve_rule_set_version(type("B", (), {"governance": type("G", (), {"rule_set_id": "", "version": "1.0"})()})()) == engine.RULE_SET_VERSION

def test_edge_branches_engine_and_rules_loader(tmp_path: Path, monkeypatch) -> None:
    import shutil
    from typing import get_args, get_origin
    import yaml
    from hypothesis_engine_v0_1 import engine
    import rules_loader

    repo_rules = Path(__file__).resolve().parents[1] / "rules"
    rules_copy = tmp_path / "rules_no_prec"
    shutil.copytree(repo_rules, rules_copy)
    conflicts_yaml = rules_copy / "conflicts.yaml"
    if conflicts_yaml.exists():
        data = yaml.safe_load(conflicts_yaml.read_text(encoding="utf-8")) or {}
        if isinstance(data, dict):
            data.pop("status_precedence", None)
            if isinstance(data.get("conflicts"), dict):
                data["conflicts"].pop("status_precedence", None)
            conflicts_yaml.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    bundle_no_prec = rules_loader.load_rules_bundle(rules_copy)
    assert bundle_no_prec is not None

    monkeypatch.setattr(engine, "_DEFAULT_RULES_BUNDLE", None)
    default_bundle = engine.get_default_rules_bundle(None)
    assert default_bundle is not None

    def _sample_val(ann: object, name: str) -> object:
        origin = get_origin(ann)
        if origin is not None:
            args = [a for a in get_args(ann) if a is not type(None)]
            if origin is list:
                return []
            if origin is dict:
                return {}
            if args:
                return _sample_val(args[0], name)
        if isinstance(ann, type) and hasattr(ann, "model_fields"):
            sub: dict[str, object] = {}
            for k, info in ann.model_fields.items():
                if info.is_required():
                    sub[k] = _sample_val(info.annotation, k)
            return ann(**sub)
        if ann is str:
            return f"v_{name}"
        if ann is int:
            return 1
        if ann is float:
            return 1.0
        if ann is bool:
            return False
        return f"v_{name}"

    inp_cls = engine.HypothesisEngineInput
    base_kwargs: dict[str, object] = {}
    for fname, finfo in inp_cls.model_fields.items():
        if finfo.is_required():
            base_kwargs[fname] = _sample_val(finfo.annotation, fname)
    base_kwargs["query_id"] = "q-edge-branches"
    base_kwargs["scenario"] = "edge_branch_test"
    if "observations" in inp_cls.model_fields:
        base_kwargs["observations"] = []

    res = engine.run_hypothesis_engine(inp_cls(**base_kwargs), default_bundle)
    assert res.query_id == "q-edge-branches"


def test_declarative_measurements_and_decision_status_policy(tmp_path: Path) -> None:
    from pathlib import Path as _Path
    import shutil
    from rules_loader import load_rules_bundle

    src_rules = _Path(__file__).resolve().parent.parent / "rules"
    dst_rules = tmp_path / "rules"
    shutil.copytree(src_rules, dst_rules)

    bundle = load_rules_bundle(dst_rules)
    assert len(bundle.discriminating_measurements) == 5
    assert bundle.discriminating_measurements[0].measurement_id == "M_CELL_COMPOSITION"
    assert bundle.decision_status_policy.non_separable_pair == ("H1", "H2")
    assert bundle.decision_status_policy.non_separable_status == "NON_EXCLUSIVE_NOT_SEPARABLE"


def test_declarative_parsers_defaults_and_validation_errors(tmp_path: Path) -> None:
    import shutil
    import pytest
    import yaml
    from rules_loader import RulesValidationError, load_rules_bundle

    base_rules = tmp_path / "rules_valid"
    shutil.copytree(Path(__file__).resolve().parent.parent / "rules", base_rules)

    # Remove optional keys to test default/None parser branches
    meas_path = base_rules / "measurements.yaml"
    meas_data = yaml.safe_load(meas_path.read_text(encoding="utf-8"))
    meas_data.pop("discriminating_measurements", None)
    meas_path.write_text(yaml.safe_dump(meas_data, sort_keys=False), encoding="utf-8")

    model_path = base_rules / "il6_hypoxia_macrophage.yaml"
    model_data = yaml.safe_load(model_path.read_text(encoding="utf-8"))
    model_data.pop("decision_status_policy", None)
    model_path.write_text(yaml.safe_dump(model_data, sort_keys=False), encoding="utf-8")

    bundle = load_rules_bundle(base_rules)
    assert bundle.discriminating_measurements == ()
    assert bundle.decision_status_policy.non_separable_pair == ("H1", "H2")

    # Non-list discriminating_measurements raises RulesValidationError
    bad_list_dir = tmp_path / "rules_bad_list"
    shutil.copytree(base_rules, bad_list_dir)
    bad_meas = yaml.safe_load((bad_list_dir / "measurements.yaml").read_text(encoding="utf-8"))
    bad_meas["discriminating_measurements"] = {"bad": "mapping"}
    (bad_list_dir / "measurements.yaml").write_text(yaml.safe_dump(bad_meas, sort_keys=False), encoding="utf-8")
    with pytest.raises(RulesValidationError, match="must be a list"):
        load_rules_bundle(bad_list_dir)

    # Duplicate measurement_id raises RulesValidationError
    dup_dir = tmp_path / "rules_dup_id"
    shutil.copytree(tmp_path / "rules_valid", dup_dir)
    src_meas = yaml.safe_load((Path(__file__).resolve().parent.parent / "rules" / "measurements.yaml").read_text(encoding="utf-8"))
    entries = src_meas["discriminating_measurements"]
    dup_meas = yaml.safe_load((dup_dir / "measurements.yaml").read_text(encoding="utf-8"))
    dup_meas["discriminating_measurements"] = [entries[0], {**entries[1], "measurement_id": entries[0]["measurement_id"]}]
    (dup_dir / "measurements.yaml").write_text(yaml.safe_dump(dup_meas, sort_keys=False), encoding="utf-8")
    with pytest.raises(RulesValidationError, match="Duplicate measurement_id"):
        load_rules_bundle(dup_dir)

    # Invalid non_separable_pair length raises RulesValidationError
    bad_pair_dir = tmp_path / "rules_bad_pair"
    shutil.copytree(base_rules, bad_pair_dir)
    bad_model = yaml.safe_load((bad_pair_dir / "il6_hypoxia_macrophage.yaml").read_text(encoding="utf-8"))
    bad_model["decision_status_policy"] = {"non_separable_pair": ["H1"]}
    (bad_pair_dir / "il6_hypoxia_macrophage.yaml").write_text(yaml.safe_dump(bad_model, sort_keys=False), encoding="utf-8")
    with pytest.raises(RulesValidationError, match="exactly 2 hypothesis IDs"):
        load_rules_bundle(bad_pair_dir)

def test_decision_status_policy_custom_hard_abstention_limitation():
    from rules_loader import DecisionStatusPolicySpec, _parse_decision_status_policy

    default_spec = DecisionStatusPolicySpec()
    assert default_spec.hard_abstention_limitation == (
        "Hard abstention triggered; hypothesis evaluation was not performed."
    )

    custom_msg = "Custom abstention limitation message from policy."
    parsed = _parse_decision_status_policy({"hard_abstention_limitation": custom_msg})
    assert parsed.hard_abstention_limitation == custom_msg

    import pytest
    from rules_loader import RulesValidationError

    with pytest.raises(RulesValidationError):
        _parse_decision_status_policy({"hard_abstention_limitation": "   "})


def test_resolve_rule_conflict_target_mode_honors_bundle_precedence():
    from types import SimpleNamespace
    from hypothesis_engine_v0_1.conflict_detector import resolve_rule_conflict_target_mode

    bundle = SimpleNamespace(
        target_mode_precedence=("weak_inference", "hard_abstention"),
        conflicts={
            "C_HARD": SimpleNamespace(target_mode="hard_abstention"),
            "C_WEAK": SimpleNamespace(target_mode="weak_inference"),
        },
    )
    assert resolve_rule_conflict_target_mode(bundle, ["C_HARD", "C_WEAK"]) == "weak_inference"

    fallback_bundle = SimpleNamespace(
        target_mode_precedence=(),
        conflicts={
            "C_HARD": SimpleNamespace(target_mode="hard_abstention"),
            "C_WEAK": SimpleNamespace(target_mode="weak_inference"),
        },
    )
    assert resolve_rule_conflict_target_mode(fallback_bundle, ["C_HARD", "C_WEAK"]) == "hard_abstention"
