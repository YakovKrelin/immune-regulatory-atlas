"""Fixture-backed connector for Retractions, Corrections, and Updates."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

RETRACTIONS_FIXTURES: List[Dict[str, Any]] = [
    {
        "alert_id": "ret-2026-001",
        "record_id": "pub-biorxiv-2026-0412",
        "external_id": "doi:10.1101/2026.01.14.575412",
        "status": "update",
        "severity": "warning",
        "summary": "Posted as preprint without peer review; verify against final journal record.",
    },
    {
        "alert_id": "ret-2026-002",
        "record_id": "pub-legacy-31004912",
        "external_id": "PMID:31004912",
        "status": "correction",
        "severity": "warning",
        "summary": "Corrigendum issued for supplementary cytokine axis labels.",
    },
    {
        "alert_id": "ret-2026-003",
        "record_id": "pub-legacy-28991004",
        "external_id": "PMID:28991004",
        "status": "retraction",
        "severity": "critical",
        "summary": "Retracted source record; excluded from evidence scoring and causal synthesis.",
    },
]


class RetractionsConnector:
    domain = "retractions"
    providers = ("Retractions", "Corrections", "Updates")

    def __init__(self, fixtures: Optional[List[Dict[str, Any]]] = None) -> None:
        self._fixtures = list(fixtures) if fixtures is not None else [dict(x) for x in RETRACTIONS_FIXTURES]

    def list_alerts(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        if not status or status.lower() == "all":
            return [dict(x) for x in self._fixtures]
        return [dict(x) for x in self._fixtures if x["status"].lower() == status.lower()]
