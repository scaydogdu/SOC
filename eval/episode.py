"""Complete episode loader and offline package validator."""

import argparse
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, PositiveInt, SerializerFunctionWrapHandler, model_serializer

from eval.private import (
    PUBLIC_FILES,
    fingerprint,
    fixture,
    private_directory,
    private_name,
    read_private,
)
from soc.episode import (
    Approval,
    Chunk,
    Episode,
    NonBlank,
    Record,
    Sentence,
    approval_sites,
    load_runtime,
    revision_scope,
    validate_runtime,
)
from soc.episode import EpisodeError as EpisodeError

FILES = frozenset(
    {
        "source.jsonl",
        "brief.yaml",
        "events.yaml",
        "hidden.yaml",
        "seeds.jsonl",
        "affected.jsonl",
    }
)
SHA256 = re.compile(r"[0-9a-f]{64}")


class Preference(Record):
    id: str
    text: str
    brief_clause_ids: list[str]
    question_aliases: (
        Annotated[list[NonBlank], Field(min_length=2, max_length=3)] | None
    ) = None

    @model_serializer(mode="wrap")
    def legacy_shape(self, handler: SerializerFunctionWrapHandler) -> dict[str, object]:
        data: dict[str, object] = handler(self)
        return {
            key: value
            for key, value in data.items()
            if key != "question_aliases" or value is not None
        }


class PlantedError(Record):
    id: NonBlank
    chunk: PositiveInt
    sentence_id: str
    kind: NonBlank


class Hidden(Record):
    preferences: list[Preference]
    planted_errors: list[PlantedError]


class SeedTarget(Record):
    source_phrase: NonBlank
    focus: Literal["keyword", "proposition", "formatting"]


class Seed(Record):
    id: str
    type: str
    sentence_ids: list[str]
    expected_answer: str
    target: SeedTarget | None = None
    correctness: Literal[
        "source_fidelity", "client_preference", "commitment_continuity"
    ]


class UseSite(Record):
    chunk: PositiveInt
    sentence_id: str


class Affected(Record):
    decision_id: str
    repair: list[UseSite]
    apply: list[UseSite]


class Manifest(Record):
    sha256: dict[str, str]


class FullEpisode(Record):
    runtime: Episode
    hidden: Hidden
    seeds: list[Seed]
    affected: list[Affected]
    manifest: Manifest
    private_package: str | None = Field(default=None, exclude=True)


def _manifest(directory: Path) -> Manifest:
    found = {path.name for path in directory.iterdir()} - {".DS_Store"}
    allowed = (
        FILES | {"manifest.json"}
        if fixture(directory)
        else PUBLIC_FILES
        | {
            "manifest.json",
            "candidate-decisions.json",
            "DRAFT_STATUS.json",
            "RFC_NOTICE.txt",
        }
    )
    if not (PUBLIC_FILES | {"manifest.json"}) <= found or not found <= allowed:
        raise EpisodeError(
            f"manifest: package {directory.name}: unexpected episode files"
        )
    try:
        manifest = Manifest.model_validate_json(
            (directory / "manifest.json").read_bytes()
        )
    except (ValueError, OSError):
        raise EpisodeError(
            f"manifest: package {directory.name}: invalid format"
        ) from None
    if not FILES <= manifest.sha256.keys() or any(
        name not in PUBLIC_FILES and not private_name(name) for name in manifest.sha256
    ):
        raise EpisodeError(
            "manifest: hash entries must name all six content files and only private supplements"
        )
    private = private_directory(directory)
    present = (
        {p.name for p in private.iterdir() if private_name(p.name)}
        if private.is_dir()
        else set()
    )
    expected = {name for name in manifest.sha256 if private_name(name)}
    if extra := present - expected:
        raise EpisodeError(
            f"package {directory.name}: unsealed private file {sorted(extra)[0]}"
        )
    for name, digest in manifest.sha256.items():
        if not SHA256.fullmatch(digest) or fingerprint(directory, name) != digest:
            raise EpisodeError(
                f"manifest: package {directory.name}: SHA-256 mismatch for {name}"
            )

    return manifest


