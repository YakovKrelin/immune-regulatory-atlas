import pytest

from src.workspace.hypothesis_engine import ALLOWED_INFERENCE_MODES, validate_hypothesis_payload
from src.workspace.hypothesis_engine_api import evaluate_hypothesis_payload

def _payload(score: float, pert: bool) -> dict[str, object]:
    return {
        "hypothesis_id": "H-IFNG-01",
        "claim": "IFNG upregulates STAT1 target module",
        "axis": "interferon_signaling",
        "evidence_score": score,
        "has_perturbation": pert,
    }

def test_hypothesis_engine_causal_guardrail() -> None:
    obs = evaluate_hypothesis_payload(_payload(0.9, False))
    pert = evaluate_hypothesis_payload(_payload(0.9, True))
    assert obs["hypothesis"]["inference_mode"] == "partial_conditional"
    assert pert["hypothesis"]["inference_mode"] == "conditional"
    assert obs["hypothesis"]["inference_mode"] in ALLOWED_INFERENCE_MODES
    assert pert["digest"] != obs["digest"]

def test_hypothesis_engine_abstention_threshold() -> None:
    spec = validate_hypothesis_payload(_payload(0.1, True))
    assert spec.inference_mode == "abstention"

@pytest.mark.parametrize("bad_score", [-0.1, 1.5, float("nan"), True, "0.5"])
def test_hypothesis_engine_rejects_bad_score(bad_score: object) -> None:
    p = _payload(0.5, True)
    p["evidence_score"] = bad_score
    with pytest.raises(ValueError):
        validate_hypothesis_payload(p)
