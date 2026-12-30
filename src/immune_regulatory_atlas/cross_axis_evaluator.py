from __future__ import annotations

import json
from pathlib import Path
from typing import Any

try:
    import yaml
except ModuleNotFoundError:
    yaml = None

REQUIRED_CONTEXT_KEYS: tuple[str, ...] = (
    "organism",
    "cell_type",
    "order",
    "oxygen_level",
    "timepoint",
)


def is_missing_or_tbd(value: Any) -> bool:
    if value is None:
        return True
    text = str(value).strip()
    if not text:
        return True
    return text.upper().startswith("TBD")


def load_cross_axis_edges(yaml_path: str | Path) -> list[dict[str, Any]]:
    path = Path(yaml_path)
    raw = path.read_text(encoding="utf-8-sig")
    if yaml is not None:
        doc = yaml.safe_load(raw) or {}
    else:
        doc = json.loads(raw)
    edges = doc.get("cross_axis_edges") or []
    return [e for e in edges if isinstance(e, dict)]


def _match_context_entry(entry: dict[str, Any], context: dict[str, Any]) -> bool:
    order = context.get("order")
    if "order" in entry and entry["order"] is not None and entry["order"] != order:
        return False

    cell_type = context.get("cell_type")
    if "cell_type" in entry and entry["cell_type"] is not None and entry["cell_type"] != cell_type:
        return False

    organisms = entry.get("organism")
    org = context.get("organism")
    if organisms is not None and org is not None:
        allowed_orgs = organisms if isinstance(organisms, list) else [organisms]
        if org not in allowed_orgs:
            return False

    entry_ox = entry.get("oxygen_level")
    if entry_ox is not None and not is_missing_or_tbd(entry_ox):
        if str(context.get("oxygen_level")) != str(entry_ox):
            return False

    return True


def resolve_edge_policy(
    edges: list[dict[str, Any]],
    edge_id: str,
    context: dict[str, Any],
) -> dict[str, Any]:
    matched = next((e for e in edges if e.get("id") == edge_id), None)
    if matched is None:
        return {
            "found": False,
            "owner": "code",
            "matched_edge": None,
            "default_sign": "unknown",
            "default_on_sign": "hard_abstention",
            "sign": "unknown",
            "on_sign": "hard_abstention",
            "shared_markers": [],
            "confidence_cap": "min_axis_confidence",
        }

    default_sign = str(matched.get("default_sign") or "unknown")
    default_on_sign = str(matched.get("default_on_sign") or "hard_abstention")
    policy = matched.get("shared_marker_policy") or {}
    confidence_cap = str(policy.get("confidence_cap") or "min_axis_confidence")
    shared_markers = [str(m) for m in (matched.get("shared_markers") or [])]

    sign = default_sign
    on_sign = default_on_sign
    for entry in matched.get("sign_by_context") or []:
        if isinstance(entry, dict) and _match_context_entry(entry, context):
            sign = str(entry.get("sign") or default_sign)
            on_sign = str(entry.get("on_sign") or default_on_sign)
            break

    if sign == "unknown":
        on_sign = "hard_abstention"

    raw_owner = str(matched.get("owner") or "").strip().lower()
    owner = raw_owner if raw_owner in {"yaml", "code"} else "code"

    return {
        "found": True,
        "owner": owner,
        "matched_edge": str(matched.get("id") or edge_id),
        "default_sign": default_sign,
        "default_on_sign": default_on_sign,
        "sign": sign,
        "on_sign": on_sign,
        "shared_markers": shared_markers,
        "confidence_cap": confidence_cap,
    }


def evaluate_case_with_yaml(case: dict[str, Any], edges: list[dict[str, Any]]) -> dict[str, Any]:
    ctx = case.get("context") or {}
    modes = case.get("axis_modes") or {}
    observations = case.get("observations") or []
    edge_id = str(case.get("edge_id") or "")

    if any(is_missing_or_tbd(ctx.get(k)) for k in REQUIRED_CONTEXT_KEYS):
        return {"outcome": "abstention", "definitive": False, "reason": "missing_or_tbd_context"}

    if any(m == "HARD_ABSTENTION" for m in modes.values()):
        return {"outcome": "abstention", "definitive": False, "reason": "axis_hard_abstention"}

    if not all(m == "CONDITIONAL_INFERENCE" for m in modes.values()):
        return {"outcome": "abstention", "definitive": False, "reason": "axes_not_both_conditional"}

    ox_raw = str(ctx.get("oxygen_level") or "").strip().rstrip("%")
    try:
        ox_val = float(ox_raw)
    except ValueError:
        ox_val = None

    order = str(ctx.get("order") or "")
    if "HYPOXIA" in edge_id and ox_val is not None and ox_val > 10.0 and "LPS_then_hypoxia" not in order:
        return {"outcome": "abstention", "definitive": False, "reason": "normoxia_mismatch_for_hypoxia_edge"}

    policy_info = resolve_edge_policy(edges, edge_id, ctx)

    if "EDGE_HYPOXIA__INFLAMMATION__IL6_ORDER" in edge_id and order != "hypoxia_then_LPS":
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

    if policy_info["found"] and policy_info["sign"] == "unknown":
        return {"outcome": "abstention", "definitive": False, "reason": "edge_sign_unknown_from_yaml_policy"}

    return {"outcome": "edge_triggered", "definitive": True, "reason": "conditions_and_guards_satisfied"}


def run_benchmark(yaml_path: str | Path, cases_path: str | Path) -> dict[str, Any]:
    edges = load_cross_axis_edges(yaml_path)
    payload = json.loads(Path(cases_path).read_text(encoding="utf-8-sig"))
    cases = payload.get("cases") or []

    exact = 0
    false_definitive = 0
    parity_records: list[dict[str, Any]] = []
    for idx, c in enumerate(cases):
        res = evaluate_case_with_yaml(c, edges)
        policy_info = resolve_edge_policy(edges, str(c.get("edge_id") or ""), c.get("context") or {})
        expected = c.get("expected_outcome")
        if res["outcome"] == expected:
            exact += 1
        if res["definitive"] and expected != "edge_triggered":
            false_definitive += 1
        parity_records.append(
            {
                "id": str(c.get("id") or c.get("case_id") or f"idx_{idx}"),
                "edge_id": str(c.get("edge_id") or ""),
                "outcome": res["outcome"],
                "verdict": res["outcome"],
                "reason": res["reason"],
                "matched_edge": policy_info.get("matched_edge") or "none",
                "owner": policy_info.get("owner") or "code",
            }
        )

    return {
        "module_path": str(Path(__file__).resolve()),
        "loaded_edges_count": len(edges),
        "total_cases": len(cases),
        "exact_matches": exact,
        "false_definitive_claims": false_definitive,
        "parity_records": parity_records,
    }


if __name__ == "__main__":
    import sys

    summary = run_benchmark(sys.argv[1], sys.argv[2])
    print(json.dumps(summary, indent=2, ensure_ascii=False))
