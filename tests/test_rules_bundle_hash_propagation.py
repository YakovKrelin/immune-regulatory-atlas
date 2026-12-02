from __future__ import annotations

from pathlib import Path

from hypothesis_engine_v0_1.api import EvaluateAndRenderRequest, evaluate_and_render_route
from hypothesis_engine_v0_1.engine import run_hypothesis_engine
from hypothesis_engine_v0_1.ollama_renderer import render_with_ollama_guardrail
from hypothesis_engine_v0_1.renderer import RenderReportRequest, render_hypothesis_report
from hypothesis_engine_v0_1.schemas import (
    HypothesisEngineInput,
    MeasurementLevel,
    Observation,
    SignalDirection,
    TargetSpec,
)
from rules_loader import compute_rules_bundle_hash, load_rules_bundle


def _sample_engine_input() -> HypothesisEngineInput:
    return HypothesisEngineInput(
        query_id="Q_BUNDLE_HASH_001",
        target=TargetSpec(entity="IL6"),
        context={
            "cell_line_or_model": "THP1_macrophage",
            "oxygen_status": "hypoxia_1pct",
            "timepoint": "24h",
            "perturbation_type": "none",
            "bulk_cell_composition": "macrophage_only",
        },
        observations=[
            Observation(
                observation_id="OBS_1",
                entity="IL6",
                assay="bulk_rna",
                level=MeasurementLevel.MRNA,
                direction=SignalDirection.UP,
                source="SRC_1",
            ),
            Observation(
                observation_id="OBS_2",
                entity="HIF1A",
                assay="bulk_rna",
                level=MeasurementLevel.MRNA,
                direction=SignalDirection.UP,
                source="SRC_2",
            ),
        ],
    )


def test_rules_bundle_hash_propagates_across_engine_api_and_renderers() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    bundle = load_rules_bundle(repo_root / "rules")
    expected_hash = compute_rules_bundle_hash(bundle)
    assert isinstance(expected_hash, str) and len(expected_hash) == 64

    engine_in = _sample_engine_input()
    engine_out = run_hypothesis_engine(engine_in)
    assert engine_out.rules_bundle_hash == expected_hash

    report_res = render_hypothesis_report(
        RenderReportRequest(
            engine_input=engine_in,
            engine_output=engine_out,
        ),
        llm_client=None,
    )
    assert report_res.rules_bundle_hash == expected_hash
    assert expected_hash in report_res.markdown

    api_res = evaluate_and_render_route(
        EvaluateAndRenderRequest(
            engine_input=engine_in,
            strict_postprocess=False,
        ),
        llm_client=None,
    )
    assert api_res.rules_bundle_hash == expected_hash
    assert api_res.engine_output.rules_bundle_hash == expected_hash

    ollama_res = render_with_ollama_guardrail(
        query_id=engine_in.query_id,
        mode=engine_out.mode.value,
        context_summary="hypoxia_1pct macrophage_only",
        allowed_source_ids={"SRC_1", "SRC_2"},
        allowed_hypothesis_ids=set(engine_out.hypotheses.keys()),
        has_perturbation_evidence=False,
        rules_bundle_hash=expected_hash,
    )
    assert isinstance(ollama_res.used_fallback, bool)
    assert ollama_res.rules_bundle_hash == expected_hash

def test_rules_bundle_hash_differs_when_governance_version_changes(tmp_path: Path) -> None:
    import yaml
    from rules_loader import compute_rules_bundle_hash, load_rules_bundle

    repo_root = Path(__file__).resolve().parent.parent
    src_rules = repo_root / "rules"
    dst_rules = tmp_path / "rules"
    dst_rules.mkdir(parents=True, exist_ok=True)
    for item in src_rules.iterdir():
        if item.is_file():
            (dst_rules / item.name).write_bytes(item.read_bytes())

    base_bundle = load_rules_bundle(src_rules)
    mutated_bundle = load_rules_bundle(dst_rules)
    assert compute_rules_bundle_hash(base_bundle) == compute_rules_bundle_hash(mutated_bundle)

    gov_path = dst_rules / "il6_hypoxia_macrophage.yaml"
    if gov_path.exists():
        raw = yaml.safe_load(gov_path.read_text(encoding="utf-8"))
        if isinstance(raw, dict) and isinstance(raw.get("governance"), dict):
            raw["governance"]["version"] = "9.9.9"
            gov_path.write_text(yaml.safe_dump(raw, sort_keys=False), encoding="utf-8")
            changed_bundle = load_rules_bundle(dst_rules)
            assert compute_rules_bundle_hash(changed_bundle) != compute_rules_bundle_hash(base_bundle)
