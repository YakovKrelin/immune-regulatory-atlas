from pathlib import Path
import pytest
import yaml

YAML_PATH = Path(__file__).with_name("immune_regulation_tumor_microenvironment_integration.yaml")


@pytest.fixture(scope="module")
def module_data() -> dict:
    """Load and parse the immune_regulation_tumor_microenvironment_integration YAML module."""
    assert YAML_PATH.is_file(), f"YAML file not found: {YAML_PATH}"
    with YAML_PATH.open("r", encoding="utf-8") as handle:
        loaded = yaml.safe_load(handle)
    assert isinstance(loaded, dict), "Top-level YAML document must be a mapping"
    return loaded


def test_loading_and_counts(module_data: dict):
    """Verify module metadata, policy settings, and required entity counts."""
    assert module_data["module_id"] == "immune_regulation_tumor_microenvironment_integration"
    assert module_data["prefix"] == "IMM_TME"
    assert module_data["missing_signal_policy"] == "NOT_MEASURED"
    assert {"strict", "conservative"}.issubset(set(module_data["inference_modes"]))

    assert len(module_data["factors"]) == 12
    assert 3 <= len(module_data["hypotheses"]) <= 6
    assert 3 <= len(module_data["conflicts"]) <= 6
    assert 3 <= len(module_data["measurements"]) <= 6
    assert len(module_data["cross_axis_links"]) >= 1

    for factor in module_data["factors"]:
        assert factor["on_not_measured"] == "NOT_MEASURED"


def test_id_uniqueness_and_prefix(module_data: dict):
    """Verify all entity IDs are unique across sections and use the IMM_TME prefix."""
    prefix = module_data["prefix"]
    sections = ["factors", "hypotheses", "conflicts", "measurements", "cross_axis_links"]
    collected_ids = [
        item["id"]
        for section in sections
        for item in module_data[section]
    ]

    assert len(collected_ids) == len(set(collected_ids)), "Duplicate IDs detected"
    assert all(entity_id.startswith(f"{prefix}_") for entity_id in collected_ids)


def test_hypothesis_distinguishability(module_data: dict):
    """Verify each hypothesis has a distinct factor signature and non-empty support."""
    signatures = []
    for hyp in module_data["hypotheses"]:
        supporting = tuple(sorted(hyp.get("supporting_factors", [])))
        inhibiting = tuple(sorted(hyp.get("inhibiting_factors", [])))
        assert len(supporting) >= 1, f"Hypothesis {hyp['id']} must list supporting factors"
        signatures.append((supporting, inhibiting))

    assert len(signatures) == len(set(signatures)), "Hypotheses must be distinguishable"


def test_cross_axis_links_and_references(module_data: dict):
    """Verify cross-axis links connect distinct declared axes and valid factor IDs."""
    declared_axes = set(module_data["axes"])
    valid_factor_ids = {factor["id"] for factor in module_data["factors"]}

    for link in module_data["cross_axis_links"]:
        src = link["source_axis"]
        dst = link["target_axis"]
        assert src in declared_axes, f"Undeclared source_axis '{src}' in {link['id']}"
        assert dst in declared_axes, f"Undeclared target_axis '{dst}' in {link['id']}"
        assert src != dst, f"Cross-axis link {link['id']} must connect distinct axes"
        assert len(link["factor_refs"]) >= 1, f"Link {link['id']} must reference factors"
        for factor_ref in link["factor_refs"]:
            assert factor_ref in valid_factor_ids, f"Invalid factor_ref '{factor_ref}' in {link['id']}"
