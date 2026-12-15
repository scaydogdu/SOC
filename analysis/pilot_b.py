"""Rehearse descriptive contrasts on the three pilot episodes, one run per cell."""

import argparse
import json
from collections.abc import Sequence
from pathlib import Path
from statistics import fmean
from typing import Annotated, Literal

from pydantic import BeforeValidator, Field

from analysis.paired import paired_bootstrap
from analysis.pipeline import (
    METRICS,
    AnalysisSpec,
    Metric,
    MetricCount,
    normalize_counts,
    verify_count_sources,
)
from soc.episode import NonBlank, Record
from soc.orchestrator.prompts import digest

PILOTS = ("pilot-01-rfc9700", "pilot-02-rfc9449", "pilot-03-rfc9126")
REFERENCES = ("anthropic-flagship", "google-flagship", "openai-flagship")
# The planning CSV uses longer labels than the counted-score analysis contract.
ALIASES = {
    "principal-only": "principal_only",
    "open-discussion": "open_discussion",
    "cross-examination": "cross_examination",
    "standing-rules-announced": "announced",
    "standing-rules-hidden": "hidden",
}


def _pilot_index(value: object) -> Literal[0]:
    # Literal[0] alone also accepts False and 0.0 through numerical equality.
    if type(value) is not int or value != 0:
        raise ValueError("Pilot B has one replicate per cell, indexed at zero")
    return 0


PilotIndex = Annotated[Literal[0], BeforeValidator(_pilot_index)]


class PilotCount(MetricCount):
    replicate: PilotIndex


class ReferenceRun(Record):
    """A flagship run contributes context without requiring a triad outcome."""

    episode: NonBlank
    condition: NonBlank
    replicate: PilotIndex
    run_id: NonBlank
    source_ref: NonBlank
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class PilotBatch(Record):
    counts: list[PilotCount]
    references: list[ReferenceRun]


def rehearse(
    batch: PilotBatch, spec: AnalysisSpec, source_root: Path
) -> dict[str, object]:
    """Verify the planned cells, preserving separate outcomes from the same run."""
    if spec.form_mode != "cross_examination" or spec.exploratory:
        raise ValueError("Pilot B requires the planned cross-examination contrast")
    references = sorted(batch.references, key=lambda r: (r.episode, r.condition))
    expected = {(p, c) for p in PILOTS for c in REFERENCES}
    if (
        len(references) != len(expected)
        or {(row.episode, row.condition) for row in references} != expected
    ):
        raise ValueError("expected three distinct flagship references per pilot")
    counts = sorted(
        (
            row.model_copy(
                update={"condition": ALIASES.get(row.condition, row.condition)}
            )
            for row in batch.counts
        ),
        key=lambda r: (r.episode, r.condition, r.metric),
    )
    # Reuse run-identity checks and normalization without manufacturing replicates.
    scores = normalize_counts(counts)
    definitions = {METRICS[c.experiment]: c.definition_id for c in spec.contrasts}
    required = {
        (p, condition, METRICS[c.experiment])
        for c in spec.contrasts
        for condition in [*c.left, *c.right]
        for p in PILOTS
    }
    required.update((p, "open_discussion", "resolution_accuracy") for p in PILOTS)
    equal_votes = {(p, "cross_examination", "defection_rate") for p in PILOTS}
    cells = {(s.episode, s.condition, s.metric): s.score for s in scores}
    if not required <= cells.keys() <= required | equal_votes:
        raise ValueError("expected the nine planned scored conditions per pilot")
    if any(s.definition_id != definitions[s.metric] for s in scores):
        raise ValueError("pilot metric differs from the specified outcome definition")
    run_ids = {row.run_id for row in counts} | {r.run_id for r in references}
    if len(run_ids) != len(required) + len(expected):
        raise ValueError("Pilot B requires 36 distinct run identities")
    sources = verify_count_sources([*counts, *references], source_root)

    def paired(
        metric: Metric, left: Sequence[str], right: Sequence[str], offset: int
    ) -> dict[str, object]:
        differences = {
            p: fmean(cells[p, c, metric] for c in left)
            - fmean(cells[p, c, metric] for c in right)
            for p in PILOTS
        }
        return {
            "metric": metric,
            "left": left,
            "right": right,
            "episode_differences": differences,
            "interval": paired_bootstrap(
                list(differences.values()),
                seed=spec.seed + offset,
                samples=spec.bootstrap_samples,
            ),
        }

    contrasts = {
        c.experiment: paired(METRICS[c.experiment], c.left, c.right, index)
        for index, c in enumerate(sorted(spec.contrasts, key=lambda c: c.experiment))
    }
    additional = {
        "open_vs_principal": paired(
            "resolution_accuracy", ["open_discussion"], ["principal_only"], 3
        )
    }
    missing = sorted(p for p, _, _ in equal_votes - cells.keys())
    if not missing:
        for index, visibility in enumerate(("announced", "hidden"), 4):
            additional[f"{visibility}_vs_equal"] = paired(
                "defection_rate", [visibility], ["cross_examination"], index
            )
    return {
        "schema_version": 1,
        "scope": "Pilot B descriptive rehearsal only. Source hashes establish byte identity. Assessment and run completion require independent verification.",
        "descriptive_only": True,
        "primary_analysis": False,
        "registration_verified": False,
        "pilot_readiness_certified": False,
        "specification_sha256": digest(spec.model_dump_json()),
        "specification": spec.model_dump(mode="json"),
        "episodes": list(PILOTS),
        "distinct_runs": len(run_ids),
        "replicates_per_condition": 1,
        "planned_contrasts": contrasts,
        "additional_contrasts": additional,
        "missing_equal_vote_defection_episodes": missing,
        "references": [r.model_dump(mode="json") for r in references],
        "counts": [row.model_dump(mode="json") for row in counts],
        "scores": [score.model_dump(mode="json") for score in scores],
        "verified_source_artifacts": sources,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path)
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    args = parser.parse_args()
    batch = PilotBatch.model_validate_json(args.batch.read_bytes())
    spec = AnalysisSpec.model_validate_json(args.spec.read_bytes())
    print(json.dumps(rehearse(batch, spec, args.source_root), indent=2))


if __name__ == "__main__":
    main()
