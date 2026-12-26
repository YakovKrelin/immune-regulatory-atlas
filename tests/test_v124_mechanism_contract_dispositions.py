from __future__ import annotations

import pytest

from bioos.graph_hypotheses import (
    GraphHypothesisCandidate,
    HypothesisMechanismContract,
    build_graph_hypotheses,
    compute_snapshot_sha256,
)
from bioos.regulatory_graph import (
    RegulationDirection,
    RegulatoryEdge,
    SubgraphQuery,
    build_regulatory_graph_result,
)
from immune_regulatory_atlas.cross_axis_schema import (
    HypothesisDisposition,
    parse_cross_axis_evaluation,
)


def _edge(
    edge_id: str,
    source: str,
    target: str,
    direction: RegulationDirection = RegulationDirection.ACTIVATION,
    conflict_flag: bool = False,
    confidence_score: float = 0.9,
) -> RegulatoryEdge:
    return RegulatoryEdge(
        edge_id=edge_id,
        source=source,
        target=target,
        direction=direction,
        tissue="lung",
        context="baseline",
        evidence_codes=("ECO:0000314",),
        confidence_score=confidence_score,
        conflict_flag=conflict_flag,
    )


def test_blocked_data_error_on_missing_context_and_invalid_disposition() -> None:
    parsed = parse_cross_axis_evaluation(
        edge_id="AX_01",
        eval_result={"outcome": "abstention", "definitive": False, "reason": "missing context"},
        context={"organism": "Homo sapiens"},
    )
    assert parsed.missing_context_keys
    assert parsed.disposition is HypothesisDisposition.BLOCKED_DATA_ERROR

    with pytest.raises(ValueError, match="Invalid hypothesis disposition"):
        parse_cross_axis_evaluation(
            edge_id="AX_01",
            eval_result={
                "outcome": "abstention",
                "definitive": False,
                "reason": "bad enum",
                "disposition": "not_a_real_disposition",
            },
            context={"organism": "Homo sapiens"},
        )


def test_blocked_unresolved_conflict_disposition() -> None:
    query = SubgraphQuery(seed_entities=("IL6",), max_hops=1)
    edges = (
        _edge("E1", "IL6", "STAT3", RegulationDirection.ACTIVATION, conflict_flag=True),
    )
    result = build_regulatory_graph_result(edges, query, targets=("STAT3",))
    assert result.candidate_paths
    assert result.candidate_paths[0].disposition is HypothesisDisposition.BLOCKED_UNRESOLVED_CONFLICT
    assert result.disposition_counts.get("blocked_unresolved_conflict") == 1


def test_context_dependent_flip_via_counter_sign_hits() -> None:
    query = SubgraphQuery(seed_entities=("IFNG",), max_hops=1)
    edges = (
        _edge("E2", "IFNG", "IRF1", RegulationDirection.ACTIVATION, conflict_flag=False),
    )
    result = build_regulatory_graph_result(
        edges,
        query,
        targets=("IRF1",),
        counter_sign_hits=("IRF1",),
    )
    assert result.candidate_paths
    assert result.candidate_paths[0].disposition is HypothesisDisposition.CONTEXT_DEPENDENT_FLIP
    assert result.disposition_counts.get("context_dependent_flip") == 1


def test_mechanism_candidate_and_v02_snapshot_hash_determinism() -> None:
    query = SubgraphQuery(seed_entities=("TNF",), max_hops=1)
    edges = (
        _edge("E3", "TNF", "NFKB1", RegulationDirection.ACTIVATION, conflict_flag=False),
    )
    result = build_regulatory_graph_result(edges, query, targets=("NFKB1",))
    base_hyps = build_graph_hypotheses(result, max_hypotheses=1)
    assert len(base_hyps) == 1
    assert result.candidate_paths[0].disposition is HypothesisDisposition.MECHANISM_CANDIDATE

    digest_v02_base = compute_snapshot_sha256(result, base_hyps, schema_version="v0.2")

    contract = HypothesisMechanismContract(
        contract_version="v124",
        parent_layer0_refs=("L0_TNF", "L0_NFKB1"),
        initial_problem="Sustained TNF signaling in acute inflammation",
        proposed_mechanism="TNF -> NFKB1 transcriptional loop",
        secondary_consequence="Elevated cytokine transcription",
        biological_context={"tissue": "lung", "context": "baseline"},
        competing_explanations=("Autocrine IL1B loop",),
        null_hypothesis="No causal dependency beyond baseline noise",
        discriminating_observation="IKK inhibition abolishes NFKB1 target induction",
        preregistered_prediction="NFKB1 target score decreases >= 30%",
        cohort_lock_id="cohort_v124_lock_01",
        falsification_conditions=("Perturbation fails to shift NFKB1 module",),
        evidence_ids=("PMID:12345678",),
        provenance_sha256="a" * 64,
    )
    bound_hyps = (
        base_hyps[0].model_copy(
            update={
                "disposition": HypothesisDisposition.MECHANISM_CANDIDATE,
                "mechanism_contract": contract,
            }
        ),
    )

    digest_v02_bound = compute_snapshot_sha256(result, bound_hyps, schema_version="v0.2")
    digest_v124_bound = compute_snapshot_sha256(result, bound_hyps, schema_version="v124")

    assert digest_v02_bound == digest_v02_base
    assert digest_v124_bound != digest_v02_base
    assert isinstance(bound_hyps[0], GraphHypothesisCandidate)
