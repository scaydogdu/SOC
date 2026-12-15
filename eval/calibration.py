"""Nominal judge reliability diagnostics; no automatic pilot-readiness claim.

Coincidences follow Krippendorff's 2011 computational note:
https://www.asc.upenn.edu/sites/default/files/2021-03/Computing%20Krippendorff%27s%20Alpha-Reliability.pdf
Only pairable ratings enter the coincidence margins; missing ratings stay missing.
"""

import argparse
import json
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from eval.judges import Panel
from eval.scoring import Assessment, Category, Prepared, prepare
from soc.episode import NonBlank, Record, read_yaml


class Alpha(Record):
    value: float | None
    units: int
    pairable_units: int
    paired_ratings: int
    missing_ratings: int


def nominal_alpha(units: Sequence[Sequence[bool | str | None]]) -> Alpha:
    totals: Counter[bool | str] = Counter()
    pairable = count = missing = 0
    disagreement = 0.0
    for unit in units:
        known = [value for value in unit if value is not None]
        missing += len(unit) - len(known)
        m = len(known)
        if m < 2:
            continue
        pairable += 1
        count += m
        values = Counter(known)
        totals.update(values)
        disagreement += (m * m - sum(n * n for n in values.values())) / (m - 1)
    expected = count * count - sum(n * n for n in totals.values())
    value = None if not expected else 1 - disagreement * (count - 1) / expected
    return Alpha(
        value=value,
        units=len(units),
        pairable_units=pairable,
        paired_ratings=count,
        missing_ratings=missing,
    )


class CalibrationPolicy(Record):
    version: NonBlank
    author_assessor: NonBlank
    minimum_units: int = Field(ge=2)
    maximum_unknown_fraction: float = Field(ge=0, le=1, allow_inf_nan=False)
    author_rule: Literal["each", "pooled"]
    categories: list[Category] = Field(min_length=1)
    minimum_alpha: float = Field(default=0.67, ge=0.67, le=0.67, allow_inf_nan=False)

    @model_validator(mode="after")
    def unique_categories(self) -> Self:
        if len(set(self.categories)) != len(self.categories):
            raise ValueError("calibration categories must be distinct")
        return self


def calibrate(
    runs: Sequence[Prepared],
    panel: Panel,
    assessments: Sequence[Assessment],
    policy: CalibrationPolicy,
) -> dict[str, object]:
    if not runs or len({run.run_id for run in runs}) != len(runs):
        raise ValueError("calibration needs unique nonempty run IDs")
    judge_ids = [
        f"judge:{row.family}:{row.model}"
        for row in sorted(panel.judges, key=lambda row: row.family)
    ]
    if policy.author_assessor in judge_ids:
        raise ValueError("calibration author must be independent of panel judges")
    raters = [*judge_ids, policy.author_assessor]
    items = {(run.run_id, item.id): item for run in runs for item in run.items}
    labels: dict[tuple[str, str, str], bool | None] = {}
    for row in assessments:
        key = (row.run_id, row.item_id)
        if (
            key not in items
            or row.assessor not in raters
            or row.context_sha256 != items[key].context_sha256
        ):
            raise ValueError(
                "calibration assessment binding differs from expected item or assessor"
            )
        identity = (*key, row.assessor)
        if identity in labels:
            raise ValueError("duplicate calibration assessment")
        labels[identity] = row.correct

    def sufficient(result: Alpha) -> bool:
        return (
            result.pairable_units >= policy.minimum_units
            and result.value is not None
            and result.value >= policy.minimum_alpha
        )

    categories: dict[str, dict[str, object]] = {}
    passed = True
    for category in policy.categories:
        eligible = [
            key
            for key, item in items.items()
            if item.category == category and item.kind == "seed" and not item.missing
        ]
        matrix = [[labels.get((*key, rater)) for rater in raters] for key in eligible]
        among = nominal_alpha([row[:-1] for row in matrix])
        against = {
            judge: nominal_alpha([[row[i], row[-1]] for row in matrix])
            for i, judge in enumerate(judge_ids)
        }
        pooled = nominal_alpha(matrix)
        unknown = sum(value is None for row in matrix for value in row)
        total = len(matrix) * len(raters)
        fraction = unknown / total if total else None
        author_pairable = sum(
            row[-1] is not None and any(value is not None for value in row[:-1])
            for row in matrix
        )
        reference_ok = author_pairable >= policy.minimum_units and (
            all(sufficient(row) for row in against.values())
            if policy.author_rule == "each"
            else sufficient(pooled)
        )
        category_pass = (
            sufficient(among)
            and reference_ok
            and fraction is not None
            and fraction <= policy.maximum_unknown_fraction
        )
        passed &= category_pass
        categories[category] = {
            "units": len(matrix),
            "missing_output_excluded": sum(
                item.category == category and item.kind == "seed" and item.missing
                for item in items.values()
            ),
            "unknown_ratings": unknown,
            "expected_ratings": total,
            "unknown_fraction": fraction,
            "author_pairable_units": author_pairable,
            "author_reference_sufficient": reference_ok,
            "among_judges": among.model_dump(),
            "against_author": {
                judge: value.model_dump() for judge, value in against.items()
            },
            "pooled_with_author": pooled.model_dump(),
            "diagnostic_pass": category_pass,
        }
    return {
        "schema_version": 1,
        "panel_sha256": panel.fingerprint,
        "policy": policy.model_dump(mode="json"),
        "categories": categories,
        "diagnostic_pass": passed,
        "pilot_readiness_certified": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", nargs="?", type=Path)
    parser.add_argument("runs", nargs="*", type=Path)
    parser.add_argument(
        "--episode-run",
        nargs=2,
        type=Path,
        action="append",
        default=[],
        metavar=("EPISODE", "RUN"),
        help="Bind an unplanted run to its episode. Repeat for additional runs.",
    )
    parser.add_argument(
        "--planted-episode-run",
        nargs=3,
        type=Path,
        action="append",
        default=[],
        metavar=("EPISODE", "RUN", "PRIVATE_PLANTS"),
        help="Bind a planted run to its episode and private archive. Repeat as needed.",
    )
    parser.add_argument("--panel", type=Path, required=True)
    parser.add_argument("--policy", type=Path, required=True)
    parser.add_argument("--assessments", type=Path, action="append", required=True)
    parser.add_argument("--private-plants", type=Path)
    args = parser.parse_args()
    bindings: list[tuple[Path, Path, Path | None]]
    if args.episode_run or args.planted_episode_run:
        if args.episode is not None or args.private_plants is not None:
            parser.error(
                "explicit episode-run bindings cannot be mixed with positional inputs or --private-plants"
            )
        bindings = [(episode, run, None) for episode, run in args.episode_run]
        bindings.extend(
            (episode, run, plants) for episode, run, plants in args.planted_episode_run
        )
    else:
        if args.episode is None or not args.runs:
            parser.error("provide EPISODE RUN... or explicit episode-run bindings")
        if args.private_plants is not None and len(args.runs) != 1:
            parser.error("prepare each planted run with its own private records")
        bindings = [(args.episode, run, args.private_plants) for run in args.runs]
    runs = [
        prepare(episode, run, private_plants=plants)
        for episode, run, plants in bindings
    ]
    labels = [
        Assessment.model_validate_json(line)
        for path in args.assessments
        for line in path.read_text().splitlines()
    ]
    print(
        json.dumps(
            calibrate(
                runs,
                read_yaml(args.panel, Panel),
                labels,
                read_yaml(args.policy, CalibrationPolicy),
            ),
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
