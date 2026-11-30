from __future__ import annotations

from types import SimpleNamespace

import hypothesis_engine_v0_1.engine as eng
from hypothesis_engine_v0_1.schemas import (
    InferenceMode,
    Observation,
    ProgramPanel,
    ProgramStatus,
    SignalDirection,
)


def _obs(
    gene: str,
    direction: SignalDirection,
    timepoint: str = "4h",
    obs_id: str | None = None,
) -> Observation:
    return Observation(
        observation_id=obs_id or f"obs_{gene}_{direction.value}_{timepoint}",
        entity=gene,
        level="mRNA",
        assay="bulk_rna_seq",
        direction=direction,
        timepoint=timepoint,
    )


def test_blocking_limitation_and_mode_resolution() -> None:
    bundle_with_flag = SimpleNamespace(
        limitations={
            "L_BLOCK_DICT": {"blocks_conditional_inference": True},
            "L_BLOCK_OBJ": SimpleNamespace(blocks_conditional_inference=True),
            "L_SAFE_DICT": {"blocks_conditional_inference": False},
        }
    )

    assert eng._has_blocking_limitation(
        [{"limitation_id": "L_BLOCK_DICT"}],
        bundle_with_flag,
    ) is True
    assert eng._has_blocking_limitation(
        [SimpleNamespace(limitation_id="L_BLOCK_OBJ")],
        bundle_with_flag,
    ) is True
    assert eng._has_blocking_limitation(
        [{"blocks_conditional_inference": True}],
        SimpleNamespace(limitations={}),
    ) is True
    assert eng._has_blocking_limitation(
        [SimpleNamespace(blocks_conditional_inference=True)],
        SimpleNamespace(limitations={}),
    ) is True
    assert eng._has_blocking_limitation(
        [{"limitation_id": "L_SAFE_DICT"}, SimpleNamespace(limitation_id="L_OTHER")],
        bundle_with_flag,
    ) is False

    mode_blocked = eng._resolve_inference_mode(
        missing_mandatory=[],
        all_context_conflicts=[],
        missing_key_context_for_conditional=False,
        has_blocking_conflict=False,
        has_blocking_limitation=True,
        has_direct_evidence_support=True,
        has_data_support_or_compat=True,
        has_data_distinguishability=True,
    )
    assert mode_blocked == InferenceMode.WEAK_INFERENCE

    mode_clear = eng._resolve_inference_mode(
        missing_mandatory=[],
        all_context_conflicts=[],
        missing_key_context_for_conditional=False,
        has_blocking_conflict=False,
        has_blocking_limitation=False,
        has_direct_evidence_support=True,
        has_data_support_or_compat=True,
        has_data_distinguishability=True,
    )
    assert mode_clear == InferenceMode.CONDITIONAL_INFERENCE


def test_program_aggregation_semantic_combinations() -> None:
    panel = ProgramPanel(
        program_id="PROG_SEMANTIC",
        core_markers=["G1", "G2"],
        supporting_markers=["G3"],
        min_core_up=1,
        min_total_up=2,
        min_measured_for_unchanged=1,
    )

    assert eng._evaluate_program(panel, [], "4h") == ProgramStatus.NOT_MEASURED

    one_up_one_down = eng._evaluate_program(
        panel,
        [
            _obs("G1", SignalDirection.UP),
            _obs("G2", SignalDirection.DOWN),
        ],
        "4h",
    )
    assert one_up_one_down in set(ProgramStatus)

    all_unchanged = eng._evaluate_program(
        panel,
        [
            _obs("G1", SignalDirection.UNCHANGED),
            _obs("G3", SignalDirection.UNCHANGED),
        ],
        "4h",
    )
    assert all_unchanged in {ProgramStatus.UNCHANGED, ProgramStatus.INDETERMINATE, ProgramStatus.NOT_MEASURED}

