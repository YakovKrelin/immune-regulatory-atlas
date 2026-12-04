import json
import os
import re
import subprocess
from pathlib import Path
import pytest
from hypothesis_engine_v0_1.schemas import HypothesisEngineInput


def _resolve_ref(schema: dict, root_schema: dict) -> dict:
    while isinstance(schema, dict) and "$ref" in schema:
        ref = schema["$ref"]
        parts = ref.lstrip("#/").split("/")
        cur = root_schema
        for p in parts:
            cur = cur[p]
        schema = cur
    return schema if isinstance(schema, dict) else {}


def _infer_entity(obs: dict, fallback: str = "IL6") -> str:
    for key in ("entity", "factor", "gene", "symbol", "target"):
        val = obs.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip().upper()
    obs_id = str(obs.get("observation_id") or "").strip()
    m = re.match(r"^obs-([a-z0-9]+)(?:-.+)?$", obs_id, flags=re.IGNORECASE)
    if m:
        return m.group(1).upper()
    return fallback


def _build_from_schema(schema: dict, root_schema: dict, symbol: str) -> dict:
    schema = _resolve_ref(schema, root_schema)
    props = schema.get("properties", {})
    required = set(schema.get("required", []))
    obj: dict = {}

    for name, prop in props.items():
        resolved = _resolve_ref(prop, root_schema)
        if name not in required and "default" in resolved:
            continue
        if "enum" in resolved and resolved["enum"]:
            obj[name] = resolved["enum"][0]
            continue

        ptype = resolved.get("type", "string")
        if ptype == "string":
            if "symbol" in name or name in {"gene", "target_gene", "entity", "factor", "name"}:
                obj[name] = symbol
            elif name == "direction":
                obj[name] = "up"
            elif name == "assay":
                obj[name] = "rna_seq"
            else:
                obj[name] = f"{name}_{symbol.lower()}"
        elif ptype in {"number", "integer"}:
            obj[name] = 1.0 if ptype == "number" else 1
        elif ptype == "boolean":
            obj[name] = True
        elif ptype == "array":
            obj[name] = []
        elif ptype == "object":
            obj[name] = _build_from_schema(resolved, root_schema, symbol)

    return obj


def _extract_oxygen_hint(raw_ctx: dict) -> str | None:
    cond_val = raw_ctx.get("condition")
    if isinstance(cond_val, str):
        m = re.search(r"(\d+(?:\.\d+)?)\s*(?:pct|%|o2)", cond_val, flags=re.IGNORECASE)
        if m:
            return f"{m.group(1)}%"
    for k in ("oxygen", "oxygen_level"):
        v = raw_ctx.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return None