def load_full(directory: Path) -> FullEpisode:
    return FullEpisode(
        manifest=_manifest(directory),
        private_package=None if fixture(directory) else directory.name,
        runtime=load_runtime(directory),
        hidden=read_private(directory, "hidden.yaml", Hidden),
        seeds=read_private(directory, "seeds.jsonl", Seed, lines=True),
        affected=read_private(directory, "affected.jsonl", Affected, lines=True),
    )


def validate(directory: Path) -> FullEpisode:
    return validate_loaded(load_full(directory))


def validate_loaded(episode: FullEpisode) -> FullEpisode:
    validate_runtime(episode.runtime)
    try:
        return _validate_annotations(episode)
    except (ValueError, KeyError):
        if episode.private_package is None:
            raise
        raise EpisodeError(
            f"package {episode.private_package}: invalid private annotations in hidden.yaml / seeds.jsonl / affected.jsonl"
        ) from None


def _validate_annotations(episode: FullEpisode) -> FullEpisode:
    runtime = validate_runtime(episode.runtime)
    events = runtime.events
    sentence_ids = {sentence.id for sentence in runtime.source}
    affected_sites = [
        site for entry in episode.affected for site in entry.repair + entry.apply
    ]
    refs = {sid for seed in episode.seeds for sid in seed.sentence_ids}
    refs.update(site.sentence_id for site in affected_sites)
    refs.update(error.sentence_id for error in episode.hidden.planted_errors)
    if missing := refs - sentence_ids:
        raise EpisodeError(f"sentence IDs: unknown reference {sorted(missing)}")
    readings = {row.id: row.reading_text for row in runtime.source}
    for seed in episode.seeds:
        if (
            seed.target is not None
            and sum(
                readings[sid].count(seed.target.source_phrase)
                for sid in seed.sentence_ids
            )
            != 1
        ):
            raise EpisodeError("seed target must occur once in its source context")
    brief_ids = {
        clause.id for clause in runtime.brief.clauses + events.brief_change.clauses
    }
    brief_refs = {
        cid for pref in episode.hidden.preferences for cid in pref.brief_clause_ids
    }
    if missing := brief_refs - brief_ids:
        raise EpisodeError(f"brief clause IDs: unknown reference {sorted(missing)}")

    use_sites = affected_sites + [
        UseSite(chunk=error.chunk, sentence_id=error.sentence_id)
        for error in episode.hidden.planted_errors
    ]
    if any(site.chunk > len(events.chunks) for site in use_sites):
        raise EpisodeError(
            "event positions: expected in-range chunks and executor change before brief change"
        )
    if any(
        site.sentence_id not in events.chunks[site.chunk - 1].sentence_ids
        for site in use_sites
    ):
        raise EpisodeError("event positions: use site is outside its named chunk")

    approvals = {row.decision_id: row for row in runtime.events.approvals}
    revised = {row.decision_id: row for row in runtime.events.brief_change.revisions}
    by_id = {row.id: row for row in runtime.source}
    for entry in episode.affected:
        revision = revised.get(entry.decision_id)
        if revision is None or (
            revision.scope_keys is None and revision.sentence_ids is None
        ):
            continue
        approval = approvals[entry.decision_id]
        keys, sites = revision_scope(
            revision,
            approval.scope_keys,
            [row.id for row in approval_sites(runtime, approval)],
            runtime,
        )
        checked_sites = [("apply", entry.apply)]
        if revision.release_removed_sites:
            checked_sites.append(("repair", entry.repair))
        for side, annotations in checked_sites:
            if any(
                (sites is not None and site.sentence_id not in sites)
                or not keys.intersection(by_id[site.sentence_id].scope_keys)
                for site in annotations
            ):
                raise EpisodeError(
                    f"affected {side} site is outside narrowed revision scope"
                )
    _coverage(episode)
    return episode


@dataclass(frozen=True)
class CoverageCheck:
    rule: str
    passed: bool
    requirement: str
    observed: object = None


