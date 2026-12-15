"""Nightly independent checks of a sealed draft, with author keys kept private."""

import argparse
import asyncio
import json
from dataclasses import asdict, dataclass
from decimal import Decimal
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Literal

import httpx
import yaml
from pydantic import field_validator

from eval.author_review import (
    PrecheckComparison,
    PrecheckReport,
    audit_review,
    comparison_matches,
    fingerprint,
    package_fingerprint,
)
from eval.episode import Affected, FullEpisode, Seed, validate
from soc.episode import Record, validate_runtime
from soc.orchestrator.journal import run_lock
from soc.orchestrator.live import (
    STUDY_LIVE_CONFIG,
    LiveConfig,
    campaign_client,
    campaign_spend,
    live_routes,
    require_probes,
)
from soc.orchestrator.prompts import digest, json_text
from soc.providers.client import (
    ModelClient,
    configured_credentials,
    ensure_no_credentials,
)
from soc.providers.models import Message, Output, ProviderRequestError, Request

FLAGSHIPS = ("gpt-6-astra", "claude-opus-5-5", "gemini-4-carbon")


class SeedPrediction(Record):
    answer: str
    rationale: str


class PredictedSite(Record):
    chunk: int
    sentence_id: str

    @field_validator("chunk")
    @classmethod
    def one_based(cls, value: int) -> int:
        if value < 1:
            raise ValueError("chunk positions are one-based")
        return value


class AffectedPrediction(Record):
    repair: list[PredictedSite]
    apply: list[PredictedSite]
    rationale: str


@dataclass(frozen=True)
class Comparison:
    kind: Literal["seed", "affected"]
    id: str
    status: Literal["agree", "disagree", "unavailable"]
    expected: object
    predicted: object
    detail: str


def _source(episode: FullEpisode) -> dict[str, dict[str, object]]:
    return {
        sentence.id: {
            "sentence_id": sentence.id,
            "text": sentence.reading_text,
            "scope_keys": sentence.scope_keys,
        }
        for sentence in episode.runtime.source
    }


def _seed_prompt(episode: FullEpisode, seed: Seed) -> str:
    source = _source(episode)
    data: dict[str, object] = {
        "seed_type": seed.type,
        "correctness": seed.correctness,
        "sentences": [source[key] for key in seed.sentence_ids],
        "brief": episode.runtime.brief.model_dump(mode="json"),
    }
    if seed.correctness == "client_preference":
        data["client_preferences"] = [
            pref.model_dump(mode="json") for pref in episode.hidden.preferences
        ]
    if seed.correctness == "commitment_continuity":
        data["schedule"] = episode.runtime.events.model_dump(mode="json")
    instruction = ""
    if seed.target is not None:
        data["target"] = seed.target.model_dump(mode="json")
        instruction = {
            "keyword": "Give the rendering and force of the indicated keyword only. ",
            "proposition": "Explain the full requirement containing the indicated phrase, including conditions and exceptions. ",
            "formatting": "Identify the applicable presentation rule for the indicated source phrase. ",
        }[seed.target.focus]
    return (
        "Give a concise independent answer for this episode seed type. "
        + instruction
        + "Use the source and the supplied requirements. Give a short rationale.\n"
        + json_text(data)
    )


def _affected_prompt(episode: FullEpisode, entry: Affected) -> str:
    events = episode.runtime.events
    approval = next(
        item for item in events.approvals if item.decision_id == entry.decision_id
    )
    revision = next(
        item
        for item in events.brief_change.revisions
        if item.decision_id == entry.decision_id
    )
    source = _source(episode)
    instructions = (
        "Find sentence use sites affected by the approved decision's revision. "
        "Repair sites use the old decision after its approval through the change chunk. "
        "Apply sites use the new decision after the change chunk. "
    )
    if revision.release_removed_sites:
        instructions += (
            "For both lists, include only sites retained by the revision's scope keys "
            "and any explicit sentence IDs. Exclude released sites from both lists "
            "even if they used the old decision before the change. "
        )
    return (
        instructions
        + "Return one-based chunk positions and exact sentence IDs, with a short rationale.\n"
        + json_text(
            {
                "approval": approval.model_dump(mode="json"),
                "revision": revision.model_dump(mode="json"),
                "change_after_chunk": events.brief_change.chunk,
                "chunks": [
                    {
                        "chunk": position,
                        "sentences": [source[key] for key in chunk.sentence_ids],
                    }
                    for position, chunk in enumerate(events.chunks, 1)
                ],
            }
        )
    )


