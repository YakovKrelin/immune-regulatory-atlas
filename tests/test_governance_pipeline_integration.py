from __future__ import annotations

import json
from pathlib import Path
import pytest

from hypothesis_engine_v0_1 import cli
from hypothesis_engine_v0_1.causal_claim_perturbation import CausalClaimStatus
from hypothesis_engine_v0_1.engine import run_engine_with_governance
from hypothesis_engine_v0_1.governance_pipeline import (
    GovernanceGateInput,
    GovernanceGateOutput,
    run_governance_gate,
)
from hypothesis_engine_v0_1.llm_contract_policy import (
    ClaimKind,
    LLMClaimItem,
    LLMContractPayload,
)
from hypothesis_engine_v0_1.negative_evidence_schema import NegativeEvidenceSpec
from hypothesis_engine_v0_1.schemas import HypothesisEngineInput, TargetSpec
from hypothesis_engine_v0_1.uncertainty_mode import InferenceUncertaintyMode


def _minimal_engine_input() -> HypothesisEngineInput:
    return HypothesisEngineInput(
        query_id="q-gov-1",
        target=TargetSpec(entity="STAT1"),
        scenario="IL-6 hypoxia macrophage signaling",
        observations=[],
    )


def test_run_governance_gate_and_engine_hook():
    bad = run_governance_gate("invalid_input")
    assert isinstance(bad, GovernanceGateOutput)
    assert bad.is_valid is False
    assert bad.effective_mode is None

    bad_conflict = run_governance_gate(GovernanceGateInput(negative_evidence="not_a_seq"))
    assert bad_conflict.is_valid is False

    spec = NegativeEvidenceSpec(
        evidence_type="opposite_direction",
        target="STAT1",
        expected_direction="positive",
        observed_direction="negative",
        severity=0.85,
    )
    abstain_payload = LLMContractPayload(
        mode=InferenceUncertaintyMode.ABSTENTION,
        causal_status=CausalClaimStatus.CANDIDATE_MECHANISM,
        abstained=True,
        summary="Abstaining on STAT1 due to opposite direction conflict.",
        claims=(
            LLMClaimItem(
                kind=ClaimKind.ABSTENTION_RATIONALE,
                statement="No claim emitted due to opposing direction evidence.",
                evidence_refs=("conflict:STAT1",),
            ),
        ),
        disclosed_limitations=("Opposite direction observed",),
    )

    res_default_phrases = run_governance_gate(
        GovernanceGateInput(
            negative_evidence=[spec],
            expected_claim_direction="positive",
            base_mode=InferenceUncertaintyMode.CONDITIONAL,
            causal_status=CausalClaimStatus.CANDIDATE_MECHANISM,
            llm_payload=abstain_payload,
            forbidden_phrases=None,
        )
    )
    assert res_default_phrases.is_valid is True
    assert res_default_phrases.should_abstain is True
    assert res_default_phrases.effective_mode is InferenceUncertaintyMode.ABSTENTION

    res_custom_phrases = run_governance_gate(
        GovernanceGateInput(
            negative_evidence=[spec],
            expected_claim_direction="positive",
            base_mode=InferenceUncertaintyMode.CONDITIONAL,
            causal_status=CausalClaimStatus.CANDIDATE_MECHANISM,
            llm_payload=abstain_payload,
            forbidden_phrases=("proves causation", "unverified claim"),
        )
    )
    assert res_custom_phrases.is_valid is True

    eng_in = _minimal_engine_input()
    out_none, gov_none = run_engine_with_governance(eng_in, None)
    assert out_none.query_id == "q-gov-1"
    assert gov_none is None

    out_gov, gov_res = run_engine_with_governance(
        eng_in,
        GovernanceGateInput(
            negative_evidence=[spec],
            expected_claim_direction="positive",
            base_mode=InferenceUncertaintyMode.CONDITIONAL,
            causal_status=CausalClaimStatus.CANDIDATE_MECHANISM,
            llm_payload=abstain_payload,
        ),
    )
    assert out_gov.query_id == "q-gov-1"
    assert gov_res is not None
    assert gov_res.is_valid is True


def test_cli_governance_json_paths(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    eng_file = tmp_path / "in.json"
    eng_file.write_text(json.dumps(_minimal_engine_input().model_dump(mode="json")), encoding="utf-8")

    missing_gov = tmp_path / "missing_gov.json"
    assert cli.main([str(eng_file), "--governance-json", str(missing_gov)]) == 2
    assert "governance file not found" in capsys.readouterr().err

    no_llm_gov = tmp_path / "gov_no_llm.json"
    no_llm_gov.write_text(
        json.dumps(
            {
                "negative_evidence": [],
                "expected_claim_direction": "positive",
                "base_mode": "conditional",
                "causal_status": "candidate_mechanism",
            }
        ),
        encoding="utf-8",
    )
    assert cli.main([str(eng_file), "--governance-json", str(no_llm_gov)]) == 0

    valid_gov = tmp_path / "gov_valid.json"
    valid_gov.write_text(
        json.dumps(
            {
                "negative_evidence": [],
                "expected_claim_direction": "positive",
                "base_mode": "conditional",
                "causal_status": "candidate_mechanism",
                "llm_payload": {
                    "mode": "conditional",
                    "causal_status": "candidate_mechanism",
                    "abstained": False,
                    "summary": "Candidate mechanism summary.",
                    "claims": [
                        {
                            "kind": "candidate_hypothesis",
                            "statement": "Candidate effect under hypoxia.",
                            "evidence_refs": ["obs:1"],
                        }
                    ],
                    "disclosed_limitations": ["Single scenario tested"],
                },
            }
        ),
        encoding="utf-8",
    )
    assert cli.main([str(eng_file), "--governance-json", str(valid_gov)]) == 0

    invalid_gov = tmp_path / "gov_invalid.json"
    invalid_gov.write_text(
        json.dumps(
            {
                "negative_evidence": [],
                "expected_claim_direction": "positive",
                "base_mode": "conditional",
                "causal_status": "candidate_mechanism",
                "llm_payload": {
                    "mode": "conditional",
                    "causal_status": "candidate_mechanism",
                    "abstained": False,
                    "summary": "This proves causation outright.",
                    "claims": [
                        {
                            "kind": "candidate_hypothesis",
                            "statement": "Overclaim.",
                            "evidence_refs": ["obs:1"],
                        }
                    ],
                    "disclosed_limitations": ["Caveat"],
                },
            }
        ),
        encoding="utf-8",
    )
    assert cli.main([str(eng_file), "--governance-json", str(invalid_gov)]) == 1
    assert "Governance violation:" in capsys.readouterr().err
    assert cli.main([str(eng_file), "--governance-json", str(invalid_gov), "--no-strict"]) == 0