def _make_ev(hyp_id: str, data_status):
    from hypothesis_engine_v0_1.schemas import (
        DecisionStatus,
        EvidenceStatus,
        HypothesisEvaluation,
    )

    return HypothesisEvaluation(
        hypothesis_id=hyp_id,
        name=f"Hypothesis {hyp_id}",
        evidence_status=EvidenceStatus.NOT_ASSESSED,
        evidence_conflict=False,
        supporting_evidence=[],
        contradicting_evidence=[],
        data_status=data_status,
        decision_status=DecisionStatus.NOT_ASSESSED,
        rule_conflict=False,
        applied_rules=[],
        resolution=None,
        rationale="test rationale",
    )


def test_evaluate_pairwise_relation_all_pairs_and_statuses() -> None:
    from hypothesis_engine_v0_1.schemas import DataStatus, PairwiseRelationType

    meas_map = {
        "M_PATHWAY_PERTURBATION": "M_PATHWAY_PERTURBATION",
        "M_NFKB_PROGRAM": "M_NFKB_PROGRAM",
        "M_CELL_COMPOSITION": "M_CELL_COMPOSITION",
        "M_ORTHOGONAL_STATE": "M_ORTHOGONAL_STATE",
    }

    # H1 - H2: non-separable when both compatible and all three programs UP
    h1_compat = _make_ev("H1", DataStatus.COMPATIBLE)
    h2_compat = _make_ev("H2", DataStatus.COMPATIBLE)
    progs_all_up = {
        "NFKB_ACTIVITY": ProgramStatus.UP,
        "NFKB_TARGET_PROGRAM": ProgramStatus.UP,
        "HIF_PROGRAM": ProgramStatus.UP,
    }
    rel_12_nonsep = eng.evaluate_pairwise_relation(h1_compat, h2_compat, progs_all_up, meas_map)
    assert rel_12_nonsep.hypotheses == ("H1", "H2")
    assert rel_12_nonsep.relation == PairwiseRelationType.NON_EXCLUSIVE_NOT_SEPARABLE
    assert rel_12_nonsep.discriminating_measurement_id == "M_PATHWAY_PERTURBATION"

    # H1 - H2: distinguishable when one is compatible/supported and the other is contradicted/not supported
    h2_contra = _make_ev("H2", DataStatus.CONTRADICTED)
    progs_mixed = {
        "NFKB_ACTIVITY": ProgramStatus.UP,
        "NFKB_TARGET_PROGRAM": ProgramStatus.UP,
        "HIF_PROGRAM": ProgramStatus.DOWN,
    }
    rel_12_dist = eng.evaluate_pairwise_relation(h1_compat, h2_contra, progs_mixed, meas_map)
    assert rel_12_dist.relation == PairwiseRelationType.DISTINGUISHABLE_WITH_CURRENT_DATA

    # H1 - H2: not assessed when insufficient paired evidence
    h1_na = _make_ev("H1", DataStatus.NOT_ASSESSED)
    h2_na = _make_ev("H2", DataStatus.NOT_ASSESSED)
    rel_12_na = eng.evaluate_pairwise_relation(h1_na, h2_na, progs_mixed, meas_map)
    assert rel_12_na.relation == PairwiseRelationType.NOT_ASSESSED
    assert rel_12_na.discriminating_measurement_id == "M_NFKB_PROGRAM"

    # H1 - H4 and H2 - H4: indistinguishable when both compatible/supported, else not assessed
    h4_supp = _make_ev("H4", DataStatus.SUPPORTED)
    rel_14_indist = eng.evaluate_pairwise_relation(h1_compat, h4_supp, progs_mixed, meas_map)
    assert rel_14_indist.hypotheses == ("H1", "H4")
    assert rel_14_indist.relation == PairwiseRelationType.INDISTINGUISHABLE_WITH_CURRENT_DATA
    assert rel_14_indist.discriminating_measurement_id == "M_CELL_COMPOSITION"

    rel_24_indist = eng.evaluate_pairwise_relation(h2_compat, h4_supp, progs_mixed, meas_map)
    assert rel_24_indist.hypotheses == ("H2", "H4")
    assert rel_24_indist.relation == PairwiseRelationType.INDISTINGUISHABLE_WITH_CURRENT_DATA

    h4_na = _make_ev("H4", DataStatus.NOT_ASSESSED)
    rel_24_na = eng.evaluate_pairwise_relation(h2_compat, h4_na, progs_mixed, meas_map)
    assert rel_24_na.hypotheses == ("H2", "H4")
    assert rel_24_na.relation == PairwiseRelationType.NOT_ASSESSED

    # H1 - H3: non-separable when both compatible/supported, else not assessed
    h3_compat = _make_ev("H3", DataStatus.COMPATIBLE)
    rel_13_nonsep = eng.evaluate_pairwise_relation(h1_compat, h3_compat, progs_mixed, meas_map)
    assert rel_13_nonsep.hypotheses == ("H1", "H3")
    assert rel_13_nonsep.relation == PairwiseRelationType.NON_EXCLUSIVE_NOT_SEPARABLE
    assert rel_13_nonsep.discriminating_measurement_id == "M_PATHWAY_PERTURBATION"

    h3_na = _make_ev("H3", DataStatus.NOT_ASSESSED)
    rel_13_na = eng.evaluate_pairwise_relation(h1_compat, h3_na, progs_mixed, meas_map)
    assert rel_13_na.hypotheses == ("H1", "H3")
    assert rel_13_na.relation == PairwiseRelationType.NOT_ASSESSED
    assert rel_13_na.discriminating_measurement_id == "M_ORTHOGONAL_STATE"


