"""Fixture-backed analyzer for Knowledge Gaps across Phase 5 discovery domains."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

KNOWLEDGE_GAP_FIXTURES: List[Dict[str, Any]] = [
    {
        "snapshot_id": "gap-hypoxia-perturb-datasets",
        "axis_id": "hypoxia_cell_composition_integration",
        "missing_domains": ["clinical_trials_results", "secreted_protein_perturbation"],
        "priority_score": 0.88,
        "recommendation": "Prioritize single-cell/secreted cytokine readouts paired with HIF blockade.",
    },
    {
        "snapshot_id": "gap-tnf-il1-reproducibility",
        "axis_id": "inflammation_tnf_il1_integration",
        "missing_domains": ["independent_replication", "patents_freedom_to_operate"],
        "priority_score": 0.74,
        "recommendation": "Verify cross-cohort replication before elevating to causal claim.",
    },
    {
        "snapshot_id": "gap-interferon-tme-timing",
        "axis_id": "immune_regulation_tumor_microenvironment_integration",
        "missing_domains": ["timepoint_dose_sweep"],
        "priority_score": 0.67,
        "recommendation": "Add longitudinal exposure fixtures across early vs. late dosing windows.",
    },
]


class KnowledgeGapsConnector:
    domain = "knowledge_gaps"
    providers = ("Axis Coverage", "Gap Matrix")

    def __init__(self, fixtures: Optional[List[Dict[str, Any]]] = None) -> None:
        self._fixtures = list(fixtures) if fixtures is not None else [dict(x) for x in KNOWLEDGE_GAP_FIXTURES]

    def list_gaps(self, min_priority: float = 0.0, axis_id: Optional[str] = None) -> List[Dict[str, Any]]:
        rows = []
        for item in self._fixtures:
            if item["priority_score"] < min_priority:
                continue
            if axis_id and item["axis_id"] != axis_id:
                continue
            rows.append(dict(item))
        return sorted(rows, key=lambda r: r["priority_score"], reverse=True)
