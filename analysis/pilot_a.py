"""Summarize the Pilot A evidence CSVs without judging pilot readiness."""

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from pathlib import Path

type Row = dict[str, str]

RULES = ("ids", "verbatim", "bcp14", "numbers", "term", "forbidden")
REVIEWED = {"reviewed", "adjudicated"}


def read_rows(path: Path, identity: Sequence[str]) -> list[Row]:
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        fields = reader.fieldnames or []
        if len(set(fields)) != len(fields) or not set(identity) <= set(fields):
            raise ValueError(f"{path.name} has an invalid header")
        rows = []
        seen = set()
        for raw in reader:
            if None in raw or None in raw.values():
                raise ValueError(
                    f"{path.name}:{reader.line_num} has the wrong row width"
                )
            row = {key: value.strip() for key, value in raw.items()}
            key = tuple(row[field] for field in identity)
            if not key[0] or key in seen:
                raise ValueError(
                    f"{path.name}:{reader.line_num} has a missing or duplicate identity"
                )
            seen.add(key)
            rows.append(row)
    return rows


def by_fields(rows: Sequence[Row], *fields: str) -> list[tuple[Row, list[Row]]]:
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[field] for field in fields)].append(row)
    return [
        (dict(zip(fields, key, strict=True)), groups[key]) for key in sorted(groups)
    ]


def ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def label_counts(
    rows: Sequence[Row],
    gold_field: str,
    prediction_field: str,
    positive: str,
    negative: str,
) -> dict[str, int]:
    counts = dict.fromkeys(
        (
            "tp",
            "fp",
            "fn",
            "tn",
            "unreviewed",
            "unresolved_gold",
            "unknown_prediction",
            "missing_prediction",
        ),
        0,
    )
    outcomes = {
        (positive, positive): "tp",
        (negative, positive): "fp",
        (positive, negative): "fn",
        (negative, negative): "tn",
    }
    for row in rows:
        gold, prediction = row[gold_field], row[prediction_field]
        for label in (gold, prediction):
            if label not in {positive, negative, "unknown", ""}:
                raise ValueError(f"Invalid label in {gold_field}/{prediction_field}")
        if row["review_status"] not in REVIEWED:
            counts["unreviewed"] += 1
        elif gold not in {positive, negative}:
            counts["unresolved_gold"] += 1
        elif prediction == "unknown":
            counts["unknown_prediction"] += 1
        elif not prediction:
            counts["missing_prediction"] += 1
        else:
            counts[outcomes[gold, prediction]] += 1
    return counts


def checker_report(rows: Sequence[Row]) -> dict:
    if any(row["rule"] not in RULES for row in rows):
        raise ValueError("Invalid checker rule")
    results = []
    for key, group in by_fields(rows, "rule", "checker_revision"):
        counts = label_counts(
            group, "gold_label", "checker_label", "violation", "compliant"
        )
        tp, fp, fn = (counts[name] for name in ("tp", "fp", "fn"))
        results.append(
            {
                **key,
                "rows": len(group),
                **counts,
                "precision_denominator": tp + fp,
                "precision": ratio(tp, tp + fp),
                "recall_denominator": tp + fn,
                "recall": ratio(tp, tp + fn),
            }
        )
    reviewed = {
        row["pair_id"]
        for row in rows
        if row["review_status"] in REVIEWED
        and row["gold_label"] in {"violation", "compliant"}
    }
    return {
        "rows": len(rows),
        "distinct_pairs": len({row["pair_id"] for row in rows}),
        "distinct_reviewed_pairs": len(reviewed),
        "by_rule_and_revision": results,
    }


def lemma_report(rows: Sequence[Row]) -> dict:
    results = []
    for key, group in by_fields(rows, "matcher", "matcher_revision"):
        counts = label_counts(group, "expected_match", "predicted_match", "yes", "no")
        correct = counts["tp"] + counts["tn"]
        assessed = correct + counts["fp"] + counts["fn"]
        results.append(
            {
                **key,
                "rows": len(group),
                **counts,
                "correct": correct,
                "accuracy_denominator": assessed,
                "accuracy": ratio(correct, assessed),
            }
        )
    reviewed = {
        row["occurrence_id"]
        for row in rows
        if row["review_status"] in REVIEWED and row["expected_match"] in {"yes", "no"}
    }
    return {
        "rows": len(rows),
        "distinct_occurrences": len({row["occurrence_id"] for row in rows}),
        "distinct_reviewed_occurrences": len(reviewed),
        "by_matcher_and_revision": results,
    }


