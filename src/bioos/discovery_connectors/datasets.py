"""Fixture-backed connector for Datasets (GEO, SRA, ImmPort)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

DATASETS_FIXTURES: List[Dict[str, Any]] = [
    {
        "record_id": "ds-geo-gse281402",
        "domain": "datasets",
        "provider": "GEO",
        "external_id": "GSE281402",
        "title": "Bulk and spatial RNA-seq of hypoxic myeloid compartments",
        "axis_tags": ["inflammation", "hypoxia"],
        "has_perturbation": True,
        "retraction_status": "none",
        "payload": {"samples": 96, "modality": "RNA-seq"},
    },
    {
        "record_id": "ds-sra-srp519084",
        "domain": "datasets",
        "provider": "SRA",
        "external_id": "SRP519084",
        "title": "Perturb-seq reads from CRISPR cytokine-receptor screens",
        "axis_tags": ["interferon", "antigen_presentation"],
        "has_perturbation": True,
        "retraction_status": "none",
        "payload": {"runs": 312, "modality": "Perturb-seq"},
    },
    {
        "record_id": "ds-immport-sdy2410",
        "domain": "datasets",
        "provider": "ImmPort",
        "external_id": "SDY2410",
        "title": "Flow cytometry and serum cytokine panels in immune checkpoint cohorts",
        "axis_tags": ["immune_regulation", "systemic"],
        "has_perturbation": False,
        "retraction_status": "none",
        "payload": {"subjects": 148, "modality": "CyTOF/Luminex"},
    },
]


class DatasetsConnector:
    domain = "datasets"
    providers = ("GEO", "SRA", "ImmPort")

    def __init__(self, fixtures: Optional[List[Dict[str, Any]]] = None) -> None:
        self._fixtures = list(fixtures) if fixtures is not None else [dict(x) for x in DATASETS_FIXTURES]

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
