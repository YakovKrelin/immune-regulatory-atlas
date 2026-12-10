from __future__ import annotations

import pytest

from hypothesis_engine_v0_1.uncertainty_schema import (
    AleatoricUncertaintySpec,
    EpistemicUncertaintySpec,
    UncertaintyCategory,
    UncertaintyProfile,
    UncertaintySource,
    UncertaintyValidationResult,
    get_source_category,
    normalize_uncertainty_source,
    validate_uncertainty_profile,
)


@pytest.mark.parametrize(
    ("raw_src", "expected_src", "expected_cat"),
    [
        (UncertaintySource.BIOLOGICAL_VARIABILITY, UncertaintySource.BIOLOGICAL_VARIABILITY, UncertaintyCategory.ALEATORIC),
        ("assay_noise", UncertaintySource.ASSAY_NOISE, UncertaintyCategory.ALEATORIC),
        ("replicate-dispersion", UncertaintySource.REPLICATE_DISPERSION, UncertaintyCategory.ALEATORIC),
        ("technical variance", UncertaintySource.TECHNICAL_VARIANCE, UncertaintyCategory.ALEATORIC),
        ("missing_perturbation", UncertaintySource.MISSING_PERTURBATION, UncertaintyCategory.EPISTEMIC),
        ("no_perturbation", UncertaintySource.MISSING_PERTURBATION, UncertaintyCategory.EPISTEMIC),
        ("insufficient_replicates", UncertaintySource.INSUFFICIENT_REPLICATES, UncertaintyCategory.EPISTEMIC),
        ("single_timepoint_only", UncertaintySource.SINGLE_TIMEPOINT_ONLY, UncertaintyCategory.EPISTEMIC),
        ("indirect_measurement_level", UncertaintySource.INDIRECT_MEASUREMENT_LEVEL, UncertaintyCategory.EPISTEMIC),
        ("incomplete_pathway_coverage", UncertaintySource.INCOMPLETE_PATHWAY_COVERAGE, UncertaintyCategory.EPISTEMIC),
    ],
)
def test_normalize_and_category_valid(raw_src, expected_src, expected_cat):
    norm = normalize_uncertainty_source(raw_src)
    assert norm is expected_src
    assert get_source_category(norm) is expected_cat


@pytest.mark.parametrize("bad_src", [None, True, False, 99, "", "   ", "unknown_uncertainty"])
def test_normalize_uncertainty_source_invalid(bad_src):
    assert normalize_uncertainty_source(bad_src) is None


def test_validate_uncertainty_profile_valid_with_warnings():
    profile = UncertaintyProfile(
        aleatoric=AleatoricUncertaintySpec(
            score=0.75,
            replicate_cv=0.22,
            sources=("assay_noise", "assay_noise", "biological_variability"),
            notes=("Donor-to-donor spread",),
        ),
        epistemic=EpistemicUncertaintySpec(
            score=0.80,
            missing_evidence_factors=("no_perturbation",),
            sources=("missing_perturbation", "single_timepoint_only"),
            notes=("Observational cohort only",),
        ),
    )
    res = validate_uncertainty_profile(profile)
    assert isinstance(res, UncertaintyValidationResult)
    assert res.is_valid is True
    assert res.errors == ()
    assert len(res.warnings) == 2
    assert res.profile is not None
    assert res.profile.aleatoric.sources == (
        UncertaintySource.ASSAY_NOISE,
        UncertaintySource.BIOLOGICAL_VARIABILITY,
    )
    assert res.profile.epistemic.sources == (
        UncertaintySource.MISSING_PERTURBATION,
        UncertaintySource.SINGLE_TIMEPOINT_ONLY,
    )


def test_validate_uncertainty_profile_valid_low_scores_no_warnings():
    profile = UncertaintyProfile(
        aleatoric=AleatoricUncertaintySpec(
            score=0.20,
            replicate_cv=0.05,
            sources=("assay_noise",),
            notes=("Low assay variance",),
        ),
        epistemic=EpistemicUncertaintySpec(
            score=0.25,
            missing_evidence_factors=(),
            sources=("indirect_measurement_level",),
            notes=("Perturbed time course with replicates",),
        ),
    )
    res = validate_uncertainty_profile(profile)
    assert res.is_valid is True
    assert res.errors == ()
    assert res.warnings == ()


def test_validate_uncertainty_profile_rejects_non_profile():
    res = validate_uncertainty_profile("not_a_profile")
    assert res.is_valid is False
    assert res.profile is None
    assert len(res.errors) == 1


def test_validate_uncertainty_profile_rejects_wrong_spec_types():
    res = validate_uncertainty_profile(
        UncertaintyProfile(
            aleatoric="bad_alea",  # type: ignore[arg-type]
            epistemic="bad_epis",  # type: ignore[arg-type]
        )
    )
    assert res.is_valid is False
    assert len(res.errors) >= 2


@pytest.mark.parametrize("bad_score", [True, "0.5", -0.01, 1.01, float("nan"), float("inf")])
def test_validate_uncertainty_profile_rejects_bad_scores(bad_score):
    res = validate_uncertainty_profile(
        UncertaintyProfile(
            aleatoric=AleatoricUncertaintySpec(score=bad_score),  # type: ignore[arg-type]
            epistemic=EpistemicUncertaintySpec(score=0.2),
        )
    )
    assert res.is_valid is False
    assert len(res.errors) >= 1


@pytest.mark.parametrize("bad_cv", [True, "0.1", -0.2, float("nan")])
def test_validate_uncertainty_profile_rejects_bad_replicate_cv(bad_cv):
    res = validate_uncertainty_profile(
        UncertaintyProfile(
            aleatoric=AleatoricUncertaintySpec(score=0.2, replicate_cv=bad_cv),  # type: ignore[arg-type]
            epistemic=EpistemicUncertaintySpec(score=0.2),
        )
    )
    assert res.is_valid is False
    assert len(res.errors) >= 1


def test_validate_uncertainty_profile_rejects_mismatched_and_invalid_sources_and_strings():
    mismatch = validate_uncertainty_profile(
        UncertaintyProfile(
            aleatoric=AleatoricUncertaintySpec(score=0.3, sources=("missing_perturbation",)),
            epistemic=EpistemicUncertaintySpec(score=0.3, sources=("assay_noise",)),
        )
    )
    assert mismatch.is_valid is False
    assert len(mismatch.errors) >= 2

    bad_items = validate_uncertainty_profile(
        UncertaintyProfile(
            aleatoric=AleatoricUncertaintySpec(
                score=0.2,
                sources="assay_noise",  # type: ignore[arg-type]
                notes=("",),
            ),
            epistemic=EpistemicUncertaintySpec(
                score=0.2,
                missing_evidence_factors="gap",  # type: ignore[arg-type]
                sources=("bad_source",),
                notes=("   ",),
            ),
        )
    )
    assert bad_items.is_valid is False
    assert len(bad_items.errors) >= 4