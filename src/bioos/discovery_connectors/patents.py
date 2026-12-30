"""Fixture-backed connector for Patents (USPTO, EPO, WIPO)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

PATENTS_FIXTURES: List[Dict[str, Any]] = [
    {
        "record_id": "pat-uspto-12194810",
        "domain": "patents",
        "provider": "USPTO",
        "external_id": "US-12194810-B2",
        "title": "Bispecific modulators restoring MHC-I presentation in low-oxygen stroma",
        "axis_tags": ["hypoxia", "antigen_presentation"],
        "has_perturbation": False,
        "retraction_status": "none",
        "payload": {"jurisdiction": "US", "filing_year": 2025},
    },
    {
        "record_id": "pat-epo-ep4491022",
        "domain": "patents",
        "provider": "EPO",
        "external_id": "EP4491022A1",
        "title": "Formulations combining regulatory T-cell stabilizers and cytokine traps",
        "axis_tags": ["immune_regulation", "tnf_il1"],
        "has_perturbation": False,
        "retraction_status": "none",
        "payload": {"jurisdiction": "EP", "filing_year": 2025},
    },
    {
        "record_id": "pat-wipo-wo2026018442",
        "domain": "patents",
        "provider": "WIPO",
        "external_id": "WO2026018442A1",
        "title": "Adaptive dosing regimens for sequential interferon-pathway agonists",
        "axis_tags": ["interferon", "systemic"],
        "has_perturbation": False,
        "retraction_status": "none",
        "payload": {"jurisdiction": "WO", "filing_year": 2026},
    },
]


class PatentsConnector:
    domain = "patents"
    providers = ("USPTO", "EPO", "WIPO")

    def __init__(self, fixtures: Optional[List[Dict[str, Any]]] = None) -> None:
        self._fixtures = list(fixtures) if fixtures is not None else [dict(x) for x in PATENTS_FIXTURES]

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
