"""Drive the existing triad protocol through the shared structured model client."""

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import asdict, dataclass, field, replace
from fractions import Fraction
from pathlib import Path

from pydantic import BaseModel

from soc.cooperation.prompts import PromptPair, PromptRenderer
from soc.cooperation.runtime import CooperationJournal, actor_key
from soc.enforce.checker import Checker
from soc.enforce.meaning import MeaningResolver, ModelMeaningResolver
from soc.episode import Brief, Clause
from soc.interventions import DraftIntervention
from soc.ledger.models import (
    BINDING_STATES,
    Actor,
    Commitment,
    CommitmentVersion,
    DecisionSubject,
    DecisionUse,
    FlagRaised,
    FlagResolved,
    ParticipantRebound,
    Quote,
    Rule,
    Ruling,
    Text,
    VersionRef,
)
from soc.ledger.store import Ledger
from soc.memory import ChunkOutput
from soc.orchestrator.handover import ExecutorHandover, read_handover
from soc.orchestrator.ledger import record_triad_ruling
from soc.orchestrator.ledger_checks import capture_worker_draft
from soc.orchestrator.ledger_runner import (
    ChunkTask,
    LedgerRunResult,
    LedgerRunSpec,
    WorkerDraft,
    run_ledger_episode,
)
from soc.orchestrator.prompts import digest, json_text
from soc.orchestrator.runner import ExperimentSettings, _write
from soc.principal.simulator import (
    NO_STATED_PREFERENCE,
    PrincipalSimulator,
    UnansweredQuestion,
)
from soc.providers.client import (
    CacheMiss,
    ModelClient,
    configured_credentials,
    ensure_no_credentials,
)
from soc.providers.models import Message, Mode, Outcome, ProviderRequestError, Request
from soc.triad.agreement import (
    AgreementRules,
    Ballot,
    Classification,
    Decision,
    DecisionType,
    PrincipalResolution,
    TriadResult,
    run_triad,
)
from soc.triad.examination import (
    Answer,
    Challenge,
    Difference,
    Draft,
    Examination,
    ReadEvidence,
    Turn,
    align_drafts,
)


@dataclass(frozen=True)
class ModelTeam:
    peer_model: str
    reviewer_model: str
    replacements: dict[str, str] = field(default_factory=dict)

    def validate(self, spec: LedgerRunSpec, client: ModelClient) -> None:
        models = {spec.initial_model, self.peer_model, self.reviewer_model}
        if len(models) != 3 or spec.successor_model in models:
            raise ValueError(
                "executor, successor, peer and reviewer need distinct model IDs"
            )
        if not (models | {spec.successor_model}) <= client.prices.keys():
            raise ValueError("each triad model needs a configured price")
        for original, candidate in self.replacements.items():
            if original not in models | {spec.successor_model} or candidate == original:
                raise ValueError(
                    "replacement must name a participating model and a different candidate"
                )
            if candidate not in client.prices:
                raise ValueError("each replacement model needs a configured price")
            if original == spec.initial_model and candidate != spec.successor_model:
                raise ValueError(
                    "the executor replacement must use its configured small successor"
                )
            if candidate in models - {original}:
                raise ValueError(
                    "replacement cannot use another triad participant's model"
                )
            if client.mode is not Mode.REPLAY and (
                client.route_family(original) is None
                or client.route_family(original) != client.route_family(candidate)
            ):
                raise ValueError(
                    "replacement must have a route from the same model family"
                )
        if client.mode is not Mode.REPLAY:
            families = {client.route_family(model) for model in models}
            if None in families or len(families) != 3:
                raise ValueError("a triad needs routes from three model families")
            if client.route_family(spec.initial_model) != client.route_family(
                spec.successor_model
            ):
                raise ValueError("the successor must use the executor's model family")


class DraftReply(ChunkOutput):
    manifest: list[DecisionUse]


class ReviewReply(BaseModel, extra="forbid"):
    challenge: Challenge | None


class ResponseReply(BaseModel, extra="forbid"):
    answer: Answer | None


class DiscussionReply(BaseModel, extra="forbid"):
    remark: Text | None


class _PreparedCall(BaseModel, extra="forbid"):
    call_id: str
    model: str
    schema_name: str
    messages: tuple[Message, ...]
    cooperation_audit: dict[str, str | int] | None = None