def build_input_payload(raw: dict, root_schema: dict) -> HypothesisEngineInput:
    inp = raw.get("input", raw)
    if not isinstance(inp, dict):
        inp = {}
    raw_obs = inp.get("observations") or []
    entities = [_infer_entity(o) for o in raw_obs if isinstance(o, dict)]
    primary_target = "IL6" if "IL6" in entities else (entities[0] if entities else "IL6")

    props = root_schema.get("properties", {})
    payload: dict = {"query_id": raw.get("case_id") or "case_unknown"}

    if "target" in props:
        payload["target"] = _build_from_schema(props["target"], root_schema, primary_target)

    if "context" in props:
        ctx_schema = _resolve_ref(props["context"], root_schema)
        ctx_props = ctx_schema.get("properties", {})
        ctx_obj = _build_from_schema(ctx_schema, root_schema, primary_target)
        raw_ctx = inp.get("context") if isinstance(inp.get("context"), dict) else {}

        for k in ("organism", "cell_type", "cell_subtype", "tissue", "compartment", "timepoint", "sample_type"):
            if k in ctx_props and k in raw_ctx:
                ctx_obj[k] = raw_ctx[k]

        if "condition" in ctx_props:
            cond_schema = _resolve_ref(ctx_props["condition"], root_schema)
            cond_props = cond_schema.get("properties", {})
            cond_obj = _build_from_schema(cond_schema, root_schema, primary_target)
            for k in cond_props:
                if k not in cond_schema.get("required", []):
                    cond_obj[k] = None
            o2_hint = _extract_oxygen_hint(raw_ctx)
            if o2_hint:
                if "oxygen" in cond_props:
                    cond_obj["oxygen"] = o2_hint
                if "oxygen_level" in cond_props:
                    cond_obj["oxygen_level"] = o2_hint
            if "duration" in cond_props and raw_ctx.get("timepoint"):
                cond_obj["duration"] = str(raw_ctx["timepoint"])
            ctx_obj["condition"] = cond_obj

        if "study_design" in ctx_props:
            sd_schema = _resolve_ref(ctx_props["study_design"], root_schema)
            sd_props = sd_schema.get("properties", {})
            sd_obj = _build_from_schema(sd_schema, root_schema, primary_target)
            for k in sd_props:
                if k not in sd_schema.get("required", []):
                    sd_obj[k] = None
            if "control" in sd_props:
                has_ctrl = raw_ctx.get("has_control")
                sd_obj["control"] = "matched_control" if has_ctrl is not False else "no_control_specified"
            ctx_obj["study_design"] = sd_obj

        payload["context"] = ctx_obj

    obs_prop = _resolve_ref(props.get("observations", {}), root_schema)
    item_schema = _resolve_ref(obs_prop.get("items", {}), root_schema)
    item_props = item_schema.get("properties", {})
    built_obs = []
    for idx, item in enumerate(raw_obs, start=1):
        if not isinstance(item, dict):
            continue
        ent = _infer_entity(item, primary_target)
        obs = _build_from_schema(item_schema, root_schema, ent)
        for k, v in item.items():
            if k in item_props and k not in {"entity", "factor", "gene", "symbol", "direction"}:
                obs[k] = v
        for ent_key in ("entity", "factor", "gene", "symbol"):
            if ent_key in item_props:
                obs[ent_key] = ent
        if "direction" in item_props and item.get("direction") == "support":
            obs["direction"] = "up"
        if "observation_id" in item_props and not item.get("observation_id"):
            obs["observation_id"] = f"obs_{idx:03d}"
        built_obs.append(obs)

    payload["observations"] = built_obs if built_obs else [_build_from_schema(item_schema, root_schema, primary_target)]
    return HypothesisEngineInput.model_validate(payload)


def _extract_mode(out_data: dict) -> str:
    for container_key in ("engine_output", "result", "output"):
        sub = out_data.get(container_key)
        if isinstance(sub, dict):
            for mkey in ("inference_mode", "mode"):
                if sub.get(mkey):
                    return str(sub[mkey])
    for mkey in ("inference_mode", "mode"):
        if out_data.get(mkey):
            return str(out_data[mkey])
    md = out_data.get("markdown") or ""
    m = re.search(r"\*\*Inference Mode:\*\*\s*`([^`]+)`", md)
    if m:
        return m.group(1)
    return ""


CASES_DIR = Path(__file__).resolve().parent / "biological_cases"
CASE_FILES = sorted(CASES_DIR.glob("*.json"))


@pytest.mark.parametrize("case_path", CASE_FILES, ids=lambda p: p.stem)
def test_biological_case_schema_and_mode(case_path: Path, tmp_path: Path) -> None:
    raw = json.loads(case_path.read_text(encoding="utf-8-sig"))
    expected_mode = (raw.get("expected") or {}).get("mode")

    validated = build_input_payload(raw, HypothesisEngineInput.model_json_schema())
    in_file = tmp_path / f"{case_path.stem}_input.json"
    in_file.write_text(validated.model_dump_json(indent=2), encoding="utf-8")

    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    proc = subprocess.run(
        [os.sys.executable, "-m", "hypothesis_engine_v0_1.cli", str(in_file), "--json"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    assert proc.returncode == 0, f"CLI failed for {case_path.name}: {proc.stderr or proc.stdout}"

    out_data = json.loads((proc.stdout or "").lstrip("\ufeff").strip())
    assert out_data.get("validation_passed") is True
    if expected_mode:
        assert _extract_mode(out_data) == expected_mode
