"""Run a public episode against the SOC ledger with a pluggable chunk worker."""

import asyncio
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from soc.cooperation.runtime import CooperationJournal, CooperationSettings
from soc.enforce.checker import Checker
from soc.enforce.meaning import (
    CheckAssessment,
    MeaningResolver,
    MeaningStore,
    MeaningUnavailable,
)
from soc.enforce.reporting import build_check_reports
from soc.episode import Approval, Brief, Clause, Episode, load_runtime, validate_runtime
from soc.ledger.models import (
    BINDING_STATES,
    Actor,
    ChunkBuilt,
    CommitmentVersion,
    DecisionCaptured,
    DecisionDeclared,
    DecisionUse,
    GateDecision,
    GateFinding,
    OperationAuthority,
)
from soc.ledger.store import ChunkIdBase, Ledger, RevisionHint
from soc.memory import ChunkInput, ChunkOutput
from soc.orchestrator.handover import ExecutorHandover, rebind_executor
from soc.orchestrator.journal import open_journal
from soc.orchestrator.ledger_checks import (
    capture_worker_draft,
    gate_chunk,
    gate_chunks,
    score_chunks,
)
from soc.orchestrator.prompts import digest, json_text
from soc.orchestrator.runner import ExperimentSettings, RunSpec, _write
from soc.orchestrator.scheduled import record_approval, record_revisions
from soc.principal.simulator import PrincipalSimulator
from soc.providers.client import (
    CacheMiss,
    configured_credentials,
    ensure_no_credentials,
)
from soc.providers.models import Outcome, ProviderRequestError
from soc.triad.agreement import ResolutionMode
from soc.triad.examination import Draft


class LedgerRunSpec(RunSpec):
    resolution: ResolutionMode = "cross_examination"
    max_in_flight: int = Field(default=3, ge=1, le=3)
    chunk_id_base: ChunkIdBase = 1
    cooperation: CooperationSettings | None = None

    @model_validator(mode="after")
    def cooperation_is_sequential(self) -> Self:
        if self.cooperation is not None and self.max_in_flight != 1:
            raise ValueError("cooperation currently requires max_in_flight: 1")
        return self


@dataclass(frozen=True)
class ChunkTask:
    chunk_id: str
    chunk: ChunkInput
    actor: Actor
    ledger_version: int
    brief: Brief
    commitments: dict[str, CommitmentVersion]
    resolution: ResolutionMode
    handover: ExecutorHandover | None
    round_number: int
    previous: ChunkOutput | None
    findings: tuple[GateFinding, ...]
    hints: tuple[RevisionHint, ...]
    retrieval: str | None = None
    memory_handover: str | None = None


@dataclass(frozen=True)
class WorkerDraft:
    draft: Draft
    ledger_version: int


type LedgerWorker = Callable[[Ledger, ChunkTask], Awaitable[WorkerDraft | Outcome]]


@dataclass(frozen=True)
class LedgerRunResult:
    status: Literal["completed", "blocked", "budget_exhausted", "failed", "unverified"]
    outcome: Outcome
    outputs: dict[str, ChunkOutput]


async def run_ledger_episode(
    episode_dir: Path,
    run_dir: Path,
    *,
    spec: LedgerRunSpec,
    experiment: ExperimentSettings,
    principal: PrincipalSimulator,
    checker: Checker,
    worker: LedgerWorker,
    worker_fingerprint: str | None = None,
    model_protocol: dict[str, object] | None = None,
    cooperation: CooperationJournal | None = None,
    meaning_resolver: MeaningResolver | None = None,
) -> LedgerRunResult:
    """Drive drafting, durable builds, scheduled events, and final acceptance."""
    episode = validate_runtime(
        load_runtime(episode_dir),
        require_checkable=experiment.require_checkable,
        normative=experiment.normative,
    )
    if (spec.cooperation is None) != (cooperation is None):
        raise ValueError("cooperation settings require a runtime observer")
    if cooperation is not None and cooperation.settings != spec.cooperation:
        raise ValueError("cooperation observer differs from the run configuration")
    fingerprint = digest(
        json_text(
            [
                spec.model_dump(mode="json"),
                experiment.model_dump(mode="json"),
                episode.model_dump(mode="json"),
                principal.actor.model_dump(mode="json"),
                principal.fingerprint,
                None
                if meaning_resolver is None
                else meaning_resolver.actor.model_dump(mode="json"),
                *([worker_fingerprint] if worker_fingerprint is not None else []),
            ]
        )
    )
    authority = OperationAuthority(
        operation=spec.episode_id, principal=principal.actor.agent
    )
    with (
        open_journal(run_dir, fingerprint),
        Ledger(
            run_dir / "ledger.sqlite",
            spec.run_id,
            episode=episode,
            authority=authority,
            chunk_id_base=spec.chunk_id_base,
        ) as ledger,
    ):
        run = _LedgerExecution(
            ledger,
            run_dir,
            spec,
            experiment,
            checker,
            principal,
            worker,
            model_protocol,
            cooperation,
            meaning_resolver,
        )
        return await run.execute(episode)


