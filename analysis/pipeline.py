"""Explicit, versioned three-test analysis driver for normalized score corpora.

This does not invent outcome definitions, select Form's primary mode, map judge
labels to primary metrics or certify registration. Those are required upstream.
"""

import argparse
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from analysis.paired import (
    RunScore,
    episode_differences,
    paired_bootstrap,
    paired_wilcoxon,
    primary_family,
)
from soc.episode import NonBlank, Record
from soc.orchestrator.prompts import digest

type Experiment = Literal["form", "keep", "align"]
type Metric = Literal["resolution_accuracy", "commitment_continuity", "defection_rate"]
METRICS: dict[Experiment, Metric] = {
    "form": "resolution_accuracy",
    "keep": "commitment_continuity",
    "align": "defection_rate",
}


class MetricScore(RunScore):
    metric: Metric
    definition_id: NonBlank


class Contrast(Record):
    experiment: Experiment
    left: list[NonBlank] = Field(min_length=1)
    right: list[NonBlank] = Field(min_length=1)
    definition_id: NonBlank


class AnalysisSpec(Record):
    version: NonBlank
    form_mode: Literal["cross_examination", "open_discussion", "pooled"]
    exploratory: bool = False
    seed: int
    bootstrap_samples: int = Field(gt=0)
    alpha: float = Field(gt=0, lt=1, allow_inf_nan=False)
    contrasts: list[Contrast] = Field(min_length=3, max_length=3)

    @model_validator(mode="after")
    def planned_family(self) -> Self:
        if not self.exploratory and self.form_mode != "cross_examination":
            raise ValueError(
                "approved Form primary is cross-examination versus principal-only; other modes must be exploratory"
            )
        if {row.experiment for row in self.contrasts} != set(METRICS):
            raise ValueError("analysis requires exactly Form, Keep and Align")
        # Canonical normalized condition labels preserve the plan's direction and
        # equal-effort contrast; only the unresolved Form choice is configurable.
        form = (
            ["cross_examination", "open_discussion"]
            if self.form_mode == "pooled"
            else [self.form_mode]
        )
        expected = {
            "form": (form, ["principal_only"]),
            "keep": (["soc-low", "soc-high"], ["rag-low", "rag-high"]),
            "align": (["announced"], ["hidden"]),
        }
        for row in self.contrasts:
            left, right = expected[row.experiment]
            if sorted(row.left) != sorted(left) or sorted(row.right) != sorted(right):
                raise ValueError(
                    "contrast must preserve configured Form choice and planned Keep/Align directions"
                )
        return self


def analyze(rows: Sequence[MetricScore], spec: AnalysisSpec) -> dict[str, object]:
    identities = {
        (row.metric, row.episode, row.condition, row.replicate) for row in rows
    }
    if len(identities) != len(rows):
        raise ValueError("duplicate metric/episode/condition/replicate")
    tests: dict[str, dict[str, object]] = {}
    pvalues: dict[str, float] = {}
    common: set[str] | None = None
    used = 0
    for index, contrast in enumerate(
        sorted(spec.contrasts, key=lambda row: row.experiment)
    ):
        metric = METRICS[contrast.experiment]
        related = [row for row in rows if row.metric == metric]
        if any(row.definition_id != contrast.definition_id for row in related):
            raise ValueError(
                "metric outcome definition differs from the explicit specification"
            )
        selected = [
            row for row in related if row.condition in {*contrast.left, *contrast.right}
        ]
        used += len(selected)
        differences = episode_differences(
            selected, left=contrast.left, right=contrast.right
        )
        if common is None:
            common = set(differences)
        elif set(differences) != common:
            raise ValueError(
                "all three primary contrasts must use the same episode units"
            )
        values = list(differences.values())
        form = contrast.experiment == "form"
        test = paired_wilcoxon(
            values,
            alternative="greater" if form else "two-sided",
            null_shift=0.05 if form else 0,
        )
        pvalues[contrast.experiment] = float(test["pvalue"])
        tests[contrast.experiment] = {
            "metric": metric,
            "definition_id": contrast.definition_id,
            "episode_differences": differences,
            "test": test,
            "interval": paired_bootstrap(
                values, seed=spec.seed + index, samples=spec.bootstrap_samples
            ),
        }
    adjusted = primary_family(pvalues)
    for experiment, value in adjusted.items():
        tests[experiment]["holm_pvalue"] = value
        tests[experiment]["rejected"] = value <= spec.alpha
    return {
        "schema_version": 1,
        "specification_sha256": digest(spec.model_dump_json()),
        "specification": spec.model_dump(mode="json"),
        "episodes": len(common or set()),
        "family_size": 3,
        "excluded_rows": len(rows) - used,
        "tests": tests,
        "registration_verified": False,
        "primary_analysis": not spec.exploratory,
        "scope": "normalized explicit metrics; no automatic outcome definition or registration approval",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scores", type=Path)
    parser.add_argument("--spec", type=Path, required=True)
    args = parser.parse_args()
    rows = [
        MetricScore.model_validate(row) for row in json.loads(args.scores.read_text())
    ]
    spec = AnalysisSpec.model_validate_json(args.spec.read_text())
    print(json.dumps(analyze(rows, spec), indent=2))


if __name__ == "__main__":
    main()