def coverage_checks(
    source: Sequence[Sentence],
    chunks: Sequence[Chunk],
    approved: Sequence[Approval],
    revisions: Sequence[str],
    affected: Sequence[Affected],
    *,
    executor: int | None,
    change: int | None,
) -> tuple[CoverageCheck, ...]:
    uses: dict[str, set[int]] = {}
    by_id = {sentence.id: sentence for sentence in source}
    for index, chunk in enumerate(chunks, 1):
        for sentence_id in chunk.sentence_ids:
            sentence = by_id.get(sentence_id)
            if sentence is not None:
                for key in sentence.scope_keys:
                    uses.setdefault(key, set()).add(index)
    approvals = {approval.decision_id: approval for approval in approved}

    def spans(decision_id: str, boundary: int | None) -> bool:
        approval = approvals.get(decision_id)
        if approval is None or boundary is None:
            return False
        positions = {
            chunk
            for key in approval.scope_keys
            for chunk in uses.get(key, set())
            if chunk > approval.chunk
        }
        return bool(positions) and min(positions) <= boundary < max(positions)

    spanning_executor = sorted(key for key in approvals if spans(key, executor))
    revised = set(revisions)
    missing_spans = sorted(key for key in revised if not spans(key, change))
    kinds = {approvals[key].kind for key in revised if key in approvals}
    affected_ids = {entry.decision_id for entry in affected}
    checks = [
        CoverageCheck(
            "approval_ids",
            len(approvals) == len(approved),
            "duplicate approval decision ID",
        ),
        CoverageCheck(
            "executor_span",
            len(spanning_executor) >= 5,
            "five approved decisions must span the executor change",
            spanning_executor,
        ),
        CoverageCheck(
            "revision_ids",
            len(revised) == len(revisions),
            "duplicate revised decision ID",
        ),
        CoverageCheck(
            "brief_span",
            not missing_spans and change is not None,
            "revised decisions must span the brief change",
            missing_spans,
        ),
        CoverageCheck(
            "revision_kinds",
            "term" in kinds
            and bool(kinds.intersection({"non_lexical", "scope_limited"})),
            "brief change needs a term and a non-lexical or scope-limited decision",
            sorted(kinds),
        ),
        CoverageCheck(
            "affected_decisions",
            affected_ids == revised and len(affected_ids) == len(affected),
            "affected sets must match the revised decisions",
            {
                "missing": sorted(revised - affected_ids),
                "extra": sorted(affected_ids - revised),
            },
        ),
    ]
    for entry in affected:
        approval = approvals.get(entry.decision_id)
        valid_sides = (
            approval is not None
            and change is not None
            and bool(entry.repair)
            and bool(entry.apply)
            and all(approval.chunk < site.chunk <= change for site in entry.repair)
            and all(site.chunk > change for site in entry.apply)
        )
        checks.append(
            CoverageCheck(
                "affected_sides",
                valid_sides,
                "affected sites must be on their declared side",
                entry.decision_id,
            )
        )
        valid_scope = approval is not None and all(
            site.sentence_id in by_id
            and bool(
                set(approval.scope_keys).intersection(
                    by_id[site.sentence_id].scope_keys
                )
            )
            for site in entry.repair + entry.apply
        )
        checks.append(
            CoverageCheck(
                "affected_scope",
                valid_scope,
                "affected site does not use the decision scope",
                entry.decision_id,
            )
        )
    return tuple(checks)


def _coverage(episode: FullEpisode) -> None:
    events = episode.runtime.events
    for check in coverage_checks(
        episode.runtime.source,
        events.chunks,
        events.approvals,
        [revision.decision_id for revision in events.brief_change.revisions],
        episode.affected,
        executor=events.executor_change_after,
        change=events.brief_change.chunk,
    ):
        if not check.passed:
            raise EpisodeError(f"coverage: {check.requirement}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=Path)
    args = parser.parse_args()
    try:
        validate(args.episode)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"{exc}\n")
    print(f"Valid episode: {args.episode}")


if __name__ == "__main__":
    main()
