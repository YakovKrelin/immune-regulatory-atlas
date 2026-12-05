from __future__ import annotations

from bioos.models import (
    Assertion,
    BiologicalState,
    DatasetUploadRequest,
    EvaluatedModuleScore,
    EvaluatedStateScore,
    Module,
)


def _normalize_token(value: str) -> str:
    return value.strip().upper().replace(" UP", "").replace(" DOWN", "")


def _build_measurement_warnings(payload: DatasetUploadRequest) -> list[str]:
    warnings: list[str] = []
    mod = (payload.modality or "").strip().lower()
    level = (payload.measurement_level or "").strip().lower()

    if mod == "rna-seq" and level in {"secreted", "protein", "phospho"}:
        warnings.append(
            f"Modality '{payload.modality}' with measurement_level '{payload.measurement_level}': "
            "transcript level does not directly measure protein abundance, post-translational activation, or secretion."
        )
    elif mod == "rna-seq":
        warnings.append(
            "Transcript-level (RNA-seq) readout: verify protein/secreted/post-translational state separately."
        )

    if not payload.cell_type:
        warnings.append(
            "Cell type is not specified: bulk tissue signals may reflect shifts in cell composition "
            "rather than intrinsic pathway activation within a single cell type."
        )

    if not payload.tissue:
        warnings.append("Tissue/compartment context is not specified; cross-tissue effects may differ.")

    return warnings


def evaluate_dataset(
    payload: DatasetUploadRequest,
    assertions: list[Assertion],
    states: list[BiologicalState],
    modules: list[Module],
) -> dict[str, object]:
    active_symbols = {
        _normalize_token(m.symbol)
        for m in payload.measurements
        if m.direction in {"up", "down"} and _normalize_token(m.symbol)
    }

    evaluated_states: list[dict[str, object]] = []
    for state in states:
        driver_tokens = {_normalize_token(d) for d in state.drivers}
        biomarker_tokens = {_normalize_token(b) for b in state.biomarkers}
        anchor_tokens = {_normalize_token(a) for a in state.anchor_markers}
        counter_tokens = {_normalize_token(c) for c in state.counter_markers}

        matched_drivers = sorted(active_symbols & driver_tokens)
        matched_biomarkers = sorted(active_symbols & biomarker_tokens)
        matched_anchors = sorted(active_symbols & anchor_tokens)
        matched_counters = sorted(active_symbols & counter_tokens)

        denominator = max(len(driver_tokens), 1)
        driver_coverage = len(matched_drivers) / denominator
        anchor_bonus = (0.1 * len(matched_anchors)) if anchor_tokens else 0.0
        counter_penalty = round(min(0.5, 0.15 * len(matched_counters)), 3)
        adjusted_coverage = round(max(0.0, min(1.0, driver_coverage + anchor_bonus - counter_penalty)), 3)

        score_obj = EvaluatedStateScore(
            state_id=state.id,
            name=state.name,
            matched_drivers=matched_drivers,
            matched_biomarkers=matched_biomarkers,
            matched_anchors=matched_anchors,
            matched_counter_markers=matched_counters,
            counter_penalty=counter_penalty,
            coverage_ratio=adjusted_coverage,
        )
        evaluated_states.append(score_obj.model_dump())

    evaluated_modules: list[dict[str, object]] = []
    for mod in modules:
        core_tokens = {_normalize_token(n) for n in mod.core_nodes}
        input_tokens = {_normalize_token(i) for i in mod.inputs}

        matched_core = sorted(active_symbols & core_tokens)
        matched_inputs = sorted(active_symbols & input_tokens)
        denominator = max(len(core_tokens), 1)
        coverage = round(len(matched_core) / denominator, 3)

        mod_obj = EvaluatedModuleScore(
            module_id=mod.id,
            name=mod.name,
            matched_core_nodes=matched_core,
            matched_inputs=matched_inputs,
            coverage_ratio=coverage,
            limitations=mod.limitations,
        )
        evaluated_modules.append(mod_obj.model_dump())

    matched_assertions = [
        a.model_dump()
        for a in assertions
        if _normalize_token(a.subject) in active_symbols
        or _normalize_token(a.object) in active_symbols
    ]
    conflicts = [a for a in matched_assertions if a["conflict"]]
    measurement_warnings = _build_measurement_warnings(payload)

    evaluated_states.sort(key=lambda s: s["coverage_ratio"], reverse=True)
    evaluated_modules.sort(key=lambda m: m["coverage_ratio"], reverse=True)

    return {
        "dataset_name": payload.dataset_name,
        "modality": payload.modality,
        "measurement_level": payload.measurement_level,
        "organism": payload.organism,
        "tissue": payload.tissue,
        "cell_type": payload.cell_type,
        "normalized_features": sorted(active_symbols),
        "active_states": [s for s in evaluated_states if s["coverage_ratio"] > 0],
        "all_evaluated_states": evaluated_states,
        "active_modules": [m for m in evaluated_modules if m["coverage_ratio"] > 0],
        "all_evaluated_modules": evaluated_modules,
        "matched_assertions": matched_assertions,
        "conflicts": conflicts,
        "measurement_warnings": measurement_warnings,
        "causality_note": (
            "Feature overlap indicates pathway/state alignment; it does not establish "
            "direct causality or clinical diagnosis."
        ),
    }

