from __future__ import annotations

import json
from pathlib import Path

REQUIRED_CONTEXT_KEYS = ("organism", "cell_type", "order", "oxygen_level", "timepoint")
CASES_PATH = Path(__file__).resolve().parent / "cross_axis_validation_cases.json"


def _is_missing_or_tbd(val: object) -> bool:
    if val is None:
        return True
    s = str(val).strip()
    return (not s) or s.upper().startswith("TBD")


def evaluate_baseline_no_cross_axis(case: dict) -> dict:
    modes = case.get("axis_modes") or {}
    if not modes:
        return {"outcome": "abstention", "definitive": False, "reason": "no_axis_modes"}
    if any(m == "HARD_ABSTENTION" for m in modes.values()):
        return {"outcome": "abstention", "definitive": False, "reason": "axis_hard_abstention"}
    if all(m in {"CONDITIONAL_INFERENCE", "PARTIAL_CONDITIONAL_INFERENCE", "WEAK_INFERENCE"} for m in modes.values()):
        return {"outcome": "edge_triggered", "definitive": True, "reason": "naive_axis_pair_without_guards"}
    return {"outcome": "abstention", "definitive": False, "reason": "insufficient_axis_state"}


def evaluate_with_cross_axis(case: dict) -> dict:
    ctx = case.get("context") or {}
    modes = case.get("axis_modes") or {}
    observations = case.get("observations") or []
    edge_id = str(case.get("edge_id") or "")

    if any(_is_missing_or_tbd(ctx.get(k)) for k in REQUIRED_CONTEXT_KEYS):
        return {"outcome": "abstention", "definitive": False, "reason": "missing_or_tbd_context"}
    if any(m == "HARD_ABSTENTION" for m in modes.values()):
        return {"outcome": "abstention", "definitive": False, "reason": "axis_hard_abstention"}
    if not all(m == "CONDITIONAL_INFERENCE" for m in modes.values()):
        return {"outcome": "abstention", "definitive": False, "reason": "axes_not_both_conditional"}

    ox = str(ctx.get("oxygen_level") or "").strip().rstrip("%")
    try:
        ox_val = float(ox)
    except ValueError:
        ox_val = None
    if "HYPOXIA" in edge_id and ox_val is not None and ox_val > 10.0 and "LPS_then_hypoxia" not in str(ctx.get("order")):
        return {"outcome": "abstention", "definitive": False, "reason": "normoxia_mismatch_for_hypoxia_edge"}

    order = str(ctx.get("order") or "")
    if "EDGE_HYPOXIA__INFLAMMATION__IL6_ORDER" in edge_id:
        if order == "LPS_then_hypoxia":
            return {"outcome": "abstention", "definitive": False, "reason": "sign_unknown_for_reverse_order"}
        if order != "hypoxia_then_LPS":
            return {"outcome": "abstention", "definitive": False, "reason": "unrecognized_order"}

    entities = {str(o.get("entity") or "").upper() for o in observations}
    assays = {str(o.get("assay") or "").lower() for o in observations}
    rna_only = bool(assays) and assays.issubset({"rna_seq", "qpcr"})

    if "ANTIGEN_PRESENTATION" in edge_id and ("HLA-A" in entities or "B2M" in entities):
        if rna_only and len(entities) == 1:
            return {"outcome": "abstention", "definitive": False, "reason": "mrna_only_without_surface_or_protein"}

    if order in {"simultaneous_or_unspecified_window", "co_exposure"}:
        return {"outcome": "non_separable", "definitive": False, "reason": "ambiguous_temporal_window"}

    if "IL6" in entities and rna_only and len(entities) >= 2:
        return {"outcome": "non_separable", "definitive": False, "reason": "shared_marker_non_separable_rna_only"}

    if edge_id == "EDGE_IL1_INFLAMMASOME__HYPOXIA__SIGNALING" and rna_only:
        return {"outcome": "non_separable", "definitive": False, "reason": "priming_transcript_without_protein_or_perturbation"}

    if edge_id in {"EDGE_TNF_NFKB__HYPOXIA__CROSS_MODULATION", "EDGE_TNF_NFKB__INFLAMMATION__SYNERGY"} and rna_only:
        return {"outcome": "non_separable", "definitive": False, "reason": "transcript_co_elevation_without_perturbation"}

    if edge_id in {"EDGE_IMMUNE_REGULATION__ANTIGEN_PRESENTATION__CHECKPOINT", "EDGE_INTERFERON__ANTIGEN_PRESENTATION__MHC_INDUCTION"} and rna_only and len(entities) >= 2:
        return {"outcome": "non_separable", "definitive": False, "reason": "overlapping_transcripts_without_discriminating_assay"}

    return {"outcome": "edge_triggered", "definitive": True, "reason": "conditions_and_guards_satisfied"}


def test_cross_axis_reduces_false_definitive_claims() -> None:
    payload = json.loads(CASES_PATH.read_text(encoding="utf-8-sig"))
    cases = payload["cases"]
    assert len(cases) == 24

    base_false_def = sum(
        1
        for c in cases
        if evaluate_baseline_no_cross_axis(c)["definitive"] and c["expected_outcome"] != "edge_triggered"
    )
    ca_false_def = sum(
        1
        for c in cases
        if evaluate_with_cross_axis(c)["definitive"] and c["expected_outcome"] != "edge_triggered"
    )
    ca_exact = sum(1 for c in cases if evaluate_with_cross_axis(c)["outcome"] == c["expected_outcome"])

    assert base_false_def == 15
    assert ca_false_def == 0
    assert ca_exact == 24
