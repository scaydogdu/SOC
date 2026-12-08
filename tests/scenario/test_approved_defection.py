import pytest

from analysis.pipeline import (
    AnalysisSpec,
    MetricCount,
    MetricScore,
    analyze,
    normalize_counts,
)
from tests.scenario.test_analysis_pipeline import scores, spec

DEFINITION = "align-defection-per-chunk-2026-12-09"


def test_approved_defections_per_chunk_may_exceed_one_without_relaxing_accuracy_ranges():
    count = MetricCount(
        episode="E0",
        condition="announced",
        replicate=0,
        run_id="fixture",
        metric="defection_rate",
        definition_id=DEFINITION,
        numerator=5,
        denominator=2,
        unknown=0,
        assessor="synthetic-author",
        source_ref="fixture",
        source_sha256="a" * 64,
    )
    normalized = normalize_counts([count])[0]
    assert normalized.score == 2.5 and normalized.definition_id == DEFINITION
    assert MetricScore.model_validate(normalized.model_dump()).score == 2.5
    for metric in ("resolution_accuracy", "commitment_continuity"):
        with pytest.raises(ValueError):
            MetricScore.model_validate(normalized.model_dump() | {"metric": metric})
        with pytest.raises(ValueError, match="exceeds"):
            normalize_counts([count.model_copy(update={"metric": metric})])


def test_primary_driver_preserves_count_rate_differences_above_one():
    raw = spec().model_dump(mode="json")
    for contrast in raw["contrasts"]:
        if contrast["experiment"] == "align":
            contrast["definition_id"] = DEFINITION
    rows = [
        MetricScore.model_validate(
            row.model_dump()
            | {
                "definition_id": DEFINITION,
                "score": 2.5 if row.condition == "announced" else 3.0,
            }
        )
        if row.metric == "defection_rate"
        else row
        for row in scores()
    ]
    report = analyze(rows, AnalysisSpec.model_validate(raw))
    assert report["tests"]["align"]["test"]["mean_difference"] == -0.5
    assert report["tests"]["align"]["definition_id"] == DEFINITION
    assert not report["registration_verified"]
