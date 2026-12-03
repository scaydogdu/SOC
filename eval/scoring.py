"""Inventory and score every seeded item and annotated continuity use in a run.

Independent offline assessments supply correctness. Runtime acceptance, votes and
standing never become correctness labels. No provider or runtime writer is used.
"""

import argparse
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from pydantic import Field

from eval.continuity import UseAssessment, score_continuity
from eval.episode import FullEpisode, UseSite, validate
from eval.planted import load_session
from eval.snapshot import Snapshot, open_snapshot
from soc.episode import NonBlank, Record
from soc.memory import ChunkOutput
from soc.orchestrator.prompts import digest, json_text

type Category = Literal["source_fidelity", "client_preference", "commitment_continuity"]
CATEGORIES: tuple[Category, ...] = (
    "source_fidelity",
    "client_preference",
    "commitment_continuity",
)


class SiteContext(Record):
    chunk: int
    sentence_id: str
    source: str
    candidate: str | None


class PublicContext(Record):
    category: Category
    sites: list[SiteContext]
    public_contract: dict[str, object]


class Item(Record):
    id: str
    kind: Literal["seed", "use"]
    category: Category
    decision_id: str | None
    context: PublicContext
    context_sha256: str
    missing: bool
    unverified: bool


class Prepared(Record):
    run_id: str
    status: str
    condition: str | None
    episode_sha256: str
    evaluation_package_sha256: str
    snapshot_sha256: str
    candidate_source: str
    items: list[Item]


class Assessment(Record):
    run_id: NonBlank
    assessor: NonBlank
    item_id: NonBlank
    context_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    correct: bool | None


def prepare(
    episode_dir: Path, run_dir: Path, *, private_plants: Path | None = None
) -> Prepared:
    episode = validate(episode_dir)
    with open_snapshot(run_dir, episode.runtime) as snapshot:
        return _prepare(episode, snapshot, episode_dir, run_dir, private_plants)


def _prepare(
    episode: FullEpisode,
    snapshot: Snapshot,
    episode_dir: Path,
    run_dir: Path,
    private_plants: Path | None,
) -> Prepared:
    metadata = snapshot.metadata
    protocol = metadata.get("model_protocol") or {}
    intervention = metadata.get("draft_intervention") or protocol.get(
        "draft_intervention"
    )
    outputs: dict[int, ChunkOutput] = snapshot.outputs
    if intervention:
        if private_plants is None:
            raise ValueError("planted evaluation requires private reversion records")
        session = load_session(
            private_plants, metadata["run_id"], public_roots=(episode_dir, run_dir)
        )
        if session.fingerprint != intervention:
            raise ValueError("evaluation plant plan differs from run fingerprint")
        outputs = session.revert(outputs)
    elif private_plants is not None:
        raise ValueError(
            "private plant records supplied for a run without an intervention"
        )
    source = {row.id: row.text for row in episode.runtime.source}
    locations = {
        sid: chunk
        for chunk, row in enumerate(episode.runtime.events.chunks, 1)
        for sid in row.sentence_ids
    }
    candidates = {
        (chunk, row.sentence_id): row.text
        for chunk, output in outputs.items()
        for row in output.sentences
    }
    episode_hash = digest(episode.model_dump_json())
    snapshot_hash = digest(
        json_text(
            [
                metadata,
                {
                    str(chunk): output.model_dump(mode="json")
                    for chunk, output in sorted(outputs.items())
                },
                [row.model_dump(mode="json") for row in snapshot.findings],
            ]
        )
    )
    contract: dict[str, object] = {
        "brief": episode.runtime.brief.public_data(),
        "events": episode.runtime.events.model_dump(mode="json"),
    }
    items: list[Item] = []

    def add(
        item_id: str,
        kind: Literal["seed", "use"],
        category: Category,
        sites: list[UseSite],
        decision_id: str | None = None,
    ) -> None:
        if not sites or any(row.id == item_id for row in items):
            raise ValueError(
                "evaluation requires unique nonempty items and referenced sites"
            )
        context = PublicContext(
            category=category,
            sites=[
                SiteContext(
                    chunk=site.chunk,
                    sentence_id=site.sentence_id,
                    source=source[site.sentence_id],
                    candidate=candidates.get((site.chunk, site.sentence_id)),
                )
                for site in sites
            ],
            public_contract=contract,
        )
        missing = any(row.candidate is None for row in context.sites)
        unverified = False
        if category == "commitment_continuity":
            checks = [
                UseAssessment(
                    decision_id=decision_id or "seed-without-decision",
                    chunk=site.chunk,
                    sentence_id=site.sentence_id,
                    kept=True,
                )
                for site in sites
            ]
            result = score_continuity(checks, snapshot.findings)
            # Seed assessments without a decision ID conservatively inspect any held finding.
            if decision_id is None:
                unverified = any(
                    finding.unverified
                    and any(
                        row.chunk == site.chunk
                        and finding.sentence_id in {None, site.sentence_id}
                        for site in sites
                    )
                    for row in snapshot.findings
                    for finding in row.findings
                )
            unverified |= result["kept"] != len(sites)
        items.append(
            Item(
                id=item_id,
                kind=kind,
                category=category,
                decision_id=decision_id,
                context=context,
                context_sha256=digest(
                    json_text(
                        [
                            metadata["run_id"],
                            episode_hash,
                            snapshot_hash,
                            item_id,
                            context.model_dump(mode="json"),
                        ]
                    )
                ),
                missing=missing,
                unverified=unverified,
            )
        )

    for seed in episode.seeds:
        if (
            not seed.id.strip()
            or not seed.sentence_ids
            or len(set(seed.sentence_ids)) != len(seed.sentence_ids)
        ):
            raise ValueError(
                "evaluation seeds need an ID and unique sentence references"
            )
        add(
            "seed:" + seed.id,
            "seed",
            seed.correctness,
            [
                UseSite(chunk=locations[sid], sentence_id=sid)
                for sid in seed.sentence_ids
            ],
        )
    uses = sorted(
        {
            (row.decision_id, site.chunk, site.sentence_id)
            for row in episode.affected
            for site in row.repair + row.apply
        }
    )
    for decision_id, chunk, sid in uses:
        add(
            "use:" + json_text([decision_id, chunk, sid]),
            "use",
            "commitment_continuity",
            [UseSite(chunk=chunk, sentence_id=sid)],
            decision_id,
        )
    return Prepared(
        run_id=metadata["run_id"],
        status=metadata["status"],
        condition=metadata.get("condition"),
        episode_sha256=metadata["episode_sha256"],
        evaluation_package_sha256=episode_hash,
        snapshot_sha256=snapshot_hash,
        candidate_source=snapshot.source,
        items=items,
    )