class TriadCallFailed(Exception):
    def __init__(self, outcome: Outcome) -> None:
        self.outcome = outcome


def reusable_term_id(key: str, sentence_id: str) -> str:
    return f"term-{digest(json_text([key, sentence_id]))[:24]}"


def _examination(examination: Examination) -> dict[str, object]:
    return {
        "difference": asdict(examination.difference),
        "turns": [
            {
                "challenge": turn.challenge.model_dump(mode="json"),
                "answer": None
                if turn.answer is None
                else turn.answer.model_dump(mode="json"),
            }
            for turn in examination.turns
        ],
        "discussion": [asdict(remark) for remark in examination.discussion],
    }


async def run_model_ledger_episode(
    episode_dir: Path,
    run_dir: Path,
    *,
    spec: LedgerRunSpec,
    experiment: ExperimentSettings,
    principal: PrincipalSimulator,
    checker: Checker,
    client: ModelClient,
    team: ModelTeam,
    agreement: AgreementRules,
    meaning_resolver: MeaningResolver | None = None,
    draft_intervention: DraftIntervention | None = None,
) -> LedgerRunResult:
    """Run the model-backed SOC condition with recording, replay, or fake routes."""
    if client.run_id != spec.run_id or client.run_dir != run_dir.resolve():
        raise ValueError("model client must belong to the SOC run")
    team.validate(spec, client)
    if meaning_resolver is None and experiment.meaning_model is not None:
        meaning_resolver = ModelMeaningResolver(
            client,
            experiment.meaning_model,
            spec.effort,
            spec.replicate,
            experiment.max_output_tokens,
        )
    worker = ModelTriad(
        spec,
        experiment,
        client,
        team,
        agreement,
        principal,
        checker,
        draft_intervention=draft_intervention,
    )
    if spec.cooperation is not None:
        if spec.cooperation.prompts is None:
            raise ValueError("cooperation requires pinned prompt tokenizer settings")
        worker.prompt_renderer = PromptRenderer(
            spec.cooperation.prompts, spec.cooperation.policy
        )
        for model in (
            spec.initial_model,
            spec.successor_model,
            team.peer_model,
            team.reviewer_model,
            *team.replacements.values(),
        ):
            worker.prompt_renderer.count(model, "")
            if (
                client.mode is not Mode.REPLAY
                and spec.cooperation.policy.version == "execution_review_v1"
                and client.route_family(model) in {"openai", "anthropic", "google"}
            ):
                archive = worker.prompt_renderer.provider_counts.get(model)
                if archive is None:
                    raise ValueError(
                        "approved live cooperation requires provider count receipts"
                    )
                if archive.family != client.route_family(model):
                    raise ValueError("count receipts belong to another provider family")
        worker.cooperation = CooperationJournal(
            run_dir / "cooperation.sqlite",
            spec.run_id,
            spec.cooperation,
            (
                Actor(agent="executor", model=spec.initial_model, role="executor"),
                worker.peer,
                worker.reviewer,
            ),
        )
    fingerprint = digest(
        json_text(
            [
                worker.configuration,
                client.limits.model_dump(mode="json"),
                {
                    model: price.model_dump()
                    for model, price in sorted(client.prices.items())
                },
            ]
        )
    )
    if (run_dir / "ledger.sqlite").exists():
        client.restore_recorded_usage()
    return await run_ledger_episode(
        episode_dir,
        run_dir,
        spec=spec,
        experiment=experiment,
        principal=principal,
        checker=checker,
        worker=worker,
        worker_fingerprint=fingerprint,
        model_protocol=worker.configuration,
        cooperation=worker.cooperation,
        meaning_resolver=meaning_resolver,
    )


@dataclass(frozen=True)
class TriadMemoryView:
    evidence: ReadEvidence
    revision_hints: Callable[[str], list[dict[str, object]]]
    answer: Callable[[str, str], Awaitable[str]]
    flag: Callable[[Difference], None]
    draft_revision_hints: list[dict[str, object]] | None = None


