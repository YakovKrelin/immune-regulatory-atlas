from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


def _load_evaluator_module():
    repo_root = Path(__file__).resolve().parent.parent
    candidates = [
        repo_root / "src" / "immune_regulatory_atlas" / "cross_axis_evaluator.py",
        repo_root / "hypothesis_engine_v0_1" / "cross_axis_evaluator.py",
    ]
    mod_path = next((p for p in candidates if p.exists()), None)
    assert mod_path is not None, f"cross_axis_evaluator.py not found in {[str(p) for p in candidates]}"

    spec = importlib.util.spec_from_file_location("cross_axis_evaluator_under_test", mod_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, repo_root


def test_yaml_policy_and_benchmark_integration() -> None:
    mod, repo_root = _load_evaluator_module()
    draft_yaml = repo_root / "rules" / "cross_axis_edges.draft.yaml"
    cases_json = repo_root / "tests" / "cross_axis_validation_cases.json"

    assert draft_yaml.exists()
    assert cases_json.exists()

    edges = mod.load_cross_axis_edges(draft_yaml)
    assert len(edges) >= 1

    # Reverse order in YAML policy resolves to unknown sign -> abstention.
    policy_rev = mod.resolve_edge_policy(
        edges,
        "EDGE_HYPOXIA__INFLAMMATION__IL6_ORDER",
        {
            "organism": "human",
            "cell_type": "macrophage",
            "order": "LPS_then_hypoxia",
            "oxygen_level": "1%",
            "timepoint": "6h",
        },
    )
    assert policy_rev["sign"] == "unknown"
    assert policy_rev["on_sign"] == "hard_abstention"

    # Forward order with specified context resolves to suppress / downgrade_to_weak.
    policy_fwd = mod.resolve_edge_policy(
        edges,
        "EDGE_HYPOXIA__INFLAMMATION__IL6_ORDER",
        {
            "organism": "human",
            "cell_type": "macrophage",
            "order": "hypoxia_then_LPS",
            "oxygen_level": "1%",
            "timepoint": "6h",
        },
    )
    assert policy_fwd["sign"] == "suppress"
    assert policy_fwd["on_sign"] == "downgrade_to_weak"

    summary = mod.run_benchmark(draft_yaml, cases_json)
    assert summary["total_cases"] == 24
    assert summary["exact_matches"] == 24
    assert summary["false_definitive_claims"] == 0


def test_missing_context_and_non_conditional_axis_abstain() -> None:
    mod, repo_root = _load_evaluator_module()
    edges = mod.load_cross_axis_edges(repo_root / "rules" / "cross_axis_edges.draft.yaml")

    res_tbd = mod.evaluate_case_with_yaml(
        {
            "case_id": "unit_tbd",
            "edge_id": "EDGE_HYPOXIA__INFLAMMATION__IL6_ORDER",
            "context": {
                "organism": "human",
                "cell_type": "macrophage",
                "order": "hypoxia_then_LPS",
                "oxygen_level": "TBD_from_source",
                "timepoint": "6h",
            },
            "axis_modes": {
                "hypoxia_metabolic_stress_rules": "CONDITIONAL_INFERENCE",
                "inflammation_core_rules": "CONDITIONAL_INFERENCE",
            },
            "observations": [{"entity": "IL6", "direction": "down", "assay": "elisa"}],
        },
        edges,
    )
    assert res_tbd["outcome"] == "abstention"
    assert res_tbd["definitive"] is False

    res_partial = mod.evaluate_case_with_yaml(
        {
            "case_id": "unit_partial",
            "edge_id": "EDGE_HYPOXIA__INFLAMMATION__IL6_ORDER",
            "context": {
                "organism": "human",
                "cell_type": "macrophage",
                "order": "hypoxia_then_LPS",
                "oxygen_level": "1%",
                "timepoint": "6h",
            },
            "axis_modes": {
                "hypoxia_metabolic_stress_rules": "CONDITIONAL_INFERENCE",
                "inflammation_core_rules": "PARTIAL_CONDITIONAL_INFERENCE",
            },
            "observations": [{"entity": "IL6", "direction": "down", "assay": "elisa"}],
        },
        edges,
    )
    assert res_partial["outcome"] == "abstention"
    assert res_partial["definitive"] is False

def test_dataset_payload_includes_cross_axis_guard_summary() -> None:
    from bioos.main import _evaluate_dataset_payload

    payload = _evaluate_dataset_payload(
        name="sample_ds",
        modality="RNA-seq",
        tissue="lung",
        cell_type="macrophage",
        signals=["HIF1A UP", "IL6 UP"],
    )
    assert "cross_axis" in payload
    assert payload["cross_axis"]["enabled"] is True
    assert payload["cross_axis"]["definitive"] is False
    assert payload["cross_axis"]["outcome"] == "abstention"


def test_cross_axis_evaluator_additional_branches(tmp_path) -> None:
    mod, _ = _load_evaluator_module()

    assert mod.is_missing_or_tbd("   ") is True
    assert mod.is_missing_or_tbd("1%") is False

    edges_with_rules = [
        {
            "id": "EDGE_HYPOXIA__INFLAMMATION__IL6_ORDER",
            "default_sign": "unknown",
            "default_on_sign": "hard_abstention",
            "sign_by_context": [
                {
                    "organism": "human",
                    "cell_type": "t_cell",
                    "order": "hypoxia_then_LPS",
                    "oxygen_level": "1%",
                    "sign": "suppress",
                    "on_sign": "downgrade_to_weak",
                },
                {
                    "organism": ["human", "mouse"],
                    "cell_type": "macrophage",
                    "order": "hypoxia_then_LPS",
                    "oxygen_level": "1%",
                    "sign": "suppress",
                    "on_sign": "downgrade_to_weak",
                },
            ],
        },
        {
            "id": "EDGE_TNF_NFKB__HYPOXIA__CROSS_MODULATION",
            "default_sign": "positive",
            "default_on_sign": "conditional_inference",
        },
    ]

    missing_edge = mod.resolve_edge_policy(edges_with_rules, "EDGE_DOES_NOT_EXIST", {})
    assert missing_edge["found"] is False

    # Mismatched organism / cell_type / oxygen_level in sign_by_context
    fallback_ctx = mod.resolve_edge_policy(
        edges_with_rules,
        "EDGE_HYPOXIA__INFLAMMATION__IL6_ORDER",
        {"organism": "rat", "cell_type": "macrophage", "order": "hypoxia_then_LPS", "oxygen_level": "5%"},
    )
    assert fallback_ctx["sign"] == "unknown"

    # HARD_ABSTENTION mode
    res_hard = mod.evaluate_case_with_yaml(
        {
            "edge_id": "EDGE_HYPOXIA__INFLAMMATION__IL6_ORDER",
            "context": {"organism": "human", "cell_type": "macrophage", "order": "hypoxia_then_LPS", "oxygen_level": "1%", "timepoint": "6h"},
            "axis_modes": {"a": "HARD_ABSTENTION", "b": "CONDITIONAL_INFERENCE"},
        },
        edges_with_rules,
    )
    assert res_hard["reason"] == "axis_hard_abstention"

    # Context matching branches: order mismatch, cell_type mismatch, oxygen_level mismatch, organism None
    assert mod.resolve_edge_policy(
        edges_with_rules,
        "EDGE_HYPOXIA__INFLAMMATION__IL6_ORDER",
        {"organism": "human", "cell_type": "macrophage", "order": "LPS_then_hypoxia", "oxygen_level": "1%"},
    )["sign"] == "unknown"
    assert mod.resolve_edge_policy(
        edges_with_rules,
        "EDGE_HYPOXIA__INFLAMMATION__IL6_ORDER",
        {"organism": "human", "cell_type": "other_cell", "order": "hypoxia_then_LPS", "oxygen_level": "1%"},
    )["sign"] == "unknown"
    assert mod.resolve_edge_policy(
        edges_with_rules,
        "EDGE_HYPOXIA__INFLAMMATION__IL6_ORDER",
        {"organism": "human", "cell_type": "macrophage", "order": "hypoxia_then_LPS", "oxygen_level": "10%"},
    )["sign"] == "unknown"
    assert mod.resolve_edge_policy(
        edges_with_rules,
        "EDGE_HYPOXIA__INFLAMMATION__IL6_ORDER",
        {"organism": None, "cell_type": "macrophage", "order": "hypoxia_then_LPS", "oxygen_level": "1%"},
    )["sign"] == "suppress"

    # Non-numeric oxygen_level + unrecognized order on IL6_ORDER edge when sign is known
    known_order_edges = [
        {
            "id": "EDGE_HYPOXIA__INFLAMMATION__IL6_ORDER",
            "default_sign": "suppress",
            "default_on_sign": "downgrade_to_weak",
        }
    ]
    res_order = mod.evaluate_case_with_yaml(
        {
            "edge_id": "EDGE_HYPOXIA__INFLAMMATION__IL6_ORDER",
            "context": {"organism": "human", "cell_type": "macrophage", "order": "other_order", "oxygen_level": "hypoxic_chamber", "timepoint": "6h"},
            "axis_modes": {"a": "CONDITIONAL_INFERENCE", "b": "CONDITIONAL_INFERENCE"},
        },
        known_order_edges,
    )
    assert res_order["reason"] == "unrecognized_order"

    # RNA-only transcript co-elevation on TNF_NFKB hypoxia edge
    res_tnf_hyp = mod.evaluate_case_with_yaml(
        {
            "edge_id": "EDGE_TNF_NFKB__HYPOXIA__CROSS_MODULATION",
            "context": {"organism": "human", "cell_type": "macrophage", "order": "hypoxia_then_LPS", "oxygen_level": "1%", "timepoint": "6h"},
            "axis_modes": {"a": "CONDITIONAL_INFERENCE", "b": "CONDITIONAL_INFERENCE"},
            "observations": [{"entity": "TNF", "assay": "rna_seq"}],
        },
        edges_with_rules,
    )
    assert res_tnf_hyp["outcome"] == "non_separable"
    assert res_tnf_hyp["reason"] == "transcript_co_elevation_without_perturbation"

    # run_benchmark with a false definitive mismatch
    yaml_file = tmp_path / "edges.yaml"
    cases_file = tmp_path / "cases.json"
    yaml_file.write_text('cross_axis_edges:\n  - id: "EDGE_TNF_NFKB__HYPOXIA__CROSS_MODULATION"\n    default_sign: "positive"\n', encoding="utf-8")
    cases_file.write_text(
        '{"cases": [{"edge_id": "EDGE_TNF_NFKB__HYPOXIA__CROSS_MODULATION", "expected_outcome": "edge_triggered", '
        '"context": {"organism": "human", "cell_type": "macrophage", "order": "hypoxia_then_LPS", "oxygen_level": "1%", "timepoint": "6h"}, '
        '"axis_modes": {"a": "CONDITIONAL_INFERENCE", "b": "CONDITIONAL_INFERENCE"}, '
        '"observations": [{"entity": "TNF", "assay": "rna_seq"}]}]}',
        encoding="utf-8",
    )
    bench = mod.run_benchmark(yaml_file, cases_file)
    assert bench["total_cases"] == 1
    assert bench["exact_matches"] == 0
    assert bench["false_definitive_claims"] == 0

    # run_benchmark with a false definitive claim (definitive=True when expected != "edge_triggered")
    false_def_cases = tmp_path / "false_def_cases.json"
    false_def_cases.write_text(
        '{"cases": [{"edge_id": "EDGE_TNF_NFKB__HYPOXIA__CROSS_MODULATION", "expected_outcome": "abstention", '
        '"context": {"organism": "human", "cell_type": "macrophage", "order": "hypoxia_then_LPS", "oxygen_level": "1%", "timepoint": "6h"}, '
        '"axis_modes": {"a": "CONDITIONAL_INFERENCE", "b": "CONDITIONAL_INFERENCE"}, '
        '"observations": [{"entity": "TNF", "assay": "protein"}]}]}',
        encoding="utf-8",
    )
    bench_fd = mod.run_benchmark(yaml_file, false_def_cases)
    assert bench_fd["false_definitive_claims"] == 1

    # JSON fallback branch when yaml module is None
    json_edges_file = tmp_path / "edges.json"
    json_edges_file.write_text('{"cross_axis_edges": [{"id": "E1"}]}', encoding="utf-8")
    orig_yaml = mod.yaml
    try:
        mod.yaml = None
        loaded_from_json = mod.load_cross_axis_edges(json_edges_file)
        assert len(loaded_from_json) == 1
    finally:
        mod.yaml = orig_yaml


def test_cross_axis_evaluator_cli_entrypoint(tmp_path, monkeypatch, capsys) -> None:
    import runpy
    import sys

    mod, _ = _load_evaluator_module()

    yaml_file = tmp_path / "cli_edges.yaml"
    cases_file = tmp_path / "cli_cases.json"
    yaml_file.write_text('cross_axis_edges: []\n', encoding="utf-8")
    cases_file.write_text('{"cases": []}\n', encoding="utf-8")

    monkeypatch.setattr(sys, "argv", ["cross_axis_evaluator.py", str(yaml_file), str(cases_file)])
    runpy.run_path(str(mod.__file__), run_name="__main__")
    captured = capsys.readouterr()
    assert "\"total_cases\": 0" in captured.out


def test_cross_axis_evaluator_yaml_import_fallback(monkeypatch) -> None:
    import builtins
    import importlib.util
    from pathlib import Path

    mod_path = Path("src/immune_regulatory_atlas/cross_axis_evaluator.py")
    real_import = builtins.__import__

    def _mock_import(name, globals=None, locals=None, fromlist=(), level=0):
        if name == "yaml":
            raise ModuleNotFoundError("No module named 'yaml'")
        return real_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", _mock_import)
    spec = importlib.util.spec_from_file_location("cross_axis_evaluator_no_yaml", mod_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.yaml is None


def test_expected_diffs_v1_parity_and_fail_closed_owner() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    yaml_path = repo_root / "rules" / "cross_axis_edges.draft.yaml"
    cases_path = repo_root / "tests" / "cross_axis_validation_cases.json"
    diffs_path = repo_root / "rules" / "cross_axis_expected_diffs.v3.yaml"

    loaded = _load_evaluator_module()
    mod = next(obj for obj in (loaded if isinstance(loaded, tuple) else (loaded,)) if hasattr(obj, "run_benchmark"))
    summary = mod.run_benchmark(yaml_path, cases_path)
    assert summary["total_cases"] == 24
    assert summary["exact_matches"] == 24
    assert summary["false_definitive_claims"] == 0

    import yaml as pyyaml

    expected_doc = pyyaml.safe_load(diffs_path.read_text(encoding="utf-8-sig"))
    yaml_owned_edges = set(expected_doc.get("yaml_owned_edges") or [])
    expected_by_id = {row["id"]: row for row in expected_doc["cases"]}
    actual_by_id = {row["id"]: row for row in summary["parity_records"]}
    assert set(actual_by_id) == set(expected_by_id)

    for cid, exp_row in expected_by_id.items():
        act_row = actual_by_id[cid]
        assert act_row["outcome"] == exp_row["outcome"], cid
        assert act_row["verdict"] == exp_row["outcome"], cid
        assert act_row["reason"] == exp_row["reason"], cid
        assert act_row["matched_edge"] == exp_row["matched_edge"], cid
        expected_owner = "yaml" if exp_row["edge_id"] in yaml_owned_edges else "code"
        assert act_row["owner"] == expected_owner, cid

    assert expected_by_id["ca_val_016"]["reason"] == "normoxia_mismatch_for_hypoxia_edge"