def test_program_thresholds_core_total_and_unchanged() -> None:
    # Requires min_core_up=1 and min_total_up=2: supporting marker alone cannot reach UP
    panel_high_total = ProgramPanel(
        program_id="PROG_THRESH",
        core_markers=["C1", "C2"],
        supporting_markers=["S1", "S2"],
        min_core_up=1,
        min_total_up=2,
        min_measured_for_unchanged=2,
    )
    only_one_core_up = eng._evaluate_program(
        panel_high_total,
        [_obs("C1", SignalDirection.UP, obs_id="o1")],
        "4h",
    )
    assert only_one_core_up != ProgramStatus.UP

    core_plus_supp_up = eng._evaluate_program(
        panel_high_total,
        [
            _obs("C1", SignalDirection.UP, obs_id="o2"),
            _obs("S1", SignalDirection.UP, obs_id="o3"),
        ],
        "4h",
    )
    assert core_plus_supp_up == ProgramStatus.UP

    # min_measured_for_unchanged threshold: 1 unchanged marker when 2 required vs 2 unchanged markers
    panel_unchanged_gate = ProgramPanel(
        program_id="PROG_UNCH_GATE",
        core_markers=["C1", "C2"],
        supporting_markers=["S1"],
        min_core_up=1,
        min_total_up=1,
        min_measured_for_unchanged=2,
    )
    one_unch = eng._evaluate_program(
        panel_unchanged_gate,
        [_obs("C1", SignalDirection.UNCHANGED, obs_id="o4")],
        "4h",
    )
    assert one_unch != ProgramStatus.UNCHANGED

    two_unch = eng._evaluate_program(
        panel_unchanged_gate,
        [
            _obs("C1", SignalDirection.UNCHANGED, obs_id="o5"),
            _obs("C2", SignalDirection.UNCHANGED, obs_id="o6"),
        ],
        "4h",
    )
    assert two_unch == ProgramStatus.UNCHANGED

def test_blocking_limitation_text_matching_and_non_blocking_specs() -> None:
    from types import SimpleNamespace

    bundle = SimpleNamespace(
        limitations={
            "L_DICT_BLK": {
                "blocks_conditional_inference": True,
                "text": "Blocked by dict spec text.",
            },
            "L_OBJ_BLK": SimpleNamespace(
                blocks_conditional_inference=True,
                text="Blocked by obj spec text.",
            ),
            "L_OBJ_SAFE": SimpleNamespace(
                blocks_conditional_inference=False,
                text="Safe obj spec text.",
            ),
            "L_DICT_NO_TEXT": {
                "blocks_conditional_inference": True,
                "text": "",
            },
        }
    )

    assert eng._has_blocking_limitation(["Blocked by dict spec text."], bundle) is True
    assert eng._has_blocking_limitation(["Blocked by obj spec text."], bundle) is True
    assert eng._has_blocking_limitation(["Safe obj spec text.", "Unrelated note."], bundle) is False
