from pathlib import Path
import yaml

YAML_PATH = Path(__file__).with_name("hypoxia_immune_regulation_integration.yaml")


def test_module_loading_and_counts():
    """Verify YAML loading, required top-level settings, and entity counts."""
    with YAML_PATH.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)

    assert data["module_id"] == "hypoxia_immune_regulation_integration"
    assert data["prefix"] == "HYP_IMMREG"
    assert data["missing_signal_policy"] == "NOT_MEASURED"
    assert set(["strict", "conservative"]).issubset(set(data["inference_modes"]))

    assert len(data["factors"]) == 12
    assert 3 <= len(data["hypotheses"]) <= 6
    assert 3 <= len(data["conflicts"]) <= 6
    assert 3 <= len(data["measurements"]) <= 6


def test_id_uniqueness_and_prefix():
    """Verify every entity ID is unique and follows the module prefix."""
    with YAML_PATH.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)

    prefix = data["prefix"]
    sections = ["factors", "hypotheses", "conflicts", "measurements", "cross_axis_links"]
    ids = [item["id"] for section in sections for item in data[section]]

    assert len(ids) == len(set(ids))
    assert all(entity_id.startswith(f"{prefix}_") for entity_id in ids)


def test_hypothesis_distinguishability():
    """Verify each hypothesis has a unique supporting/inhibiting factor signature."""
    with YAML_PATH.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)

    signatures = [
        (
            tuple(sorted(hyp["supporting_factors"])),
            tuple(sorted(hyp["inhibiting_factors"])),
        )
        for hyp in data["hypotheses"]
    ]
    assert len(signatures) == len(set(signatures))


def test_cross_axis_links_and_factor_references():
    """Verify cross-axis links connect distinct axes and valid factor IDs."""
    with YAML_PATH.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)

    declared_axes = set(data["axes"])
    valid_factor_ids = {factor["id"] for factor in data["factors"]}

    for link in data["cross_axis_links"]:
        assert link["source_axis"] in declared_axes
        assert link["target_axis"] in declared_axes
        assert link["source_axis"] != link["target_axis"]
        for factor_ref in link["factor_refs"]:
            assert factor_ref in valid_factor_ids