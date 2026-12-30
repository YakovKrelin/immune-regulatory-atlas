"""Fixture-backed connector for Publications (PubMed, Europe PMC, bioRxiv)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

PUBLICATIONS_FIXTURES: List[Dict[str, Any]] = [
    {
        "record_id": "pub-pubmed-39011201",
        "domain": "publications",
        "provider": "PubMed",
        "external_id": "PMID:39011201",
        "title": "HIF-1alpha and STAT3 crosstalk across tumor-associated macrophages",
        "axis_tags": ["inflammation", "hypoxia", "immune_regulation"],
        "has_perturbation": True,
        "retraction_status": "none",
        "payload": {"year": 2025, "peer_reviewed": True, "evidence_tier": "HIGH"},
    },
    {
        "record_id": "pub-epmc-pmc1120491",
        "domain": "publications",
        "provider": "Europe PMC",
        "external_id": "PMCID:PMC1120491",
        "title": "Type I interferon signaling kinetics during acute viral clearance",
        "axis_tags": ["interferon", "inflammation"],
        "has_perturbation": True,
        "retraction_status": "none",
        "payload": {"year": 2025, "peer_reviewed": True, "evidence_tier": "MODERATE"},
    },
    {
        "record_id": "pub-biorxiv-2026-0412",
        "domain": "publications",
        "provider": "bioRxiv",
        "external_id": "doi:10.1101/2026.01.14.575412",
        "title": "Preprint spatial profiling of myeloid checkpoints in hypoxic niches",
        "axis_tags": ["hypoxia", "tumor_microenvironment"],
        "has_perturbation": False,
        "retraction_status": "none",
        "payload": {"year": 2026, "peer_reviewed": False, "evidence_tier": "LOW"},
    },
]


class PublicationsConnector:
    domain = "publications"
    providers = ("PubMed", "Europe PMC", "bioRxiv")

    def __init__(self, fixtures: Optional[List[Dict[str, Any]]] = None) -> None:
        self._fixtures = list(fixtures) if fixtures is not None else [dict(x) for x in PUBLICATIONS_FIXTURES]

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
