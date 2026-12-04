from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
import sys
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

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

SETS_DIR = REPO_ROOT / "rules" / "sets"


def _iter_entries(collection: object) -> list[object]:
    if collection is None:
        return []
    if isinstance(collection, Mapping):
        return list(collection.values())
    if isinstance(collection, (list, tuple, set)):
        return list(collection)
    return []


def _extract_ids(collection: object) -> set[str]:
    if collection is None:
        return set()
    if isinstance(collection, Mapping):
        keys = {str(k) for k in collection.keys()}
        if keys:
            return keys
    ids: set[str] = set()
    for item in _iter_entries(collection):
        if isinstance(item, Mapping):
            for key in ("id", "hypothesis_id", "rule_id", "conflict_id", "measurement_id"):
                if key in item and item[key] is not None:
                    ids.add(str(item[key]))
                    break
        else:
            for attr in ("id", "hypothesis_id", "rule_id", "conflict_id", "measurement_id"):
                val = getattr(item, attr, None)
                if val is not None:
                    ids.add(str(val))
                    break
    return ids


def _extract_texts(
    collection: object,
    fields: tuple[str, ...] = ("title", "description", "rationale", "default_rationale", "measurement", "entity"),
) -> set[str]:
    texts: set[str] = set()
    for entry in _iter_entries(collection):
        if isinstance(entry, Mapping):
            for f in fields:
                if f in entry and entry[f] is not None:
                    texts.add(str(entry[f]))
        else:
            for f in fields:
                val = getattr(entry, f, None)
                if val is not None:
                    texts.add(str(val))
    return texts


def test_all_eight_rule_sets_exist_and_load() -> None:
    assert SETS_DIR.is_dir(), f"Missing rule sets directory: {SETS_DIR}"
    actual_dirs = sorted(p.name for p in SETS_DIR.iterdir() if p.is_dir())
    assert actual_dirs == sorted(EXPECTED_RULE_SETS), (
        f"Expected rule sets {sorted(EXPECTED_RULE_SETS)}, found {actual_dirs}"
    )

    bundles = {}
    for rs_id in EXPECTED_RULE_SETS:
        bundle = load_rules_bundle(SETS_DIR / rs_id)
        assert bundle is not None
        gov = getattr(bundle, "governance", None)
        assert getattr(gov, "rule_set_id", None) == rs_id
        assert getattr(gov, "version", None) == "0.1.0"
        bundles[rs_id] = bundle

    assert len(bundles) == 8


@pytest.mark.parametrize("rule_set_id", EXPECTED_RULE_SETS)
def test_each_rule_set_has_core_components(rule_set_id: str) -> None:
    bundle = load_rules_bundle(SETS_DIR / rule_set_id)

    hyp_ids = _extract_ids(getattr(bundle, "hypotheses", None))
    rule_ids = _extract_ids(getattr(bundle, "rules", None))
    conflict_ids = _extract_ids(getattr(bundle, "conflicts", None))
    disc_items = _extract_texts(getattr(bundle, "discriminating_measurements", None))

    assert len(hyp_ids) >= 2, f"{rule_set_id} should define at least 2 hypotheses"
    assert len(rule_ids) >= 1, f"{rule_set_id} should define at least 1 rule"
    assert len(conflict_ids) >= 1, f"{rule_set_id} should define at least 1 conflict"
    assert len(disc_items) >= 1, f"{rule_set_id} should define discriminating measurements"


def test_rule_sets_preserve_distinct_axes_and_ids() -> None:
    all_rule_ids: list[str] = []
    all_conflict_ids: list[str] = []
    hypothesis_signatures: dict[str, frozenset[str]] = {}
    discriminating_signatures: dict[str, frozenset[str]] = {}

    for rs_id in EXPECTED_RULE_SETS:
        bundle = load_rules_bundle(SETS_DIR / rs_id)
        r_ids = _extract_ids(getattr(bundle, "rules", None))
        c_ids = _extract_ids(getattr(bundle, "conflicts", None))
        all_rule_ids.extend(r_ids)
        all_conflict_ids.extend(c_ids)

        hypothesis_signatures[rs_id] = frozenset(
            _extract_texts(getattr(bundle, "hypotheses", None), fields=("title", "default_rationale", "description"))
        )
        discriminating_signatures[rs_id] = frozenset(
            _extract_texts(
                getattr(bundle, "discriminating_measurements", None),
                fields=("measurement_id", "measurement", "rationale", "id", "entity", "description"),
            )
        )

    assert len(all_rule_ids) == len(set(all_rule_ids)), "Duplicate rule IDs detected across rule sets"
    assert len(all_conflict_ids) == len(set(all_conflict_ids)), "Duplicate conflict IDs detected across rule sets"

    unique_hyp_sets = set(hypothesis_signatures.values())
    unique_disc_sets = set(discriminating_signatures.values())
    assert len(unique_hyp_sets) == len(EXPECTED_RULE_SETS), (
        "Hypotheses must be distinct across all 8 orthogonal rule sets"
    )
    assert len(unique_disc_sets) == len(EXPECTED_RULE_SETS), (
        "Discriminating measurements must be distinct across all 8 orthogonal rule sets"
    )
