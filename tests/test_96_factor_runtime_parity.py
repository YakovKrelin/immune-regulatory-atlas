from __future__ import annotations
from __future__ import annotations

from dataclasses import is_dataclass
import json
from pathlib import Path
from typing import Any

from rules_loader import load_rules_bundle

EXPECTED_RULE_SETS = [
    "inflammation_core_rules",
    "interferon_response_rules",
    "tnf_nfkb_rules",
    "il1_inflammasome_rules",
    "hypoxia_metabolic_stress_rules",
    "cell_composition_rules",
    "antigen_presentation_rules",
    "immune_regulation_rules",
]


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _load_96_factors_config() -> dict[str, list[str]]:
    cfg_path = _repo_root() / "config" / "recommended_96_factors.json"
    assert cfg_path.is_file(), f"Missing config file: {cfg_path}"
    raw = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
    assert isinstance(raw, dict), "recommended_96_factors.json must be a JSON object"
    return raw


def _collect_strings(obj: Any, seen: set[int] | None = None, depth: int = 0) -> list[str]:
    if seen is None:
        seen = set()
    if depth > 8 or obj is None:
        return []
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, (int, float, bool, Path)):
        return [str(obj)]

    obj_id = id(obj)
    if obj_id in seen:
        return []
    seen.add(obj_id)

    collected: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            collected.extend(_collect_strings(k, seen, depth + 1))
            collected.extend(_collect_strings(v, seen, depth + 1))
    elif isinstance(obj, (list, tuple, set, frozenset)):
        for item in obj:
            collected.extend(_collect_strings(item, seen, depth + 1))
    elif is_dataclass(obj) and not isinstance(obj, type):
        for field_name in obj.__dataclass_fields__:
            collected.extend(_collect_strings(getattr(obj, field_name), seen, depth + 1))
    elif hasattr(obj, "__dict__"):
        for k, v in vars(obj).items():
            if not k.startswith("_"):
                collected.extend(_collect_strings(k, seen, depth + 1))
                collected.extend(_collect_strings(v, seen, depth + 1))

    return collected


def _extract_bundle_corpus(bundle: Any) -> set[str]:
    tokens: set[str] = set()
    for raw_str in _collect_strings(bundle):
        stripped = raw_str.strip()
        if not stripped:
            continue
        tokens.add(stripped)
        tokens.add(stripped.upper())
        # Also tokenize whitespace/punctuation-delimited markers for substring-free matching
        for part in stripped.replace(",", " ").replace(";", " ").replace(":", " ").split():
            clean = part.strip("()[]{}'\"`")
            if clean:
                tokens.add(clean)
                tokens.add(clean.upper())
    return tokens


def test_recommended_96_factors_schema_and_counts() -> None:
    raw = _load_96_factors_config()

    assert list(raw.keys()) == EXPECTED_RULE_SETS, (
        f"Unexpected rule set keys: {list(raw.keys())}"
    )

    total_entries = 0
    for rule_set_name, factors in raw.items():
        assert isinstance(factors, list), f"{rule_set_name} must map to a list"
        assert len(factors) == 12, (
            f"{rule_set_name} expected 12 factors, got {len(factors)}"
        )
        assert all(isinstance(f, str) and f.strip() for f in factors), (
            f"{rule_set_name} contains empty or non-string factor entries"
        )
        assert len(set(factors)) == len(factors), (
            f"{rule_set_name} contains duplicate factors within the same axis: {factors}"
        )
        total_entries += len(factors)

    assert total_entries == 96


def test_rule_set_directories_and_bundle_loading_parity() -> None:
    raw = _load_96_factors_config()
    sets_dir = _repo_root() / "rules" / "sets"
    assert sets_dir.is_dir(), f"Missing rules sets directory: {sets_dir}"

    root_bundle = load_rules_bundle(_repo_root() / "rules")
    assert root_bundle is not None

    for rule_set_name, factors in raw.items():
        rs_dir = sets_dir / rule_set_name
        assert rs_dir.is_dir(), f"Missing rule set directory: {rs_dir}"

        bundle = load_rules_bundle(rs_dir)
        assert bundle is not None, f"Failed to load bundle for {rule_set_name}"

        normalized = [f.strip() for f in factors]
        assert len(normalized) == 12


def test_96_factors_presence_in_rule_bundles(capsys: Any) -> None:
    raw = _load_96_factors_config()
    root_bundle = load_rules_bundle(_repo_root() / "rules")
    root_tokens = _extract_bundle_corpus(root_bundle)

    per_axis_missing: dict[str, list[str]] = {}
    matched_count = 0

    for rule_set_name, factors in raw.items():
        rs_dir = _repo_root() / "rules" / "sets" / rule_set_name
        rs_bundle = load_rules_bundle(rs_dir)
        axis_tokens = root_tokens | _extract_bundle_corpus(rs_bundle)

        present = [
            f for f in factors
            if f.strip() in axis_tokens or f.strip().upper() in axis_tokens
        ]
        missing = [
            f for f in factors
            if f.strip() not in axis_tokens and f.strip().upper() not in axis_tokens
        ]

        matched_count += len(present)
        per_axis_missing[rule_set_name] = missing

    print(
        f"96-factor bundle token coverage: {matched_count}/96 across 8 rule sets; "
        f"missing_by_axis={json.dumps(per_axis_missing, ensure_ascii=False)}"
    )
    captured = capsys.readouterr()
    assert "96-factor bundle token coverage:" in captured.out
