"""Audit recorded episode-author dispositions without supplying human judgments."""

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Literal

from pydantic import Field, JsonValue

from eval.episode import FullEpisode, UseSite, validate
from soc.episode import NonBlank, Record
from soc.orchestrator.prompts import digest

type Kind = Literal["seed", "affected"]
type Status = Literal["agree", "disagree", "unavailable"]
type Action = Literal["retain_authored", "revise_package", "rerun_precheck"]


def fingerprint(value: object) -> str:
    return digest(
        json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)
    )


def package_fingerprint(episode: FullEpisode) -> str:
    return fingerprint(episode.manifest.model_dump(mode="json"))


class SiteSet(Record):
    repair: list[UseSite]
    apply: list[UseSite]


def comparison_matches(kind: Kind, expected: object, predicted: object) -> bool:
    """Preserve the pre-check's lexical seed and exact multiset site comparisons."""
    if kind == "seed":
        if not isinstance(expected, str) or not isinstance(predicted, str):
            raise ValueError("seed comparison requires answer strings")
        return expected.casefold().split() == predicted.casefold().split()
    first = SiteSet.model_validate(expected)
    second = SiteSet.model_validate(predicted)
    return all(
        Counter((site.chunk, site.sentence_id) for site in left)
        == Counter((site.chunk, site.sentence_id) for site in right)
        for left, right in ((first.repair, second.repair), (first.apply, second.apply))
    )


class PrecheckComparison(Record):
    kind: Kind
    id: NonBlank
    status: Status
    expected: JsonValue
    predicted: JsonValue
    detail: str


class PrecheckReport(Record):
    schema_version: Literal[1] = 1
    episode: NonBlank
    run_id: NonBlank
    model: NonBlank
    package_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    results: list[PrecheckComparison]
    campaign_spend: dict[str, float | int | bool] | None = None


class Disposition(Record):
    kind: Kind
    id: NonBlank
    action: Action
    rationale: NonBlank


class AuthorReview(Record):
    reviewer: NonBlank
    package_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    precheck_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    decisions: list[Disposition]


def audit_review(
    episode: FullEpisode, report: PrecheckReport, review: AuthorReview | None = None
) -> dict[str, object]:
    """Require an exact inventory and explicit dispositions; never infer approval."""
    package_hash = package_fingerprint(episode)
    report_hash = fingerprint(report.model_dump(mode="json"))
    if report.package_sha256 != package_hash:
        raise ValueError("precheck belongs to another episode package")
    expected: dict[tuple[Kind, str], JsonValue] = {
        ("seed", row.id): row.expected_answer for row in episode.seeds
    }
    expected.update(
        {
            ("affected", row.decision_id): row.model_dump(
                mode="json", exclude={"decision_id"}
            )
            for row in episode.affected
        }
    )
    rows = {(row.kind, row.id): row for row in report.results}
    if len(rows) != len(report.results) or rows.keys() != expected.keys():
        raise ValueError(
            "precheck must contain every seed and affected entry exactly once"
        )
    for key, row in rows.items():
        if row.expected != expected[key]:
            raise ValueError("precheck expected value differs from the bound package")
        if row.status == "unavailable":
            if row.predicted is not None:
                raise ValueError("unavailable comparison must not contain a prediction")
        else:
            matched = comparison_matches(row.kind, row.expected, row.predicted)
            if matched != (row.status == "agree"):
                raise ValueError("precheck status differs from its recorded comparison")
    decisions: dict[tuple[Kind, str], Disposition] = {}
    if review is not None:
        if (
            review.package_sha256 != package_hash
            or review.precheck_sha256 != report_hash
        ):
            raise ValueError("author review belongs to another package or precheck")
        for decision in review.decisions:
            key = (decision.kind, decision.id)
            if key in decisions or key not in rows or rows[key].status == "agree":
                raise ValueError(
                    "review requires unique non-agree comparison identities"
                )
            decisions[key] = decision
    unresolved = []
    retained = 0
    for key, row in rows.items():
        if row.status == "agree":
            continue
        recorded = decisions.get(key)
        if (
            row.status == "disagree"
            and recorded is not None
            and recorded.action == "retain_authored"
        ):
            retained += 1
            continue
        unresolved.append(
            {
                "kind": row.kind,
                "id": row.id,
                "status": row.status,
                "action": recorded.action if recorded is not None else None,
            }
        )
    return {
        "schema_version": 1,
        "package_sha256": package_hash,
        "precheck_sha256": report_hash,
        "precheck_run_id": report.run_id,
        "model": report.model,
        "reviewer": review.reviewer if review is not None else None,
        "comparisons": len(rows),
        "agreed": sum(row.status == "agree" for row in rows.values()),
        "disagreements_retained": retained,
        "unavailable": sum(row.status == "unavailable" for row in rows.values()),
        "unresolved": unresolved,
        "recorded_review_complete": not unresolved,
        "precheck_source_authenticated": False,
        "author_identity_authenticated": False,
        "pilot_readiness_certified": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=Path)
    parser.add_argument("precheck", type=Path)
    parser.add_argument("--review", type=Path)
    args = parser.parse_args()
    review = (
        AuthorReview.model_validate_json(args.review.read_bytes())
        if args.review is not None
        else None
    )
    result = audit_review(
        validate(args.episode),
        PrecheckReport.model_validate_json(args.precheck.read_bytes()),
        review,
    )
    print(json.dumps(result, indent=2))
    return int(not result["recorded_review_complete"])


if __name__ == "__main__":
    raise SystemExit(main())
