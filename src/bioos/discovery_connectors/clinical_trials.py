"""Fixture-backed connector for Clinical Trials (ClinicalTrials.gov, EU CTR, WHO ICTRP)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

CLINICAL_TRIALS_FIXTURES: List[Dict[str, Any]] = [
    {
        "record_id": "ct-nct06411820",
        "domain": "clinical_trials",
        "provider": "ClinicalTrials.gov",
        "external_id": "NCT06411820",
        "title": "Phase II study of hypoxia-inducible factor blockade in solid tumors",
        "axis_tags": ["hypoxia", "tumor_microenvironment"],
        "has_perturbation": True,
        "retraction_status": "none",
        "payload": {"phase": "PHASE2", "status": "RECRUITING"},
    },
    {
        "record_id": "ct-euctr-2025-004112-19",
        "domain": "clinical_trials",
        "provider": "EU CTR",
        "external_id": "2025-004112-19",
        "title": "Targeted IL-1/TNF modulation in refractory inflammatory cohorts",
        "axis_tags": ["inflammation", "tnf_il1"],
        "has_perturbation": True,
        "retraction_status": "none",
        "payload": {"phase": "PHASE2", "status": "ACTIVE_NOT_RECRUITING"},
    },
    {
        "record_id": "ct-ictrp-jprn-japic106122",
        "domain": "clinical_trials",
        "provider": "WHO ICTRP",
        "external_id": "JPRN-JapicCTI-256122",
        "title": "Registry record for interferon-primed checkpoint combinations",
        "axis_tags": ["interferon", "antigen_presentation"],
        "has_perturbation": True,
        "retraction_status": "none",
        "payload": {"phase": "PHASE1", "status": "COMPLETED"},
    },
]


class ClinicalTrialsConnector:
    domain = "clinical_trials"
    providers = ("ClinicalTrials.gov", "EU CTR", "WHO ICTRP")

    def __init__(self, fixtures: Optional[List[Dict[str, Any]]] = None) -> None:
        self._fixtures = list(fixtures) if fixtures is not None else [dict(x) for x in CLINICAL_TRIALS_FIXTURES]

    def search(self, query: str = "", provider: Optional[str] = None) -> List[Dict[str, Any]]:
        q = query.strip().lower()
        rows = []
        for item in self._fixtures:
            if provider and item["provider"].lower() != provider.lower():
                continue
            haystack = f"{item['title']} {item['external_id']} {' '.join(item['axis_tags'])}".lower()
            if not q or q in haystack:
                rows.append(dict(item))
        return rows