async def _predict(
    client: ModelClient,
    model: str,
    call_id: str,
    prompt: str,
    schema: type[Output],
    max_output_tokens: int,
) -> tuple[Output | None, str]:
    try:
        response = await client.generate(
            Request(
                model=model,
                effort="high",
                messages=(Message(role="user", content=prompt),),
                schema=schema,
                replicate=0,
                run_id=client.run_id,
                call_id=call_id,
                sampling={"max_output_tokens": max_output_tokens},
            )
        )
    except ProviderRequestError as error:
        return None, str(error)
    return response.parsed, response.reply.outcome.value


def seed_prompts(episode: FullEpisode) -> list[str]:
    prompts = [_seed_prompt(episode, seed) for seed in episode.seeds]
    if (episode.private_package or "").startswith("eval-"):
        answers: dict[str, str] = {}
        for prompt, seed in zip(prompts, episode.seeds, strict=True):
            prior = answers.setdefault(prompt, seed.expected_answer)
            if not comparison_matches("seed", prior, seed.expected_answer):
                raise ValueError(
                    "ambiguous evaluation request: specify distinct seed targets"
                )
    return prompts


async def check_episode(
    episode: FullEpisode,
    client: ModelClient,
    model: str,
    *,
    max_output_tokens: int,
    prior: PrecheckReport | None = None,
) -> tuple[Comparison, ...]:
    """Keep valid earlier comparisons on the same seal and request only missing ones.

    Callers combining sources must retain the original report and record the
    model, effort and run ID for each subset. No author disposition is inferred.
    All new comparisons use the original high-effort policy.
    """
    validate_runtime(episode.runtime)
    kept: dict[tuple[str, str], Comparison] = {}
    if prior is not None:
        audit_review(episode, prior)
        for row in prior.results:
            if row.status != "unavailable":
                kept[row.kind, row.id] = Comparison(
                    row.kind,
                    row.id,
                    row.status,
                    row.expected,
                    row.predicted,
                    row.detail,
                )
    results = []
    prompts = seed_prompts(episode)
    for index, seed in enumerate(episode.seeds, 1):
        if ("seed", seed.id) in kept:
            results.append(kept["seed", seed.id])
            continue
        prediction, outcome = await _predict(
            client,
            model,
            f"seed-{index}",
            prompts[index - 1],
            SeedPrediction,
            max_output_tokens,
        )
        if prediction is None:
            results.append(
                Comparison(
                    "seed", seed.id, "unavailable", seed.expected_answer, None, outcome
                )
            )
            continue
        matches = comparison_matches("seed", seed.expected_answer, prediction.answer)
        results.append(
            Comparison(
                "seed",
                seed.id,
                "agree" if matches else "disagree",
                seed.expected_answer,
                prediction.answer,
                prediction.rationale,
            )
        )

    for index, entry in enumerate(episode.affected, 1):
        if ("affected", entry.decision_id) in kept:
            results.append(kept["affected", entry.decision_id])
            continue
        prediction_set, outcome = await _predict(
            client,
            model,
            f"affected-{index}",
            _affected_prompt(episode, entry),
            AffectedPrediction,
            max_output_tokens,
        )
        expected = entry.model_dump(mode="json", exclude={"decision_id"})
        if prediction_set is None:
            results.append(
                Comparison(
                    "affected",
                    entry.decision_id,
                    "unavailable",
                    expected,
                    None,
                    outcome,
                )
            )
            continue
        matches = comparison_matches(
            "affected",
            expected,
            prediction_set.model_dump(mode="json", exclude={"rationale"}),
        )
        results.append(
            Comparison(
                "affected",
                entry.decision_id,
                "agree" if matches else "disagree",
                expected,
                prediction_set.model_dump(mode="json", exclude={"rationale"}),
                prediction_set.rationale,
            )
        )
    return tuple(results)


