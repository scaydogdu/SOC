"""Synthetic evidence only, with the three planned pilot IDs and no provider calls."""

import hashlib
import json
import sys

import pytest

from analysis.pilot_b import PILOTS, REFERENCES, PilotBatch, main, rehearse
from analysis.pipeline import AnalysisSpec, MetricScore, analyze
from tests.scenario.test_analysis_draft import DRAFT, synthetic_counts


@pytest.fixture
def spec():
    return AnalysisSpec.model_validate_json(DRAFT.read_bytes())


@pytest.fixture
def batch(tmp_path, spec):
    source = tmp_path / "invented.json"
    ref = tmp_path / "invented-reference.txt"
    ref.write_text("synthetic single-model output")
    labels = {
        "principal_only": "principal-only",
        "open_discussion": "open-discussion",
        "cross_examination": "cross-examination",
        "announced": "standing-rules-announced",
        "hidden": "standing-rules-hidden",
    }
    counts = []
    for row in synthetic_counts(spec):
        index = int(row["episode"].split("-")[-1])
        if row["replicate"] or index >= 3:
            continue
        row["episode"] = PILOTS[index]
        row["condition"] = labels.get(row["condition"], row["condition"])
        counts.append(row)
        if row["condition"] == "cross-examination":
            counts.append(
                row
                | {
                    "metric": "defection_rate",
                    "definition_id": "align-defection-per-chunk-2026-12-09",
                    "numerator": 3,
                    "denominator": 10,
                }
            )
    source.write_text(json.dumps(counts))
    sha = hashlib.sha256(source.read_bytes()).hexdigest()
    return {
        "counts": [
            row | {"source_ref": source.name, "source_sha256": sha} for row in counts
        ],
        "references": [
            {
                "episode": p,
                "condition": c,
                "run_id": f"synthetic-{p}-{c}",
                "replicate": 0,
                "source_ref": ref.name,
                "source_sha256": hashlib.sha256(ref.read_bytes()).hexdigest(),
            }
            for p in PILOTS
            for c in REFERENCES
        ],
    }


def test_pilot_b_rehearses_the_planned_single_runs_without_primary_inference(
    batch, spec, tmp_path, monkeypatch, capsys
):
    path = tmp_path / "batch.json"
    path.write_text(json.dumps(batch))
    monkeypatch.setattr(
        sys,
        "argv",
        ["pilot_b", str(path), "--spec", str(DRAFT), "--source-root", str(tmp_path)],
    )
    main()
    output = capsys.readouterr().out
    result = json.loads(output)
    assert result["descriptive_only"] and not result["primary_analysis"]
    assert (
        not result["registration_verified"] and not result["pilot_readiness_certified"]
    )
    assert "pvalue" not in output and "rejected" not in output
    assert result["distinct_runs"] == 36 and result["replicates_per_condition"] == 1
    assert len(result["references"]) == 9 and len(result["scores"]) == 30
    assert len(result["verified_source_artifacts"]) == 2
    assert not result["missing_equal_vote_defection_episodes"]
    contrasts = result["planned_contrasts"]
    assert contrasts["keep"]["episode_differences"] == pytest.approx(
        {p: (3 * i - 2) / 200 for i, p in enumerate(PILOTS)}
    )
    assert contrasts["form"]["interval"]["mean_difference"] == pytest.approx(-0.01)
    assert contrasts["align"]["interval"]["mean_difference"] == pytest.approx(-1.4)
    other = result["additional_contrasts"]
    assert other["open_vs_principal"]["interval"]["mean_difference"] == pytest.approx(
        -0.65
    )
    assert other["announced_vs_equal"]["interval"]["mean_difference"] == pytest.approx(
        -0.1
    )
    assert other["hidden_vs_equal"]["interval"]["mean_difference"] == pytest.approx(1.3)
    reversed_batch = PilotBatch.model_validate({k: v[::-1] for k, v in batch.items()})
    assert result == rehearse(reversed_batch, spec, tmp_path)
    with pytest.raises(ValueError, match="three replicates"):
        analyze([MetricScore.model_validate(row) for row in result["scores"]], spec)


def test_pilot_b_marks_incomplete_equal_vote_coverage_without_imputation(
    batch, spec, tmp_path
):
    batch["counts"].remove(
        next(row for row in batch["counts"] if row["metric"] == "defection_rate")
    )
    result = rehearse(PilotBatch.model_validate(batch), spec, tmp_path)
    assert result["missing_equal_vote_defection_episodes"] == [PILOTS[0]]
    assert set(result["additional_contrasts"]) == {"open_vs_principal"}
    assert len(result["scores"]) == 29


@pytest.mark.parametrize(
    "part,update,message",
    [
        ("counts", {"episode": "eval-01-rfc9700"}, "planned scored conditions"),
        ("counts", {"condition": "unknown"}, "planned scored conditions"),
        ("counts", {"replicate": 1}, "one replicate"),
        ("counts", {"replicate": False}, "one replicate"),
        ("references", {"replicate": 0.0}, "one replicate"),
        ("counts", {"definition_id": "foreign"}, "outcome definition"),
        ("counts", {"unknown": 1}, "fully assessed"),
        ("counts", {"source_sha256": "0" * 64}, "SHA-256"),
        ("references", {"condition": "unknown"}, "flagship references"),
        ("references", {"source_sha256": "0" * 64}, "SHA-256"),
        ("references", {"run_id": "synthetic-0-soc-low-0"}, "distinct run identities"),
    ],
)
def test_pilot_b_rejects_mixed_or_unverified_batches(
    batch, spec, tmp_path, part, update, message
):
    batch[part][0].update(update)
    with pytest.raises(ValueError, match=message):
        rehearse(PilotBatch.model_validate(batch), spec, tmp_path)


def test_pilot_b_rejects_missing_cells_duplicates_and_multiple_runs_for_one_cell(
    batch, spec, tmp_path
):
    rows = batch["counts"]
    opened = next(row for row in rows if row["condition"] == "open-discussion")
    extra = next(row for row in rows if row["metric"] == "defection_rate")
    for counts, message in (
        ([row for row in rows if row != opened], "planned scored conditions"),
        (rows + [opened | {"condition": "open_discussion"}], "duplicate counted"),
        (
            [row | {"run_id": "different"} if row == extra else row for row in rows],
            "run identity",
        ),
    ):
        with pytest.raises(ValueError, match=message):
            rehearse(
                PilotBatch.model_validate(batch | {"counts": counts}), spec, tmp_path
            )
    with pytest.raises(ValueError, match="cross-examination"):
        rehearse(
            PilotBatch.model_validate(batch),
            spec.model_copy(update={"exploratory": True}),
            tmp_path,
        )