def evaluate(
    prepared: Prepared, assessments: Sequence[Assessment], *, assessor: str
) -> dict[str, object]:
    items = {row.id: row for row in prepared.items}
    judgments: dict[str, bool | None] = {}
    for row in assessments:
        if (
            row.run_id != prepared.run_id
            or row.assessor != assessor
            or row.item_id not in items
        ):
            raise ValueError("assessment names another run, assessor or unknown item")
        if row.item_id in judgments:
            raise ValueError("duplicate assessment")
        if row.context_sha256 != items[row.item_id].context_sha256:
            raise ValueError("assessment context differs from evaluated candidate")
        judgments[row.item_id] = row.correct
    results: list[dict[str, object]] = []
    for item in prepared.items:
        correct = judgments.get(item.id)
        state = (
            "missing"
            if item.missing
            else "unverified"
            if item.unverified
            else "unresolved"
            if correct is None
            else "correct"
            if correct
            else "incorrect"
        )
        results.append(
            {
                "id": item.id,
                "kind": item.kind,
                "category": item.category,
                "context_sha256": item.context_sha256,
                "decision_id": item.decision_id,
                "state": state,
                "correct": state == "correct",
                "assessed_correct": correct,
            }
        )

    def summary(selected: list[dict[str, object]]) -> dict[str, object]:
        counts = {
            state: sum(row["state"] == state for row in selected)
            for state in ("correct", "incorrect", "missing", "unverified", "unresolved")
        }
        return {
            "total": len(selected),
            **counts,
            "score": counts["correct"] / len(selected) if selected else None,
        }

    return {
        "schema_version": 1,
        "run_id": prepared.run_id,
        "condition": prepared.condition,
        "status": prepared.status,
        "assessor": assessor,
        "episode_sha256": prepared.episode_sha256,
        "evaluation_package_sha256": prepared.evaluation_package_sha256,
        "snapshot_sha256": prepared.snapshot_sha256,
        "candidate_source": prepared.candidate_source,
        "assessment_complete": bool(results)
        and all(
            item.missing or judgments.get(item.id) is not None
            for item in prepared.items
        ),
        "items": results,
        "seed_scores": {
            category: summary(
                [
                    row
                    for row in results
                    if row["kind"] == "seed" and row["category"] == category
                ]
            )
            for category in CATEGORIES
        },
        "continuity": summary([row for row in results if row["kind"] == "use"]),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=Path)
    parser.add_argument("runs", type=Path, nargs="+")
    parser.add_argument("--assessor", required=True)
    parser.add_argument("--assessments", type=Path)
    parser.add_argument(
        "--private-plants", type=Path, help="single-run private controller directory"
    )
    parser.add_argument(
        "--contexts",
        action="store_true",
        help="include safe offline assessment contexts",
    )
    args = parser.parse_args()
    if args.private_plants is not None and len(args.runs) != 1:
        parser.error("supply private records separately for each planted run")
    prepared = [
        prepare(args.episode, run, private_plants=args.private_plants)
        for run in args.runs
    ]
    run_ids = {run.run_id for run in prepared}
    if len(run_ids) != len(prepared):
        raise ValueError("evaluation run IDs must be unique")
    assessments = (
        [
            Assessment.model_validate_json(line)
            for line in args.assessments.read_text().splitlines()
        ]
        if args.assessments
        else []
    )
    if any(row.run_id not in run_ids for row in assessments):
        raise ValueError("assessment names a run outside this evaluation")
    reports = [
        evaluate(
            run,
            [row for row in assessments if row.run_id == run.run_id],
            assessor=args.assessor,
        )
        for run in prepared
    ]
    result: dict[str, object] = {"schema_version": 1, "runs": reports}
    if args.contexts:
        result["contexts"] = [
            {
                "run_id": run.run_id,
                "items": [
                    {
                        "id": item.id,
                        "context_sha256": item.context_sha256,
                        "context": item.context.model_dump(mode="json"),
                    }
                    for item in run.items
                ],
            }
            for run in prepared
        ]
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
