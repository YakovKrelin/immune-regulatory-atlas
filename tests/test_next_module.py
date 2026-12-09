from dataclasses import FrozenInstanceError
import pytest

from hypothesis_engine_v0_1.next_module import ModuleConfig, normalize_score


def test_module_config_defaults_and_immutability() -> None:
    cfg = ModuleConfig()
    assert cfg.min_confidence == pytest.approx(0.0)
    assert cfg.scale_factor == pytest.approx(1.0)

    with pytest.raises(FrozenInstanceError):
        cfg.scale_factor = 2.0  # type: ignore[misc]


@pytest.mark.parametrize("bad_min", [-0.01, 1.01, float("nan")])
def test_module_config_rejects_invalid_min_confidence(bad_min: float) -> None:
    with pytest.raises(ValueError, match="min_confidence"):
        ModuleConfig(min_confidence=bad_min)


@pytest.mark.parametrize("bad_scale", [0.0, -1.5, float("nan"), float("inf"), float("-inf")])
def test_module_config_rejects_invalid_scale_factor(bad_scale: float) -> None:
    with pytest.raises(ValueError, match="scale_factor"):
        ModuleConfig(scale_factor=bad_scale)


@pytest.mark.parametrize("bad_conf", [-0.1, 1.2, float("nan")])
def test_normalize_score_rejects_invalid_confidence(bad_conf: float) -> None:
    with pytest.raises(ValueError, match="confidence"):
        normalize_score(0.8, bad_conf)


def test_normalize_score_below_min_confidence_and_none_score() -> None:
    cfg = ModuleConfig(min_confidence=0.5, scale_factor=1.5)
    assert normalize_score(0.9, 0.3, cfg) is None
    assert normalize_score(None, 0.7, cfg) is None


@pytest.mark.parametrize("bad_score", [float("nan"), float("inf"), float("-inf")])
def test_normalize_score_rejects_non_finite_score(bad_score: float) -> None:
    with pytest.raises(ValueError, match="raw_score"):
        normalize_score(bad_score, 0.8)


def test_normalize_score_computes_weighted_value() -> None:
    cfg = ModuleConfig(min_confidence=0.2, scale_factor=2.0)
    result = normalize_score(0.5, 0.75, cfg)
    assert result == pytest.approx(0.75)