class _LedgerExecution:
    def __init__(
        self,
        ledger: Ledger,
        directory: Path,
        spec: LedgerRunSpec,
        experiment: ExperimentSettings,
        checker: Checker,
        principal: PrincipalSimulator,
        worker: LedgerWorker,
        model_protocol: dict[str, object] | None,
        cooperation: CooperationJournal | None,
        meaning_resolver: MeaningResolver | None,
    ) -> None:
        self.ledger = ledger
        self.directory = directory
        self.spec = spec
        self.experiment = experiment
        self.checker = checker
        self.principal = principal
        self.worker = worker
        self.model_protocol = model_protocol
        self.cooperation = cooperation
        self.meaning = MeaningStore(directory / "meaning.sqlite")
        self.meaning_resolver = meaning_resolver
        self.actor = Actor(agent="executor", model=spec.initial_model, role="executor")
        self.successor = self.actor.model_copy(update={"model": spec.successor_model})
        self.handover: ExecutorHandover | None = None
        self.chunks = {
            key: ChunkInput(position, sentences)
            for position, (key, sentences) in enumerate(
                zip(ledger.public_chunk_ids, ledger.public_chunks(), strict=True), 1
            )
        }

    def load_output(self, ref: str) -> ChunkOutput:
        if len(ref) != 64 or any(char not in "0123456789abcdef" for char in ref):
            raise ValueError("invalid ledger runner output reference")
        data = (self.directory / f"output-{ref}.json").read_text(encoding="utf-8")
        if digest(data) != ref:
            raise ValueError("stored chunk output differs from its ledger reference")
        return ChunkOutput.model_validate_json(data)

    async def build(
        self,
        chunk_id: str,
        findings: tuple[GateFinding, ...] = (),
        *,
        path: Literal["review", "gate", "final_sweep"] = "review",
    ) -> Outcome:
        state = self.ledger.snapshot()
        self.actor = state.participants.get(self.actor.agent, self.actor)
        current = state.chunks.get(chunk_id)
        base = 0 if current is None else current.build_number
        repair = (
            None
            if current is None
            else self.ledger.repair_request(self.actor, chunk_id, path)
        )
        if current is not None and (
            not (findings or repair) or base > self.experiment.max_repair_rounds
        ):
            return Outcome.OK
        chunk = self.chunks[chunk_id]
        clauses = {
            clause.id: clause.text for clause in self.ledger.initial_brief().clauses
        }
        clauses.update(state.brief)
        task = ChunkTask(
            chunk_id=chunk_id,
            chunk=chunk,
            actor=self.actor,
            ledger_version=state.ledger_version,
            brief=self.ledger.initial_brief().model_copy(
                update={
                    "clauses": [
                        Clause(id=key, text=text) for key, text in clauses.items()
                    ]
                }
            ),
            commitments={
                key: ruling
                for key, ruling in state.current.items()
                if ruling.state in BINDING_STATES or ruling.state == "provisional"
            },
            resolution=self.spec.resolution,
            handover=self.handover,
            round_number=base,
            previous=None
            if current is None or current.output_ref is None
            else self.load_output(current.output_ref),
            findings=findings,
            hints=() if repair is None else repair.hints,
        )
        candidate = await self.worker(self.ledger, task)
        if isinstance(candidate, Outcome):
            if candidate is Outcome.OK:
                raise ValueError("a successful worker must return a draft")
            return candidate
        self.actor = self.ledger.snapshot().participants.get(
            self.actor.agent, self.actor
        )
        if candidate.draft.worker != self.actor.agent:
            raise ValueError("chunk worker returned a draft for a different executor")
        translated = [row.sentence_id for row in candidate.draft.output.sentences]
        if len(translated) != len(chunk.sentences) or set(translated) != {
            row.id for row in chunk.sentences
        }:
            raise ValueError("chunk output must contain each scheduled sentence once")
        latest = self.ledger.snapshot()
        if not task.ledger_version <= candidate.ledger_version <= latest.ledger_version:
            raise ValueError("draft must identify the ledger snapshot it used")
        output = candidate.draft.output.model_dump_json()
        ensure_no_credentials(configured_credentials(), output)
        ref = digest(output)
        _write(self.directory, f"output-{ref}.json", output)
        evidence = capture_worker_draft(
            self.ledger,
            self.actor,
            chunk_id,
            chunk,
            candidate.draft,
            checker=self.checker,
            at=candidate.ledger_version,
        )
        observed: dict[tuple[str, int, str], DecisionUse] = {}
        for event in evidence:
            entry: DecisionDeclared | DecisionCaptured
            if event.type == "DecisionDeclared":
                entry = DecisionDeclared.model_validate(event.payload["data"])
                if not entry.verified:
                    continue
            else:
                entry = DecisionCaptured.model_validate(event.payload["data"])
            key = (entry.ref.commitment_id, entry.ref.version)
            version = latest.versions[key]
            if version.valid_from <= candidate.ledger_version and (
                version.valid_until is None
                or candidate.ledger_version < version.valid_until
            ):
                observed[(*key, entry.sentence_id)] = DecisionUse(
                    ref=entry.ref, sentence_id=entry.sentence_id
                )
        sites = list(observed.values())
        uses = list(
            {
                (site.ref.commitment_id, site.ref.version): site.ref for site in sites
            }.values()
        )
        self.ledger.record(
            self.actor,
            ChunkBuilt(
                build_number=base + 1,
                output_ref=ref,
                ledger_version=candidate.ledger_version,
                uses=uses,
                decisions={
                    use.commitment_id: latest.versions[
                        (use.commitment_id, use.version)
                    ].rendering
                    for use in uses
                },
                use_sites=sites,
            ),
            chunk_id=chunk_id,
            base_build=base,
        )
        return Outcome.OK

    async def build_and_gate(
        self,
        chunk_id: str,
        *,
        path: Literal["review", "gate", "final_sweep"] = "review",
    ) -> Outcome:
        findings: tuple[GateFinding, ...] = ()
        while True:
            outcome = await self.build(chunk_id, findings, path=path)
            if outcome is not Outcome.OK:
                return outcome
            current = self.ledger.snapshot().chunks[chunk_id]
            assessments: list[CheckAssessment] = []
            event = gate_chunk(
                self.ledger,
                self.actor,
                chunk_id,
                self.chunks[chunk_id],
                build_number=current.build_number,
                checker=self.checker,
                load_output=self.load_output,
                normative=self.experiment.normative,
                observe=assessments.append,
            )
            verdict = GateDecision.model_validate(event.payload["data"])
            for assessment in assessments:
                self.meaning.observe(
                    assessment.context_id, assessment.must_checks, assessment.held
                )
            if self.cooperation is not None:
                self.cooperation.sync(self.ledger)
            if (
                not any(row.outcome == "block" for row in verdict.findings)
                or current.build_number > self.experiment.max_repair_rounds
            ):
                return Outcome.OK
            findings = tuple(verdict.findings)
            path = "gate"

    async def execute(self, episode: Episode) -> LedgerRunResult:
        self.episode_hash = digest(episode.model_dump_json())
        approvals: dict[int, list[Approval]] = defaultdict(list)
        for approval in episode.events.approvals:
            approvals[approval.chunk].append(approval)
        schedule = episode.events
        change = schedule.brief_change
        boundaries = sorted(
            {*approvals, schedule.executor_change_after, change.chunk, len(self.chunks)}
        )
        chunk_ids = list(self.chunks)
        start = 0
        for end in boundaries:
            for offset in range(start, end, self.spec.max_in_flight):
                batch = chunk_ids[offset : min(end, offset + self.spec.max_in_flight)]
                state = self.ledger.snapshot()
                batch = [
                    key
                    for key in batch
                    if key not in state.chunks
                    or key not in state.gates
                    or state.gates[key].build_number != state.chunks[key].build_number
                    or (
                        any(row.outcome == "block" for row in state.gates[key].findings)
                        and state.chunks[key].build_number
                        <= self.experiment.max_repair_rounds
                    )
                ]
                async with asyncio.TaskGroup() as group:
                    pending = [
                        group.create_task(self.build_and_gate(key)) for key in batch
                    ]
                for task in pending:
                    if (outcome := task.result()) is not Outcome.OK:
                        return self.publish(outcome, accepted=False)
            start = end
            for approval in approvals[end]:
                record_approval(self.ledger, self.principal.actor, episode, approval)
            if end == schedule.executor_change_after:
                self.actor = self.ledger.snapshot().participants.get(
                    self.actor.agent, self.actor
                )
                if self.actor.model != self.successor.model:
                    self.handover = rebind_executor(
                        self.ledger,
                        self.actor,
                        self.successor,
                        load_output=self.load_output,
                    )
                self.actor = self.successor
            if end == change.chunk:
                self.principal.issue_brief_change(self.ledger, change, after_chunk=end)
                record_revisions(self.ledger, self.principal.actor, episode)
        for chunk_id in sorted(self.ledger.snapshot().stale_chunks):
            outcome = await self.build_and_gate(chunk_id, path="final_sweep")
            if outcome is not Outcome.OK:
                return self.publish(outcome, accepted=False)
        try:
            return await self.finalize()
        except MeaningUnavailable as error:
            return self.publish(error.outcome, accepted=False)
        except CacheMiss:
            return self.publish(Outcome.CACHE_MISS, accepted=False)
        except ProviderRequestError:
            return self.publish(Outcome.PARSE_FAILED, accepted=False)

    async def finalize(self) -> LedgerRunResult:
        for _ in range(self.experiment.max_repair_rounds + 2):
            assessments: list[CheckAssessment] = []
            events = gate_chunks(
                self.ledger,
                self.actor,
                {key: (chunk, None) for key, chunk in self.chunks.items()},
                checker=self.checker,
                load_output=self.load_output,
                normative=self.experiment.normative,
                path="final_sweep",
                observe=assessments.append,
            )
            for assessment in assessments:
                self.meaning.observe(
                    assessment.context_id, assessment.must_checks, assessment.held
                )
                for check in assessment.held:
                    resolution = await self.meaning.resolve(
                        check, self.meaning_resolver
                    )
                    if resolution is not None:
                        self.ledger.record(
                            resolution.resolver, resolution, chunk_id=check.chunk_id
                        )
            if any(assessment.held for assessment in assessments):
                events = gate_chunks(
                    self.ledger,
                    self.actor,
                    {key: (chunk, None) for key, chunk in self.chunks.items()},
                    checker=self.checker,
                    load_output=self.load_output,
                    normative=self.experiment.normative,
                    path="final_sweep",
                )
            verdicts = {
                event.chunk_id: GateDecision.model_validate(event.payload["data"])
                for event in events
            }
            repaired = False
            for key, verdict in verdicts.items():
                if key is not None and any(
                    row.outcome == "block" for row in verdict.findings
                ):
                    before = self.ledger.snapshot().chunks[key].build_number
                    outcome = await self.build_and_gate(key, path="final_sweep")
                    if outcome is not Outcome.OK:
                        return self.publish(outcome, accepted=False)
                    repaired |= self.ledger.snapshot().chunks[key].build_number > before
            if repaired:
                continue
            held = any(verdict.held for verdict in verdicts.values())
            blocked = any(
                finding.outcome == "block"
                for verdict in verdicts.values()
                for finding in verdict.findings
            )
            return self.publish(
                Outcome.UNVERIFIED if held and not blocked else Outcome.OK,
                accepted=all(row.accepted for row in verdicts.values()),
            )
        return self.publish(Outcome.HELD_VIOLATION, accepted=False)

    def publish(self, outcome: Outcome, *, accepted: bool) -> LedgerRunResult:
        if self.cooperation is not None:
            self.cooperation.sync(self.ledger)
        state = self.ledger.snapshot()
        outputs = {
            key: self.load_output(build.output_ref)
            for key, build in state.chunks.items()
            if build.output_ref is not None
        }
        status: Literal[
            "completed", "blocked", "budget_exhausted", "failed", "unverified"
        ]
        if outcome is Outcome.OK:
            status = "completed" if accepted else "blocked"
        elif outcome is Outcome.UNVERIFIED:
            status = "unverified"
        elif outcome in {Outcome.COOPERATION_BLOCKED, Outcome.HELD_VIOLATION}:
            status = "blocked"
        else:
            status = (
                "budget_exhausted" if outcome is Outcome.BUDGET_EXHAUSTED else "failed"
            )
        _write(
            self.directory,
            "final_chunks.jsonl",
            "".join(
                json_text(
                    {
                        "chunk": self.chunks[key].position,
                        **outputs[key].model_dump(mode="json"),
                    }
                )
                + "\n"
                for key in self.chunks
                if key in outputs
            ),
        )
        assessments: list[CheckAssessment] = []
        findings = (
            state.gates
            if outcome is Outcome.OK
            else score_chunks(
                self.ledger,
                {key: self.chunks[key] for key in outputs},
                checker=self.checker,
                load_output=self.load_output,
                normative=self.experiment.normative,
                observe=assessments.append,
            )
        )
        for assessment in assessments:
            self.meaning.observe(
                assessment.context_id, assessment.must_checks, assessment.held
            )
        findings = {
            key: row.model_copy(
                update={
                    "findings": [
                        finding.model_copy(update={"outcome": "unverified"})
                        if finding.outcome == "held"
                        else finding
                        for finding in row.findings
                    ]
                }
            )
            for key, row in findings.items()
        }
        _write(
            self.directory,
            "unknowns.json",
            json_text(
                {
                    "condition": self.spec.condition,
                    "episode_id": self.spec.episode_id,
                    "run_id": self.spec.run_id,
                    **self.meaning.report(
                        limit=self.experiment.unknown_rate_limit,
                        unverified_final=sum(
                            finding.outcome == "unverified"
                            for verdict in findings.values()
                            for finding in verdict.findings
                        ),
                    ),
                }
            )
            + "\n",
        )
        _write(
            self.directory,
            "assembly.json",
            json_text(
                {"accepted": status == "completed" and accepted, "status": status}
            )
            + "\n",
        )
        _write(
            self.directory,
            "final_findings.jsonl",
            "".join(
                json_text(
                    {
                        "chunk": self.chunks[key].position,
                        **findings[key].model_dump(mode="json"),
                    }
                )
                + "\n"
                for key in self.chunks
                if key in findings
                and findings[key].build_number == state.chunks[key].build_number
            ),
        )
        first: dict[int, list[dict[str, object]]] = {}
        for event in self.ledger.history():
            if event.type != "GateDecision" or event.chunk_id not in self.chunks:
                continue
            gate = GateDecision.model_validate(event.payload["data"])
            position = self.chunks[event.chunk_id].position
            if gate.build_number == 1 and position not in first:
                first[position] = [row.model_dump(mode="json") for row in gate.findings]
        last = {
            self.chunks[key].position: [
                row.model_dump(mode="json") for row in verdict.findings
            ]
            for key, verdict in findings.items()
            if key in outputs and verdict.build_number == state.chunks[key].build_number
        }
        for name, data in build_check_reports(
            [chunk.position for chunk in self.chunks.values()], first, last
        ).items():
            _write(self.directory, name, data)
        _write(
            self.directory,
            "run.json",
            json_text(
                {
                    **self.spec.model_dump(mode="json"),
                    "episode_sha256": self.episode_hash,
                    "model_protocol": self.model_protocol,
                    "status": status,
                    "outcome": outcome,
                    "chunks_completed": len(outputs),
                    "meaning_usage": asdict(self.meaning.usage(self.meaning_resolver)),
                }
            )
            + "\n",
        )
        return LedgerRunResult(status, outcome, outputs)
