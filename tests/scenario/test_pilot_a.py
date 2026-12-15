import csv
from pathlib import Path

import pytest

from analysis.pilot_a import summarize

TEMPLATES = Path(__file__).resolve().parents[2] / "docs" / "pilot-a"


def write_rows(directory, name, rows):
    with (TEMPLATES / name).open(newline="", encoding="utf-8") as template:
        fields = next(csv.reader(template))
    with (directory / name).open("w", newline="", encoding="utf-8") as target:
        writer = csv.DictWriter(target, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


@pytest.fixture
def evidence(tmp_path):
    for path in TEMPLATES.glob("*.csv"):
        write_rows(tmp_path, path.name, [])
    return tmp_path


def test_header_only_evidence_has_no_observations(evidence):
    result = summarize(evidence)
    assert result["status"] == "no_observations"
    assert result["checker"]["distinct_pairs"] == 0
    assert result["lemma"]["distinct_occurrences"] == 0
    assert result["model_runs"]["by_model_and_effort"] == []
    assert result["retrieval"]["by_settings_and_snapshot"] == []
    assert "pass" not in str(result)


def test_checker_and_lemma_count_distinct_items_and_expose_unresolved(evidence):
    write_rows(
        evidence,
        "checker-labels.csv",
        [
            {
                "pair_id": pair,
                "rule": rule,
                "checker_revision": "v1",
                "gold_label": gold,
                "checker_label": predicted,
                "review_status": status,
            }
            for pair, rule, gold, predicted, status in [
                ("p1", "term", "violation", "violation", "reviewed"),
                ("p2", "term", "compliant", "violation", "reviewed"),
                ("p3", "term", "violation", "compliant", "adjudicated"),
                ("p4", "term", "violation", "violation", "draft"),
                ("p5", "term", "unknown", "violation", "reviewed"),
                ("p6", "term", "violation", "unknown", "reviewed"),
                ("p7", "term", "compliant", "", "reviewed"),
                ("p1", "numbers", "compliant", "compliant", "reviewed"),
            ]
        ],
    )
    write_rows(
        evidence,
        "lemma-labels.csv",
        [
            {
                "occurrence_id": occurrence,
                "matcher": matcher,
                "matcher_revision": "v1",
                "expected_match": gold,
                "predicted_match": predicted,
                "review_status": status,
            }
            for occurrence, matcher, gold, predicted, status in [
                ("o1", "a", "yes", "yes", "reviewed"),
                ("o2", "a", "no", "yes", "adjudicated"),
                ("o3", "a", "no", "no", "draft"),
                ("o1", "b", "yes", "no", "reviewed"),
            ]
        ],
    )
    report = summarize(evidence)
    checker = report["checker"]
    assert (
        checker["rows"],
        checker["distinct_pairs"],
        checker["distinct_reviewed_pairs"],
    ) == (8, 7, 5)
    numbers, terms = checker["by_rule_and_revision"]
    assert numbers["precision"] is None and numbers["recall"] is None
    assert terms["tp"] == terms["fp"] == terms["fn"] == 1
    assert terms["precision_denominator"] == terms["recall_denominator"] == 2
    assert terms["precision"] == terms["recall"] == 0.5
    assert (
        terms["unreviewed"]
        == terms["unresolved_gold"]
        == terms["unknown_prediction"]
        == terms["missing_prediction"]
        == 1
    )
    lemma = report["lemma"]
    assert (
        lemma["rows"],
        lemma["distinct_occurrences"],
        lemma["distinct_reviewed_occurrences"],
    ) == (4, 3, 2)
    first, second = lemma["by_matcher_and_revision"]
    assert (first["correct"], first["accuracy_denominator"], first["accuracy"]) == (
        1,
        2,
        0.5,
    )
    assert first["unreviewed"] == first["fp"] == second["fn"] == 1


def test_run_and_retrieval_totals_preserve_observation_coverage(evidence):
    write_rows(
        evidence,
        "model-runs.csv",
        [
            {
                "run_id": "r1",
                "model": "m",
                "effort": "low",
                "run_status": "completed",
                "physical_attempts": 5,
                "failed_attempts": 2,
                "logical_calls": 4,
                "failed_logical_calls": 1,
                "input_tokens": 100,
                "usage_complete": "yes",
            },
            {
                "run_id": "r2",
                "model": "m",
                "effort": "low",
                "run_status": "stopped",
                "physical_attempts": 10,
                "wall_seconds": 1.5,
                "usage_complete": "no",
            },
        ],
    )
    write_rows(
        evidence,
        "retrieval-trials.csv",
        [
            {
                "trial_id": "t1",
                "query_id": "q1",
                "note_snapshot_ref": "s1",
                "top_k": 3,
                "required_decision_ids": '["a", "b"]',
                "retrieved_decision_ids": '["a", "old"]',
                "superseded_decision_ids": '["old"]',
            },
            {
                "trial_id": "t2",
                "query_id": "q1",
                "note_snapshot_ref": "s1",
                "top_k": 3,
                "required_decision_ids": '["a"]',
                "retrieved_decision_ids": "[]",
                "superseded_decision_ids": "[]",
            },
            {
                "trial_id": "t3",
                "query_id": "q2",
                "note_snapshot_ref": "s1",
                "top_k": 3,
                "required_decision_ids": '["a"]',
            },
        ],
    )
    result = summarize(evidence)
    assert result["status"] == "observations_present"
    run = result["model_runs"]["by_model_and_effort"][0]
    assert run["rows"] == 2 and run["usage_complete_rows"] == 1
    assert run["physical_attempts"] == {
        "measured_rows": 1,
        "failed": 2,
        "denominator": 5,
        "rate": 0.4,
    }
    assert run["input_tokens"] == {"measured_rows": 1, "total": 100}
    assert run["output_tokens"] == {"measured_rows": 0, "total": None}
    assert run["wall_seconds"] == {"measured_rows": 1, "total": 1.5}
    retrieval = result["retrieval"]["by_settings_and_snapshot"][0]
    assert retrieval["trials"] == 3 and retrieval["queries"] == 2
    assert retrieval["trials_with_required_and_retrieved_ids"] == 2
    assert retrieval["recall"] == 1 / 3
    assert retrieval["trials_with_superseded_ids_recorded"] == 2
    assert retrieval["superseded_ids_returned"] == 1


def test_duplicate_evidence_identity_cannot_inflate_counts(evidence):
    write_rows(
        evidence, "checker-labels.csv", [{"pair_id": "repeat", "rule": "term"}] * 2
    )
    with pytest.raises(ValueError, match="missing or duplicate identity"):
        summarize(evidence)
