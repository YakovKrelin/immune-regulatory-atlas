from __future__ import annotations

import hashlib
import json

from pydantic import BaseModel, ConfigDict, Field

from bioos.regulatory_graph import CausalCandidatePath, RegulatoryGraphResult
from immune_regulatory_atlas.cross_axis_schema import HypothesisDisposition


class HypothesisMechanismContract(BaseModel):
    """9-field mechanism contract payload defined in hypothesis_mechanism_contract.md."""

    model_config = ConfigDict(frozen=True, str_strip_whitespace=True)

    contract_version: str = Field(default="v124", min_length=1)
    parent_layer0_refs: tuple[str, ...] = Field(default_factory=tuple)
    initial_problem: str | None = None
    proposed_mechanism: str | None = None
    secondary_consequence: str | None = None
    biological_context: dict[str, str] = Field(default_factory=dict)
    competing_explanations: tuple[str, ...] = Field(default_factory=tuple)
    null_hypothesis: str | None = None
    discriminating_observation: str | None = None
    preregistered_prediction: str | None = None
    cohort_lock_id: str | None = None
    falsification_conditions: tuple[str, ...] = Field(default_factory=tuple)
    evidence_ids: tuple[str, ...] = Field(default_factory=tuple)
    provenance_sha256: str | None = Field(default=None, min_length=64, max_length=64)


class GraphHypothesisCandidate(BaseModel):
    """Hypothesis candidate built from a ranked regulatory path."""

    model_config = ConfigDict(frozen=True, str_strip_whitespace=True)

    hypothesis_id: str = Field(..., min_length=1)
    source: str = Field(..., min_length=1)
    target: str = Field(..., min_length=1)
    chain: tuple[str, ...] = Field(..., min_length=2)
    path_score: float = Field(..., ge=0.0)
    has_conflicts: bool = False
    summary: str = Field(..., min_length=1)
    disposition: HypothesisDisposition | None = None
    mechanism_contract: HypothesisMechanismContract | None = None


class RegulatoryGraphSnapshot(BaseModel):
    """Snapshot of graph and hypothesis results with SHA-256 integrity check."""

    model_config = ConfigDict(frozen=True)

    schema_version: str = "v0.2"
    sha256: str = Field(..., min_length=64, max_length=64)
    graph_result: RegulatoryGraphResult
    hypotheses: tuple[GraphHypothesisCandidate, ...] = Field(default_factory=tuple)


GraphHypothesisCandidate.model_rebuild()
RegulatoryGraphSnapshot.model_rebuild()


def _format_chain_summary(path: CausalCandidatePath) -> str:
    """Format a human-readable summary of a candidate path, its score, and conflict status."""
    steps = [
        f"{edge.source} -[{edge.direction.value}:{edge.edge_id}]-> {edge.target}"
        for edge in path.edges
    ]
    conflict_note = " [contains regulatory conflict or counter-sign hit]" if path.has_conflicts else ""
    return f"{' ; '.join(steps)} (score={path.path_score}){conflict_note}"


def build_graph_hypotheses(
    graph_result: RegulatoryGraphResult,
    max_hypotheses: int = 5,
) -> tuple[GraphHypothesisCandidate, ...]:
    """Builds hypothesis candidates from `candidate_paths` of the graph result."""
    hypotheses: list[GraphHypothesisCandidate] = []
    for idx, path in enumerate(graph_result.candidate_paths[:max_hypotheses], start=1):
        hypotheses.append(
            GraphHypothesisCandidate(
                hypothesis_id=f"hyp_{path.source}_{path.target}_{idx:02d}",
                source=path.source,
                target=path.target,
                chain=path.nodes,
                path_score=path.path_score,
                has_conflicts=path.has_conflicts,
                summary=_format_chain_summary(path),
            )
        )
    return tuple(hypotheses)


def compute_snapshot_sha256(
    graph_result: RegulatoryGraphResult,
    hypotheses: tuple[GraphHypothesisCandidate, ...],
    *,
    schema_version: str = "v0.2",
) -> str:
    """Calculates a deterministic SHA-256 for the combination of graph and hypotheses."""
    if schema_version == "v0.2":
        serialized_hypotheses = [
            item.model_dump(
                mode="json",
                exclude={"disposition", "mechanism_contract"},
            )
            for item in hypotheses
        ]
    else:
        serialized_hypotheses = [item.model_dump(mode="json") for item in hypotheses]

    canonical_body = {
        "schema_version": schema_version,
        "graph_result": graph_result.model_dump(mode="json"),
        "hypotheses": serialized_hypotheses,
    }
    encoded = json.dumps(
        canonical_body,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def create_regulatory_graph_snapshot(
    graph_result: RegulatoryGraphResult,
    max_hypotheses: int = 5,
) -> RegulatoryGraphSnapshot:
    """Creates a `v0.2` snapshot with a SHA-256 checksum."""
    hypotheses = build_graph_hypotheses(graph_result, max_hypotheses=max_hypotheses)
    digest = compute_snapshot_sha256(graph_result, hypotheses)
    return RegulatoryGraphSnapshot(
        schema_version="v0.2",
        sha256=digest,
        graph_result=graph_result,
        hypotheses=hypotheses,
    )
