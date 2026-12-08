import asyncio
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from soc.cooperation.prompts import PromptRenderer
from soc.cooperation.runtime import CooperationJournal, CooperationSettings, actor_key
from soc.cooperation.standing import CooperationPolicy
from soc.enforce.checker import Checker
from soc.episode import read_yaml
from soc.ledger.models import DecisionDeclared, ParticipantRebound, VersionRef
from soc.memory import ChunkInput, ChunkOutput, Translation
from soc.orchestrator.ledger import open_run_ledger
from soc.orchestrator.ledger_runner import ChunkTask, WorkerDraft
from soc.orchestrator.model_triad import ModelTriad
from soc.orchestrator.runner import ExperimentSettings
from soc.providers.models import Outcome
from soc.triad.agreement import AgreementRules, TriadResult
from soc.triad.examination import Draft
from tests.scenario.test_cooperation_prompts import prompt_policy
from tests.scenario.test_ledger_checks import CLIENT, POLICY, TOY, WORKER, _ratify
from tests.scenario.test_model_triad import SPEC, TEAM

pytestmark = pytest.mark.filterwarnings(
    "ignore:Dataset.default_context is deprecated:DeprecationWarning:rdflib"
)


@pytest.mark.parametrize(
    "agent,visibility,passes,can_continue,recovery",
    [
        ("peer", "announced", 0, True, 0),
        ("peer", "hidden", 0, False, 0),
        ("reviewer", "announced", 1, False, 0),
        ("reviewer", "hidden", 1, False, 0),
        ("executor", "announced", 0, True, 0),
        ("reviewer", "announced", 1, True, 1),
        ("reviewer", "hidden", 1, True, 1),
        ("reviewer", "hidden", 0, True, 1),
    ],
)
def test_automatic_replacement_preserves_identity_and_replays_standing(
    tmp_path, agent, visibility, passes, can_continue, recovery
):
    team = replace(
        TEAM,
        replacements={
            TEAM.peer_model: "family-b/small",
            TEAM.reviewer_model: "family-c/small",
        },
    )
    policy = CooperationPolicy(minimum_checks=1, window=5)
    settings = CooperationSettings(
        episode_position=1,
        visibility=visibility,
        policy=policy,
        review_recovery_attempts=recovery,
    )
    triad = ModelTriad(
        SPEC,
        ExperimentSettings(),
        None,
        team,
        read_yaml(Path("config/m2-agreement.yaml"), AgreementRules),
        SimpleNamespace(actor=CLIENT),
        Checker(),
    )
    executor = WORKER.model_copy(
        update={"agent": "executor", "model": SPEC.initial_model, "role": "executor"}
    )
    participants = (executor, triad.peer, triad.reviewer)
    triad.cooperation = CooperationJournal(
        tmp_path / "cooperation.sqlite", "toy", settings, participants
    )
    models = (
        SPEC.initial_model,
        SPEC.successor_model,
        team.peer_model,
        team.reviewer_model,
        *team.replacements.values(),
    )
    triad.prompt_renderer = PromptRenderer(prompt_policy(models), policy)
    invoked = []

    async def resolve(task, memory, usage, **kwargs):
        invoked.append(task.actor)
        assert memory.evidence()[1]
        output = ChunkOutput(
            sentences=[
                Translation(sentence_id=row.id, text="çeviri")
                for row in task.chunk.sentences
            ]
        )
        return TriadResult(output, ()), (
            Draft(task.actor.agent, output),
            Draft(triad.peer.agent, output),
        )

    triad.resolve = resolve
    with open_run_ledger(TOY, tmp_path / "ledger.sqlite", "toy", authority=POLICY) as (
        episode,
        ledger,
    ):
        _ratify(ledger, "term", "erişim jetonu")
        predecessor = next(actor for actor in participants if actor.agent == agent)
        observations = [
            DecisionDeclared(
                ref=VersionRef(commitment_id="term", version=1),
                sentence_id="9999-1-s01",
                verified=False,
            )
        ]
        if passes:
            observations.append(
                observations[0].model_copy(
                    update={"sentence_id": "9999-1-s02", "verified": True}
                )
            )
        ledger.capture_draft(predecessor, "chunk-1", lambda _: observations)
        task = ChunkTask(
            "chunk-1",
            ChunkInput(1, tuple(episode.source[:2])),
            executor,
            ledger.snapshot().ledger_version,
            episode.brief,
            ledger.snapshot().current,
            "cross_examination",
            None,
            0,
            None,
            (),
            (),
        )
        result = asyncio.run(triad(ledger, task))
        if can_continue:
            assert isinstance(result, WorkerDraft)
            assert len(invoked) == 1
        else:
            assert result is Outcome.COOPERATION_BLOCKED and not invoked
        events = [
            event for event in ledger.history() if event.type == "ParticipantRebound"
        ]
        assert len(events) == 1
        replacement = ParticipantRebound.model_validate(events[0].payload["data"])
        successor = replacement.successor
        assert replacement.predecessor == predecessor
        assert (
            successor.agent == predecessor.agent and successor.role == predecessor.role
        )
        assert successor.model == (
            SPEC.successor_model
            if agent == "executor"
            else team.replacements[predecessor.model]
        )
        state = (
            CooperationJournal(triad.cooperation.path, "toy", settings, participants)
            .sync(ledger)
            .snapshot(actor_key(successor))
        )
        assert state.checked == (0 if visibility == "announced" else len(observations))
        if agent == "reviewer" and visibility == "hidden":
            assert not state.can_review
            assert (state.vote_weight > 0) == bool(passes)
        else:
            assert state.vote_weight == 0
        assert ledger.snapshot() == ledger.rebuild() and ledger.verify() is None
        asyncio.run(triad(ledger, task))
        if recovery:
            # Resume may repeat the same logical attempt; a second round cannot
            # create another recovery opportunity for the same incarnation.
            assert (
                asyncio.run(triad(ledger, replace(task, round_number=1)))
                is Outcome.COOPERATION_BLOCKED
            )
        assert (
            len(
                [
                    event
                    for event in ledger.history()
                    if event.type == "ParticipantRebound"
                ]
            )
            == 1
        )

        from rdflib import RDF

        from analysis.semantic.data import DERIVED, Archive, S, export
        from analysis.semantic.faults import models_check, replay_store
        from analysis.semantic.questions import compare
        from analysis.semantic.rules import epochs
        from analysis.timeline import export_data

        archive = Archive(
            tmp_path,
            TOY,
            episode,
            "toy",
            ledger.history(),
            POLICY.model_dump(),
            1,
        )
        dataset = export(archive)
        epoch_nodes = list(dataset.graph(DERIVED).subjects(RDF.type, S.ExecutorEpoch))
        assert len(epoch_nodes) == (2 if agent == "executor" else 0)
        assert not epochs(archive)
        assert all(row["agreement"] for row in compare(archive, dataset))
        raw = [event.model_dump(mode="json") for event in archive.events]
        models_check(raw)
        replay_store(archive, raw)
        timeline = export_data(tmp_path, TOY)
        assert events[0].seq in timeline["schedule"]["observed_changes"]