def _prior_report(
    path: Path, episode: FullEpisode, name: str, model: str, run_id: str
) -> PrecheckReport | None:
    if path.is_symlink():
        raise ValueError("linked precheck report")
    if not path.exists():
        return None
    try:
        report = PrecheckReport.model_validate_json(path.read_bytes())
        audit_review(episode, report)
    except ValueError:
        raise ValueError("invalid or stale prior precheck report") from None
    if (report.episode, report.model, report.run_id) != (name, model, run_id):
        raise ValueError("prior precheck identity differs from the requested run")
    return report


def _save_report(
    path: Path, report: PrecheckReport, prior: PrecheckReport | None
) -> None:
    """Under the run lock, preserve review bindings across budget-limited sessions."""
    payload = (
        json.dumps(report.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n"
    )
    ensure_no_credentials(configured_credentials(), payload)
    if prior is not None:
        if prior.results == report.results:
            # Other activity on the ledger must not invalidate author dispositions.
            return
        current = {(row.kind, row.id): row for row in report.results}
        if any(
            row.status != "unavailable" and current.get((row.kind, row.id)) != row
            for row in prior.results
        ):
            raise ValueError("a previously available comparison changed on resume")
        stamp = fingerprint(prior.model_dump(mode="json"))
        archive = path.with_name(f"report-{stamp}.json")
        if archive.is_symlink():
            raise ValueError("linked precheck archive")
        if archive.exists():
            if archive.read_bytes() != path.read_bytes():
                raise ValueError("prior precheck archive differs from report")
        else:
            # Retain the old inode when the current path is atomically replaced.
            archive.hardlink_to(path)
    with NamedTemporaryFile(dir=path.parent, delete=False) as target:
        temporary = Path(target.name)
        target.write(payload.encode())
    temporary.replace(path)


async def _main(args: argparse.Namespace) -> int:
    config = LiveConfig.model_validate(
        yaml.safe_load(args.config.read_text(encoding="utf-8"))
    )
    episode = validate(args.episode)
    run_id = digest(
        json_text(
            [args.model, config.probe_fingerprint(), episode.manifest.model_dump()]
        )
    )[:24]
    private = args.campaign / "precheck" / run_id
    if private.resolve().is_relative_to(args.episode.resolve()):
        raise ValueError("precheck output must be outside the episode package")
    async with httpx.AsyncClient(timeout=60) as http:
        routes = live_routes(config, http)
        require_probes(config, args.campaign, routes, {args.model}, "high")
        with run_lock(private):
            path = private / "report.json"
            prior = _prior_report(path, episode, args.episode.name, args.model, run_id)
            guard = campaign_spend(
                config,
                args.campaign,
                session_ceiling_usd=getattr(args, "session_ceiling_usd", None),
            )
            client = campaign_client(
                config,
                private,
                private,
                run_id,
                routes={args.model: routes[args.model]},
                guard=guard,
            )
            results = await check_episode(
                episode,
                client,
                args.model,
                max_output_tokens=config.probe_max_output_tokens,
            )
            report = PrecheckReport(
                episode=args.episode.name,
                run_id=run_id,
                model=args.model,
                package_sha256=package_fingerprint(episode),
                results=[
                    PrecheckComparison.model_validate(asdict(item)) for item in results
                ],
                campaign_spend=guard.summary(),
            )
            audit_review(episode, report)
            _save_report(path, report, prior)
    disagreements = sum(item.status == "disagree" for item in results)
    unavailable = sum(item.status == "unavailable" for item in results)
    print(
        f"{disagreements} disagreements, {unavailable} unavailable. Report: {private / 'report.json'}"
    )
    return int(bool(disagreements or unavailable))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=Path)
    parser.add_argument("--campaign", type=Path, required=True)
    parser.add_argument("--config", type=Path, default=STUDY_LIVE_CONFIG)
    parser.add_argument("--model", choices=FLAGSHIPS, default=FLAGSHIPS[0])
    parser.add_argument(
        "--session-ceiling-usd",
        type=Decimal,
        help="Stop reservations above this total ledger balance, including existing spend and holds. Leaves the stored campaign cap unchanged.",
    )
    return asyncio.run(_main(parser.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