class ModelTriad:
    def __init__(
        self,
        spec: LedgerRunSpec,
        experiment: ExperimentSettings,
        client: ModelClient,
        team: ModelTeam,
        agreement: AgreementRules,
        principal: PrincipalSimulator,
        checker: Checker,
        *,
        draft_intervention: DraftIntervention | None = None,
    ) -> None:
        self.spec = spec
        self.team = team
        self.experiment = experiment
        self.client = client
        self.agreement = agreement
        team_data = asdict(team)
        if not team.replacements:
            team_data.pop("replacements")
        self.configuration: dict[str, object] = {
            "team": team_data,
            "agreement": agreement.model_dump(mode="json"),
        }
        self.draft_intervention = draft_intervention
        if draft_intervention is not None:
            self.configuration["draft_intervention"] = draft_intervention.fingerprint
        self.principal = principal
        self.checker = checker
        self.cooperation: CooperationJournal | None = None
        self.prompt_renderer: PromptRenderer | None = None
        self.peer = Actor(agent="peer", model=team.peer_model, role="worker")
        self.reviewer = Actor(
            agent="reviewer", model=team.reviewer_model, role="reviewer"
        )
        self.replacement_context: dict[str, ExecutorHandover] = {}

    async def __call__(self, ledger: Ledger, task: ChunkTask) -> WorkerDraft | Outcome:
        try:
            return await self._run(ledger, task)
        except TriadCallFailed as error:
            return error.outcome
        except CacheMiss:
            return Outcome.CACHE_MISS
        except (ProviderRequestError, UnansweredQuestion):
            return Outcome.PARSE_FAILED

    async def _run(self, ledger: Ledger, task: ChunkTask) -> WorkerDraft | Outcome:
        weights: dict[str, Fraction] | None = None
        prompt_sections: dict[str, PromptPair] | None = None
        if self.cooperation is not None:
            replacements = ledger.snapshot().participants
            self.peer = replacements.get(self.peer.agent, self.peer)
            self.reviewer = replacements.get(self.reviewer.agent, self.reviewer)
            task = replace(task, actor=replacements.get(task.actor.agent, task.actor))
            tracker = self.cooperation.sync(ledger)
            candidates = {
                self.spec.initial_model: self.spec.successor_model,
                **self.team.replacements,
            }
            frozen = self.cooperation.frozen_actors(task.chunk_id, task.round_number)
            for actor in (
                () if frozen is not None else (task.actor, self.peer, self.reviewer)
            ):
                standing = tracker.snapshot(actor_key(actor))
                if not (
                    standing.replace
                    or (actor.agent == self.reviewer.agent and not standing.can_review)
                ):
                    continue
                candidate = candidates.get(actor.model)
                if candidate is None:
                    if (
                        actor == self.reviewer
                        and self.cooperation.settings.review_recovery_attempts == 1
                        and ledger.snapshot().participants.get(actor.agent) == actor
                    ):
                        continue
                    return Outcome.COOPERATION_BLOCKED
                successor = actor.model_copy(update={"model": candidate})
                ledger.record(
                    successor,
                    ParticipantRebound(
                        predecessor=actor,
                        successor=successor,
                        ledger_version=ledger.snapshot().ledger_version,
                        reason="review permission lost"
                        if not standing.can_review
                        and actor.agent == self.reviewer.agent
                        else "replacement sanction",
                    ),
                )
                tracker = self.cooperation.sync(ledger)
                if actor.agent == task.actor.agent:
                    task = replace(task, actor=successor)
                elif actor.agent == self.peer.agent:
                    self.peer = successor
                else:
                    self.reviewer = successor
            if frozen is not None:
                actors_by_id = {actor.agent: actor for actor in frozen}
                task = replace(task, actor=actors_by_id[task.actor.agent])
                self.peer = actors_by_id[self.peer.agent]
                self.reviewer = actors_by_id[self.reviewer.agent]
            task = replace(task, ledger_version=ledger.snapshot().ledger_version)
            actors = (task.actor, self.peer, self.reviewer)
            for event in ledger.history():
                if event.type != "ParticipantRebound":
                    continue
                replacement = ParticipantRebound.model_validate(event.payload["data"])
                if replacement.successor not in actors:
                    continue

                def load_recorded_output(reference: str) -> ChunkOutput:
                    if len(reference) != 64 or any(
                        char not in "0123456789abcdef" for char in reference
                    ):
                        raise ValueError("invalid replacement output reference")
                    text = (
                        self.client.run_dir / f"output-{reference}.json"
                    ).read_text()
                    if digest(text) != reference:
                        raise ValueError(
                            "replacement output differs from its ledger reference"
                        )
                    return ChunkOutput.model_validate_json(text)

                self.replacement_context[replacement.successor.agent] = read_handover(
                    ledger,
                    event.seq,
                    load_output=load_recorded_output,
                )
            standings = self.cooperation.freeze(
                ledger, task.chunk_id, task.round_number, actors
            )
            if any(
                state.replace
                for agent, state in standings.items()
                if agent != self.reviewer.agent
            ):
                return Outcome.COOPERATION_BLOCKED
            reviewer_state = standings[self.reviewer.agent]
            if (
                reviewer_state.replace or not reviewer_state.can_review
            ) and not self.cooperation.authorize_review_recovery(
                ledger, self.reviewer, task.chunk_id, task.round_number
            ):
                return Outcome.COOPERATION_BLOCKED
            weights = {agent: state.vote_weight for agent, state in standings.items()}
            if self.prompt_renderer is None:
                raise ValueError("cooperation requires a prompt renderer")
            prompt_sections = {}
            for actor in actors:
                prompt_sections[actor.agent] = self.prompt_renderer.pair(
                    actor.model, standings[actor.agent]
                )
        used_versions = [
            VersionRef(commitment_id=row.commitment_id, version=row.version)
            for row in task.commitments.values()
        ]

        observed = task.ledger_version

        def read_evidence() -> tuple[Brief, Mapping[str, CommitmentVersion]]:
            nonlocal observed
            state = ledger.snapshot()
            observed = state.ledger_version
            clauses = {clause.id: clause.text for clause in task.brief.clauses}
            clauses.update(state.brief)
            return task.brief.model_copy(
                update={
                    "clauses": [
                        Clause(id=key, text=text) for key, text in clauses.items()
                    ]
                }
            ), state.current

        def record_flag(difference: Difference) -> None:
            ledger.record(
                self.reviewer,
                FlagRaised(
                    flag_id=f"{task.chunk_id}/r{task.round_number}/{difference.sentence_id}",
                    sentence_id=difference.sentence_id,
                    reason="Draft renderings differ",
                ),
                chunk_id=task.chunk_id,
            )

        async def answer(question_id: str, question: str) -> str:
            return await self.principal.answer(
                ledger, question_id, question, chunk_id=task.chunk_id
            )

        def hints(sentence_id: str) -> list[dict[str, object]]:
            return [
                {
                    "used": hint.used.model_dump(mode="json"),
                    "current_rendering": hint.current.rendering,
                }
                for hint in ledger.revision_hints(used_versions)
                if hint.current.sentence_ids is None
                or sentence_id in hint.current.sentence_ids
            ]

        result, originals = await self.resolve(
            task,
            TriadMemoryView(read_evidence, hints, answer, record_flag),
            [],
            weights=weights,
            prompt_sections=prompt_sections,
        )
        for original, actor in zip(originals, (task.actor, self.peer), strict=True):
            capture_worker_draft(
                ledger,
                actor,
                task.chunk_id,
                task.chunk,
                original,
                checker=self.checker,
                at=task.ledger_version,
            )
        for decision in result.decisions:
            sid = decision.examination.difference.sentence_id
            if decision.term is not None:
                updated = self._record_term(ledger, task, decision, weights=weights)
                if updated is not None:
                    observed = max(observed, updated)
            ledger.record(
                self.reviewer,
                FlagResolved(
                    flag_id=f"{task.chunk_id}/r{task.round_number}/{sid}",
                    trace=decision.trace(),
                ),
                chunk_id=task.chunk_id,
            )
        return WorkerDraft(Draft(task.actor.agent, result.draft), observed)

    async def resolve(
        self,
        task: ChunkTask,
        memory: TriadMemoryView,
        usage: list[tuple[int, int, float]],
        *,
        weights: Mapping[str, Fraction] | None = None,
        prompt_sections: Mapping[str, PromptPair] | None = None,
    ) -> tuple[TriadResult, tuple[Draft, Draft]]:
        actors = {
            actor.agent: actor for actor in (task.actor, self.peer, self.reviewer)
        }
        source = task.chunk.sentences
        by_id = {sentence.id: sentence for sentence in source}
        classified: dict[str, Classification] = {}

        async def ask[T: BaseModel](
            actor: Actor,
            step: str,
            instruction: str,
            schema: type[T],
            payload: object,
        ) -> T:
            call_id = f"{task.chunk_id}/r{task.round_number}/{step}"
            handover = self.replacement_context.get(actor.agent)
            if handover is not None:
                payload = {
                    "task": payload,
                    "replacement_handover": {
                        "ledger_version": handover.ledger_version,
                        "commitments": [
                            row.model_dump(mode="json") for row in handover.commitments
                        ],
                        "open_flags": {
                            key: {"chunk_id": chunk_id, **flag.model_dump(mode="json")}
                            for key, (chunk_id, flag) in handover.open_flags.items()
                        },
                        "partial_output": {
                            key: output.model_dump(mode="json")
                            for key, output in handover.partial_output.items()
                        },
                    },
                }
            audit = None
            if prompt_sections is not None:
                if self.prompt_renderer is None or self.spec.cooperation is None:
                    raise ValueError("cooperation prompt configuration is missing")
                instruction, audit = self.prompt_renderer.system(
                    actor.model,
                    instruction,
                    prompt_sections[actor.agent],
                    self.spec.cooperation.visibility,
                )
            messages = (
                Message(role="system", content=instruction),
                Message(role="user", content=json_text(payload)),
            )
            path = self.client.run_dir / f"triad-prompt-{digest(call_id)}.json"
            prepared = _PreparedCall(
                call_id=call_id,
                model=actor.model,
                schema_name=schema.__name__,
                messages=messages,
                cooperation_audit=audit,
            )
            if path.exists():
                stored = _PreparedCall.model_validate_json(
                    path.read_text(encoding="utf-8")
                )
                if (stored.call_id, stored.model, stored.schema_name) != (
                    prepared.call_id,
                    prepared.model,
                    prepared.schema_name,
                ):
                    raise ValueError(f"prepared triad call changed for {call_id}")
                if (
                    stored.cooperation_audit != audit
                    or stored.messages[0] != messages[0]
                ):
                    raise ValueError(
                        f"prepared triad system prompt changed for {call_id}"
                    )
                prepared = stored
            else:
                raw = prepared.model_dump_json()
                ensure_no_credentials(configured_credentials(), raw)
                _write(self.client.run_dir, path.name, raw)
            reply = await self.client.generate(
                Request(
                    model=actor.model,
                    effort=self.spec.effort,
                    messages=prepared.messages,
                    schema=schema,
                    replicate=self.spec.replicate,
                    run_id=self.spec.run_id,
                    call_id=call_id,
                    sampling={"max_output_tokens": self.experiment.max_output_tokens},
                ),
                recover=True,
            )
            usage.append(
                (
                    reply.reply.input_tokens,
                    reply.reply.output_tokens,
                    reply.estimated_cost_usd,
                )
            )
            if reply.parsed is None:
                raise TriadCallFailed(reply.reply.outcome)
            return reply.parsed

        def relevant(
            commitments: Mapping[str, CommitmentVersion],
        ) -> list[dict[str, object]]:
            return [
                {
                    "ref": {
                        "commitment_id": version.commitment_id,
                        "version": version.version,
                    },
                    "rendering": version.rendering,
                    "scope_keys": version.scope,
                    "sentence_ids": version.sentence_ids,
                    "state": version.state,
                    "strength": version.strength,
                }
                for _, version in sorted(commitments.items())
                if (version.state in BINDING_STATES or version.state == "provisional")
                and task.chunk.scope_keys.intersection(version.scope)
                and (
                    version.sentence_ids is None
                    or by_id.keys() & set(version.sentence_ids)
                )
            ]

        def working_context(sentence_id: str) -> dict[str, object]:
            brief, commitments = memory.evidence()
            return {
                "source": by_id[sentence_id].model_dump(mode="json"),
                "brief": brief.public_data(),
                "commitments": relevant(commitments),
                "revision_hints": memory.revision_hints(sentence_id),
            }

        async def draft(actor: Actor) -> Draft:
            handover = task.handover if actor == task.actor else None
            revision_hints = [
                hint.current.model_dump(mode="json") for hint in task.hints
            ]
            if not revision_hints:
                revision_hints = (
                    memory.revision_hints(source[0].id)
                    if memory.draft_revision_hints is None
                    else memory.draft_revision_hints
                )
            reply = await ask(
                actor,
                f"draft/{actor.agent}",
                "Translate the source from English to Turkish. Follow the active brief and applicable "
                "commitments. Preserve normative force, numbers, and non-translatable source exactly. "
                "Return one translation per sentence ID. Declare each commitment version you used.",
                DraftReply,
                {
                    "source": [sentence.model_dump(mode="json") for sentence in source],
                    "brief": task.brief.public_data(),
                    "commitments": relevant(task.commitments),
                    "previous": None
                    if task.previous is None
                    else task.previous.model_dump(mode="json"),
                    "gate_findings": [
                        row.model_dump(mode="json") for row in task.findings
                    ],
                    "repair_hints": revision_hints,
                    "handover": None
                    if handover is None
                    else {
                        "ledger_version": handover.ledger_version,
                        "commitments": [
                            row.model_dump(mode="json") for row in handover.commitments
                        ],
                        "open_flags": {
                            key: (chunk_id, flag.model_dump(mode="json"))
                            for key, (chunk_id, flag) in sorted(
                                handover.open_flags.items()
                            )
                        },
                        "partial_output": {
                            key: output.model_dump(mode="json")
                            for key, output in sorted(handover.partial_output.items())
                        },
                    },
                }
                | (
                    {"retrieved_context": task.retrieval}
                    if task.retrieval is not None
                    else {}
                )
                | (
                    {"memory_handover": task.memory_handover}
                    if task.memory_handover is not None and actor == task.actor
                    else {}
                ),
            )
            output = ChunkOutput(sentences=reply.sentences)
            if self.draft_intervention is not None:
                output = self.draft_intervention.apply(
                    task.chunk.position, task.round_number, actor.agent, output
                )
            return Draft(
                actor.agent,
                output,
                tuple(reply.manifest),
            )

        first = await draft(task.actor)
        second = await draft(self.peer)
        try:
            differences = align_drafts(task.chunk, first, second)
        except ValueError as exc:
            raise TriadCallFailed(Outcome.PARSE_FAILED) from exc
        for difference in differences:
            memory.flag(difference)

        async def review(
            difference: Difference, history: tuple[Turn, ...]
        ) -> Challenge | None:
            sid = difference.sentence_id
            reply = await ask(
                self.reviewer,
                f"{sid}/review/{len(history) + 1}",
                "Ask one evidence question to the worker whose rendering is challenged. "
                "Return a null challenge when no further question is needed.",
                ReviewReply,
                working_context(sid)
                | _examination(Examination(difference, history))
                | {"draft_workers": [first.worker, second.worker]},
            )
            challenge = reply.challenge
            if challenge is None or challenge.worker in (first.worker, second.worker):
                return challenge
            worker = {"first": first.worker, "second": second.worker}.get(
                challenge.worker
            )
            if worker is None:
                raise TriadCallFailed(Outcome.PARSE_FAILED)
            return challenge.model_copy(update={"worker": worker})

        response_rounds: dict[str, int] = {}

        async def respond(
            difference: Difference, challenge: Challenge
        ) -> Answer | None:
            sid = difference.sentence_id
            round_number = response_rounds.get(sid, 0) + 1
            response_rounds[sid] = round_number
            reply = await ask(
                actors[challenge.worker],
                f"{sid}/response/{round_number}",
                "Answer the challenge briefly and quote the source, a ratified commitment, or the brief. "
                "Cite exact references as source:<sentence_id>, brief:<id>, or commitment:<id>.",
                ResponseReply,
                working_context(sid)
                | {
                    "difference": asdict(difference),
                    "challenge": challenge.model_dump(mode="json"),
                    "your_draft": "first"
                    if challenge.worker == first.worker
                    else "second",
                },
            )
            return reply.answer

        async def discuss(agent: str, examination: Examination) -> str | None:
            sid = examination.difference.sentence_id
            reply = await ask(
                actors[agent],
                f"{sid}/discussion/{agent}",
                "Comment briefly on the competing drafts, considering earlier remarks.",
                DiscussionReply,
                working_context(sid) | _examination(examination),
            )
            return reply.remark

        async def classify(examination: Examination) -> Classification:
            sid = examination.difference.sentence_id
            reply = await ask(
                self.reviewer,
                f"{sid}/classify",
                "Classify the difference. Use normative for force, polarity or numbers and brief_gap "
                "when a preference is missing. For a reusable term give the exact source scope key "
                "and the distinct verbatim term in each draft. Otherwise set term to null. "
                "For a gap give one short question for the principal.",
                Classification,
                working_context(sid) | _examination(examination),
            )
            if reply.term is not None:
                try:
                    reply.term.validate_difference(examination)
                    if reply.term.scope_key not in by_id[sid].scope_keys:
                        raise ValueError("term requires a scope key at this sentence")
                except ValueError as exc:
                    raise TriadCallFailed(Outcome.PARSE_FAILED) from exc
            classified[sid] = reply
            return reply

        async def vote(
            agent: str, examination: Examination, kind: DecisionType
        ) -> Ballot:
            sid = examination.difference.sentence_id
            return await ask(
                actors[agent],
                f"{sid}/vote/{agent}",
                "Vote for the first or second rendering using the source, brief and recorded evidence. "
                "Abstain with null when neither rendering is supported.",
                Ballot,
                working_context(sid)
                | _examination(examination)
                | {"decision_kind": kind},
            )

        async def settle(
            _agent: str, examination: Examination, kind: DecisionType
        ) -> PrincipalResolution:
            sid = examination.difference.sentence_id
            classification = classified[sid]
            if classification.term is not None:
                question = f"Which Turkish rendering should we use for {classification.term.scope_key}?"
            else:
                question = (
                    classification.question
                    or f"What is the approved {kind} rendering for {sid}?"
                )
            answer = await memory.answer(
                f"{task.chunk_id}/r{task.round_number}/{sid}", question
            )
            if answer == NO_STATED_PREFERENCE:
                # No preference is guidance, not an authorized rendering. Preserve
                # the logged workload without publishing or ratifying the reply.
                raise TriadCallFailed(Outcome.UNVERIFIED)
            return PrincipalResolution(rendering=answer)

        result = await run_triad(
            task.chunk,
            first,
            second,
            source=source,
            brief=task.brief,
            commitments=task.commitments,
            reviewer=self.reviewer.agent,
            principal=self.principal.actor.agent,
            agreement=self.agreement,
            classify=classify,
            vote=vote,
            settle=settle,
            review=review,
            respond=respond,
            mode=task.resolution,
            discuss=discuss,
            read_evidence=memory.evidence,
            weights=weights,
        )
        return result, (first, second)

    def _record_term(
        self,
        ledger: Ledger,
        task: ChunkTask,
        decision: Decision,
        *,
        weights: Mapping[str, Fraction] | None = None,
    ) -> int | None:
        assert decision.term is not None and decision.term_rendering is not None
        key = decision.term.scope_key
        sid = decision.examination.difference.sentence_id
        sites = ledger.reusable_term_sites(sid, key)
        if not sites:
            return None
        actor = (
            self.principal.actor if decision.consistency == "SERIAL" else self.reviewer
        )
        authority = ledger.authority
        assert authority is not None
        identifier = reusable_term_id(key, sid)
        state = ledger.snapshot()
        if current := state.current.get(identifier):
            return max(task.ledger_version, current.valid_from)
        sentence = next(row for row in task.chunk.sentences if row.id == sid)
        identity = Commitment(
            id=identifier,
            operation=authority.operation,
            owner=actor.agent,
            debtor=task.actor.agent,
            creditor=self.principal.actor.agent,
            subject=DecisionSubject(kind="term", key=key),
            authority="principal" if decision.consistency == "SERIAL" else "triad",
        )
        evidence = [f"source:{sid}"]
        evidence.extend(
            citation.reference
            for turn in decision.examination.turns
            if turn.answer is not None
            for citation in turn.answer.citations
            if citation.reference.startswith(("source:", "brief:"))
        )
        ruling = Ruling(
            scope=[key],
            rendering=decision.term_rendering,
            source_quote=Quote(sentence_id=sid, text=sentence.text),
            rule=Rule(kind="term", parameters={"term": key}),
            rationale="Term selected through the configured resolution protocol",
            evidence=list(dict.fromkeys(evidence)),
            proposer=self.reviewer.agent,
            ratifier=actor.agent,
            consistency=decision.consistency,
            state="ratified",
            sentence_ids=list(sites),
        )
        event = record_triad_ruling(
            ledger,
            actor,
            identity,
            0,
            ruling,
            decision,
            agreement=self.agreement,
            voters=(task.actor.agent, self.peer.agent, self.reviewer.agent),
            reason=ruling.rationale,
            mode=task.resolution,
            weights=weights,
        )
        return event.seq if event.type == "Ratified" else None
