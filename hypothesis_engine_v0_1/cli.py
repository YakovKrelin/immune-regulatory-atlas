from __future__ import annotations

from immune_regulatory_atlas.axis_completeness import evaluate_axis_completeness

import argparse
import json
import sys
from pathlib import Path

from hypothesis_engine_v0_1.engine import run_hypothesis_engine
from hypothesis_engine_v0_1.ollama_client import OllamaClientConfig, OllamaExplanationClient
from hypothesis_engine_v0_1.postprocessor import compute_canonical_sha256
from hypothesis_engine_v0_1.renderer import RenderReportRequest, render_hypothesis_report
from hypothesis_engine_v0_1.causal_claim_perturbation import CausalClaimStatus
from hypothesis_engine_v0_1.governance_pipeline import GovernanceGateInput, run_governance_gate
from hypothesis_engine_v0_1.llm_contract_policy import ClaimKind, LLMClaimItem, LLMContractPayload
from hypothesis_engine_v0_1.negative_evidence_schema import NegativeEvidenceSpec
from hypothesis_engine_v0_1.schemas import HypothesisEngineInput
from hypothesis_engine_v0_1.uncertainty_mode import InferenceUncertaintyMode


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hypothesis-engine-cli",
        description="Run BIOOS Hypothesis Engine v0.1 from a JSON input file.",
    )
    parser.add_argument(
        "input_json",
        type=Path,
        help="Path to a JSON file matching HypothesisEngineInput.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Print structured JSON output instead of Markdown.",
    )
    parser.add_argument(
        "--max-bullets",
        type=int,
        default=5,
        help="Maximum bullets per section in Markdown output (1-20).",
    )
    parser.add_argument(
        "--ollama-model",
        type=str,
        default=None,
        help="Optional local Ollama model name for LLM rendering (uses deterministic renderer if omitted).",
    )
    parser.add_argument(
        "--ollama-url",
        type=str,
        default="http://localhost:11434",
        help="Ollama base URL when --ollama-model is set.",
    )
    parser.add_argument(
        "--no-strict",
        action="store_true",
        help="Do not exit with status 1 when post-processor reports violations.",
    )
    parser.add_argument(
        "--governance-json",
        type=Path,
        default=None,
        help="Optional JSON file with negative_evidence and llm_payload for governance gating.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if not args.input_json.exists():
        print(f"Error: input file not found: {args.input_json}", file=sys.stderr)
        return 2

    if args.governance_json is not None:
        if not args.governance_json.exists():
            print(f"Error: governance file not found: {args.governance_json}", file=sys.stderr)
            return 2
        gov_raw = json.loads(args.governance_json.read_text(encoding="utf-8-sig"))
        neg_specs = [NegativeEvidenceSpec(**item) for item in gov_raw.get("negative_evidence", ())]
        raw_llm = gov_raw.get("llm_payload")
        llm_payload = None
        if raw_llm is not None:
            claims = tuple(
                LLMClaimItem(
                    kind=ClaimKind(c["kind"]),
                    statement=c["statement"],
                    evidence_refs=tuple(c.get("evidence_refs", ())),
                )
                for c in raw_llm.get("claims", ())
            )
            llm_payload = LLMContractPayload(
                mode=InferenceUncertaintyMode(raw_llm["mode"]),
                causal_status=CausalClaimStatus(raw_llm["causal_status"]),
                abstained=raw_llm["abstained"],
                summary=raw_llm["summary"],
                claims=claims,
                disclosed_limitations=tuple(raw_llm.get("disclosed_limitations", ())),
            )
        gate_in = GovernanceGateInput(
            negative_evidence=neg_specs,
            expected_claim_direction=gov_raw.get("expected_claim_direction"),
            base_mode=InferenceUncertaintyMode(gov_raw.get("base_mode", "conditional")),
            causal_status=CausalClaimStatus(gov_raw.get("causal_status", "candidate_mechanism")),
            llm_payload=llm_payload,
        )
        governance_res = run_governance_gate(gate_in)
        if not governance_res.is_valid:
            for err in governance_res.errors:
                print(f"Governance violation: {err}", file=sys.stderr)
            if not args.no_strict:
                return 1

    raw_data = json.loads(args.input_json.read_text(encoding="utf-8-sig"))
    engine_input = HypothesisEngineInput.model_validate(raw_data)
    engine_output = run_hypothesis_engine(engine_input)

    llm_client = (
        OllamaExplanationClient(
            OllamaClientConfig(
                base_url=args.ollama_url,
                model=args.ollama_model,
            )
        )
        if args.ollama_model
        else None
    )

    render_res = render_hypothesis_report(
        RenderReportRequest(
            engine_input=engine_input,
            engine_output=engine_output,
            max_bullets_per_section=args.max_bullets,
        ),
        llm_client=llm_client,
    )

    input_hash = compute_canonical_sha256(engine_input)
    output_hash = compute_canonical_sha256(engine_output)

    if args.as_json:
        payload = {
            "engine_output": engine_output.model_dump(mode="json"),
            "markdown": render_res.markdown,
            "used_llm": render_res.used_llm,
            "validation_passed": render_res.validation_passed,
            "violations": render_res.violations,
            "input_hash": input_hash,
            "output_hash": output_hash,
            "explanation_hash": render_res.explanation_hash,
            "axis_completeness": evaluate_axis_completeness(_extract_cli_observations(engine_input)).to_dict(),
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(render_res.markdown)
        if render_res.violations:
            print("\n### Post-Processor Violations", file=sys.stderr)
            for violation in render_res.violations:
                print(f"- {violation}", file=sys.stderr)

    if not args.no_strict and not render_res.validation_passed:
        return 1
    return 0



def _extract_cli_observations(engine_input: Any) -> dict[str, Any]:
    raw_obs = getattr(engine_input, "observations", None)
    if raw_obs is None and isinstance(engine_input, dict):
        raw_obs = engine_input.get("observations")
    if not raw_obs:
        return {}

    obs_map: dict[str, Any] = {}
    if isinstance(raw_obs, dict):
        for k, v in raw_obs.items():
            obs_map[str(k)] = v
        return obs_map

    for item in raw_obs:
        marker = None
        status: Any = "MEASURED"
        if isinstance(item, dict):
            for m_key in ("entity", "marker", "gene", "factor", "symbol", "target"):
                if isinstance(item.get(m_key), str) and item[m_key].strip():
                    marker = item[m_key].strip()
                    break
            for s_key in ("direction", "status", "state", "level", "value"):
                if item.get(s_key) is not None:
                    status = item[s_key]
                    break
        else:
            for m_key in ("entity", "marker", "gene", "factor", "symbol", "target"):
                val = getattr(item, m_key, None)
                if isinstance(val, str) and val.strip():
                    marker = val.strip()
                    break
            for s_key in ("direction", "status", "state", "level", "value"):
                val = getattr(item, s_key, None)
                if val is not None:
                    status = val
                    break
        if marker:
            obs_map[marker] = status
    return obs_map

if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())