def number[T: (int, float)](value: str, convert: Callable[[str], T]) -> T | None:
    if not value:
        return None
    result = convert(value)
    if result < 0 or (isinstance(result, float) and not math.isfinite(result)):
        raise ValueError("Measurements must be finite and nonnegative")
    return result


def measurements[T: (int, float)](
    rows: Sequence[Row], field: str, convert: Callable[[str], T]
) -> dict:
    values = [
        value for row in rows if (value := number(row[field], convert)) is not None
    ]
    return {"measured_rows": len(values), "total": sum(values) if values else None}


def failures(rows: Sequence[Row], total_field: str, failed_field: str) -> dict:
    measured = failed = denominator = 0
    for row in rows:
        total = number(row[total_field], int)
        errors = number(row[failed_field], int)
        if total is not None and errors is not None:
            if errors > total:
                raise ValueError(f"{failed_field} exceeds {total_field}")
            measured += 1
            denominator += total
            failed += errors
    return {
        "measured_rows": measured,
        "failed": failed,
        "denominator": denominator,
        "rate": ratio(failed, denominator),
    }


def run_report(rows: Sequence[Row]) -> dict:
    return {
        "rows": len(rows),
        "distinct_runs": len({row["run_id"] for row in rows}),
        "by_model_and_effort": [
            {
                **key,
                "rows": len(group),
                "run_statuses": dict(
                    Counter(row["run_status"] or "missing" for row in group)
                ),
                "usage_complete_rows": sum(
                    row["usage_complete"] == "yes" for row in group
                ),
                "physical_attempts": failures(
                    group, "physical_attempts", "failed_attempts"
                ),
                "logical_calls": failures(
                    group, "logical_calls", "failed_logical_calls"
                ),
                "wall_seconds": measurements(group, "wall_seconds", float),
                "input_tokens": measurements(group, "input_tokens", int),
                "output_tokens": measurements(group, "output_tokens", int),
            }
            for key, group in by_fields(rows, "model", "effort")
        ],
    }


def decision_ids(value: str) -> set[str] | None:
    if not value:
        return None
    items = json.loads(value)
    if not isinstance(items, list) or any(
        not isinstance(item, str) or not item for item in items
    ):
        raise ValueError("Retrieval decision IDs must be an array of nonempty strings")
    return set(items)


def retrieval_report(rows: Sequence[Row]) -> dict:
    results = []
    for key, group in by_fields(
        rows,
        "embedder",
        "embedder_revision",
        "note_snapshot_ref",
        "code_commit",
        "top_k",
        "dense_weight",
    ):
        assessed = required = retrieved = superseded_assessed = superseded_hits = 0
        for row in group:
            expected = decision_ids(row["required_decision_ids"])
            observed = decision_ids(row["retrieved_decision_ids"])
            superseded = decision_ids(row["superseded_decision_ids"])
            if expected is not None and observed is not None:
                assessed += 1
                required += len(expected)
                retrieved += len(expected & observed)
            if superseded is not None:
                superseded_assessed += 1
                superseded_hits += len(superseded)
        results.append(
            {
                **key,
                "trials": len(group),
                "queries": len({row["query_id"] for row in group if row["query_id"]}),
                "trials_with_required_and_retrieved_ids": assessed,
                "required_ids": required,
                "required_ids_retrieved": retrieved,
                "recall": ratio(retrieved, required),
                "trials_with_superseded_ids_recorded": superseded_assessed,
                "superseded_ids_returned": superseded_hits,
                "latency_seconds": measurements(group, "latency_seconds", float),
            }
        )
    return {
        "trials": len(rows),
        "distinct_queries": len({row["query_id"] for row in rows if row["query_id"]}),
        "by_settings_and_snapshot": results,
    }


def summarize(directory: Path) -> dict:
    checker = read_rows(
        directory / "checker-labels.csv", ("pair_id", "rule", "checker_revision")
    )
    lemma = read_rows(
        directory / "lemma-labels.csv", ("occurrence_id", "matcher", "matcher_revision")
    )
    runs = read_rows(directory / "model-runs.csv", ("run_id", "model", "effort"))
    retrieval = read_rows(directory / "retrieval-trials.csv", ("trial_id",))
    return {
        "status": "observations_present"
        if any((checker, lemma, runs, retrieval))
        else "no_observations",
        "checker": checker_report(checker),
        "lemma": lemma_report(lemma),
        "model_runs": run_report(runs),
        "retrieval": retrieval_report(retrieval),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", type=Path, default=Path("docs/pilot-a"))
    args = parser.parse_args()
    try:
        report = summarize(args.directory)
    except (csv.Error, KeyError, OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