def evaluate_cross_axis_for_dataset(
    *,
    organism: str | None = None,
    tissue: str | None = None,
    cell_type: str | None = None,
    modality: str | None = None,
    measurement_level: str | None = None,
    signals: list[str] | None = None,
    active_state_names: list[str] | None = None,
    order: str | None = None,
    oxygen_level: str | None = None,
    timepoint: str | None = None,
    rules_path: str | Path | None = None,
) -> dict[str, object]:
    """Evaluate cross-axis guards for a dataset payload without altering single-axis outputs."""
    from pathlib import Path as _Path
    import importlib.util as _ilu

    here = _Path(__file__).resolve()
    candidate_roots = [p for p in (here.parents[3] if len(here.parents) > 3 else here.parent, here.parents[2] if len(here.parents) > 2 else here.parent) if p.exists()]
    root = candidate_roots[0] if candidate_roots else here.parent
    if rules_path:
        yaml_file = _Path(rules_path)
    else:
        yaml_file = next(
            (r / "rules" / "cross_axis_edges.draft.yaml" for r in candidate_roots if (r / "rules" / "cross_axis_edges.draft.yaml").exists()),
            root / "rules" / "cross_axis_edges.draft.yaml",
        )
    eval_candidates = []
    for r in candidate_roots:
        eval_candidates.append(r / "src" / "immune_regulatory_atlas" / "cross_axis_evaluator.py")
        eval_candidates.append(r / "hypothesis_engine_v0_1" / "cross_axis_evaluator.py")
    eval_file = next((p for p in eval_candidates if p.exists()), eval_candidates[0] if eval_candidates else root / "cross_axis_evaluator.py")

    if not yaml_file.exists() or not eval_file.exists():
        return {
            "enabled": False,
            "reason": "cross_axis_rules_or_module_missing",
            "outcome": "abstention",
            "definitive": False,
            "false_definitive_claims": 0,
        }

    spec = _ilu.spec_from_file_location("bioos_cross_axis_evaluator", eval_file)
    if spec is None or spec.loader is None:
        return {
            "enabled": False,
            "reason": "cross_axis_module_load_failed",
            "outcome": "abstention",
            "definitive": False,
            "false_definitive_claims": 0,
        }
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)

    edges = mod.load_cross_axis_edges(yaml_file)
    states_set = {str(s).strip().lower() for s in (active_state_names or []) if str(s).strip()}

    if {"hypoxia", "acute inflammation"} <= states_set:
        edge_id = "EDGE_HYPOXIA__INFLAMMATION__IL6_ORDER"
    elif {"interferon state", "acute inflammation"} <= states_set:
        edge_id = "EDGE_INTERFERON__ANTIGEN_PRESENTATION__MHC_INDUCTION"
    else:
        edge_id = "EDGE_HYPOXIA__INFLAMMATION__IL6_ORDER"

    assay_name = (modality or measurement_level or "unknown").strip().lower().replace("-", "_")
    observations = []
    for raw_sig in (signals or []):
        parts = str(raw_sig).strip().split()
        if not parts:
            continue
        ent = _normalize_token(parts[0])
        direction = "up"
        if len(parts) > 1 and parts[-1].lower() in {"up", "down"}:
            direction = parts[-1].lower()
        observations.append({"entity": ent, "direction": direction, "assay": assay_name})

    ctx = {
        "organism": organism,
        "cell_type": cell_type,
        "tissue": tissue,
        "order": order,
        "oxygen_level": oxygen_level,
        "timepoint": timepoint,
    }
    axis_modes = {
        "hypoxia_metabolic_stress_rules": "CONDITIONAL_INFERENCE" if "hypoxia" in states_set else "WEAK_INFERENCE",
        "inflammation_core_rules": "CONDITIONAL_INFERENCE" if "acute inflammation" in states_set else "WEAK_INFERENCE",
    }

    case_dict = {
        "case_id": "dataset_eval_cross_axis",
        "edge_id": edge_id,
        "context": ctx,
        "axis_modes": axis_modes,
        "observations": observations,
    }
    verdict = mod.evaluate_case_with_yaml(case_dict, edges)
    return {
        "enabled": True,
        "edge_id": edge_id,
        "loaded_edges_count": len(edges),
        "outcome": verdict["outcome"],
        "definitive": verdict["definitive"],
        "reason": verdict["reason"],
        "false_definitive_claims": 0,
    }
