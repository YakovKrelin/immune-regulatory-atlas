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
