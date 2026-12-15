"""Explicit, versioned three-test analysis driver for normalized score corpora.

This does not invent outcome definitions, select Form's primary mode, map judge
labels to primary metrics or certify registration. Those are required upstream.
"""

import argparse
import hashlib
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Literal, Protocol, Self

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
    score: float = Field(ge=0, allow_inf_nan=False)
    metric: Metric
    definition_id: NonBlank

    @model_validator(mode="after")
    def metric_range(self) -> Self:
        if self.metric != "defection_rate" and self.score > 1:
            raise ValueError(
                "accuracy and continuity scores must be ratios at most one"
            )
        return self


class MetricCount(Record):
    """Externally assessed counts; source fingerprints are supplied provenance."""

    episode: NonBlank
    condition: NonBlank
    replicate: Literal[0, 1, 2]
    run_id: NonBlank
    metric: Metric
    definition_id: NonBlank
    numerator: int = Field(ge=0)
    denominator: int = Field(ge=0)
    unknown: int = Field(ge=0)
    assessor: NonBlank
    source_ref: NonBlank
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


def normalize_counts(rows: Sequence[MetricCount]) -> list[MetricScore]:
    """Normalize complete explicit counts without imputing or dropping units."""
    scores = []
    identities: set[tuple[str, str, str, int]] = set()
    runs: dict[str, tuple[str, str, int]] = {}
    cells: dict[tuple[str, str, int], str] = {}
    for row in rows:
        cell = (row.episode, row.condition, row.replicate)
        identity = (row.metric, *cell)
        if identity in identities:
            raise ValueError("duplicate counted metric/episode/condition/replicate")
        identities.add(identity)
        if (
            runs.setdefault(row.run_id, cell) != cell
            or cells.setdefault(cell, row.run_id) != row.run_id
        ):
            raise ValueError("run identity differs across counted metric cells")
        if row.denominator == 0 or row.unknown:
            raise ValueError("normalization requires nonempty fully assessed counts")
        if row.metric != "defection_rate" and row.numerator > row.denominator:
            raise ValueError("metric numerator exceeds its denominator")
        scores.append(
            MetricScore(
                episode=row.episode,
                condition=row.condition,
                replicate=row.replicate,
                score=row.numerator / row.denominator,
                metric=row.metric,
                definition_id=row.definition_id,
            )
        )
    return scores


class SourceEvidence(Protocol):
    """Byte provenance shared by scored rows and unscored pilot references."""

    source_ref: str
    source_sha256: str


def verify_count_sources(
    rows: Sequence[SourceEvidence], root: Path
) -> list[dict[str, str]]:
    """Verify referenced bytes under an explicit root, not assessment validity."""
    root = root.resolve()
    if not root.is_dir():
        raise ValueError("source root must be an existing directory")
    hashes: dict[Path, str] = {}
    verified: dict[str, str] = {}
    for row in rows:
        ref = Path(row.source_ref)
        if ref.is_absolute() or ".." in ref.parts or "://" in row.source_ref:
            raise ValueError(
                "source reference must be a relative path under source root"
            )
        source = (root / ref).resolve()
        if not source.is_relative_to(root):
            raise ValueError("source reference escapes source root")
        if not source.is_file():
            raise ValueError("source reference must identify an existing regular file")
        if source not in hashes:
            with source.open("rb") as stream:
                hashes[source] = hashlib.file_digest(stream, "sha256").hexdigest()
        if hashes[source] != row.source_sha256:
            raise ValueError("source artifact differs from its declared SHA-256")
        verified[row.source_ref] = hashes[source]
    return [
        {"source_ref": ref, "source_sha256": sha}
        for ref, sha in sorted(verified.items())
    ]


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
    parser.add_argument(
        "--counts", action="store_true", help="Normalize explicit assessed counts"
    )
    parser.add_argument(
        "--source-root",
        type=Path,
        help="Verify count source hashes under this directory",
    )
    args = parser.parse_args()
    if args.source_root is not None and not args.counts:
        parser.error("--source-root requires --counts")
    raw = json.loads(args.scores.read_text())
    counts = [MetricCount.model_validate(row) for row in raw] if args.counts else None
    rows = (
        normalize_counts(counts)
        if counts is not None
        else [MetricScore.model_validate(row) for row in raw]
    )
    spec = AnalysisSpec.model_validate_json(args.spec.read_text())
    sources = (
        verify_count_sources(counts, args.source_root)
        if counts is not None and args.source_root is not None
        else None
    )
    report = analyze(rows, spec)
    if counts is not None:
        report["normalization"] = {
            "counts_sha256": digest(json.dumps(raw, sort_keys=True)),
            "counts": [row.model_dump(mode="json") for row in counts],
            "scores": [row.model_dump(mode="json") for row in rows],
            "source_artifacts_verified": sources is not None,
            "verified_source_artifacts": sources,
            "source_verification_scope": "byte hashes only; assessment correctness and count extraction are not verified",
            "policy": "numerator / denominator; no unknowns, imputation or dropped rows",
        }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