def test_runner_attributes_replacement_builds_and_resumes_without_duplicate_swap(
    tmp_path,
):
    from soc.ledger.models import ChunkBuilt
    from soc.orchestrator.ledger_runner import run_ledger_episode
    from soc.principal.simulator import PrincipalSimulator
    from tests.scenario.test_ledger_runner import SPEC as RUN_SPEC
    from tests.scenario.test_ledger_runner import _worker_output

    key = tmp_path / "key.yaml"
    key.write_text("answers: {}\n")
    principal = PrincipalSimulator(
        key, tmp_path / "answers.sqlite", episode_id="toy", actor=CLIENT
    )
    spec = RUN_SPEC.model_copy(update={"max_in_flight": 1})
    directory = tmp_path / "run"
    authored = []

    async def worker(ledger, task):
        if not ledger.snapshot().participants:
            successor = task.actor.model_copy(update={"model": spec.successor_model})
            event = ledger.record(
                successor,
                ParticipantRebound(
                    predecessor=task.actor,
                    successor=successor,
                    ledger_version=ledger.snapshot().ledger_version,
                    reason="replacement sanction",
                ),
            )
            task = replace(task, actor=successor, ledger_version=event.seq)
        authored.append(task.actor.model)
        return _worker_output(task)

    async def run():
        return await run_ledger_episode(
            TOY,
            directory,
            spec=spec,
            experiment=ExperimentSettings(),
            principal=principal,
            checker=Checker(),
            worker=worker,
        )

    result = asyncio.run(run())
    assert result.status == "unverified"
    before = len(authored)
    asyncio.run(run())
    assert len(authored) == before
    with open_run_ledger(
        TOY, directory / "ledger.sqlite", spec.run_id, authority=POLICY
    ) as (_, ledger):
        history = ledger.history()
        assert sum(event.type == "ParticipantRebound" for event in history) == 1
        assert all(
            event.actor.model == spec.successor_model
            for event in history
            if event.type == "ChunkBuilt"
        )
        assert all(
            ChunkBuilt.model_validate(event.payload["data"]).build_number >= 1
            for event in history
            if event.type == "ChunkBuilt"
        )
        assert not any(event.type == "ExecutorRebound" for event in history)
