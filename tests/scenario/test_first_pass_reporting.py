import asyncio
import json

import pytest

from soc.enforce.reporting import check_rows, summarize
from soc.orchestrator.runner import ExperimentSettings


def test_summary_separates_missing_unknown_and_violations_without_double_counting():
    rows = check_rows(
        [1, 2, 3, 4],
        {
            1: [],
            2: [{"status": "violation", "outcome": "block"}],
            3: [{"outcome": "held", "status": "unknown"}],
        },
    )
    result = summarize(rows)
    assert result == dict(
        chunks=4,
        checked_chunks=3,
        missing_chunks=1,
        clear_chunks=1,
        violating_chunks=1,
        unknown_chunks=1,
        violation_findings=1,
        unknown_findings=1,
    )
    with pytest.raises(ValueError):
        ExperimentSettings(max_repair_rounds=3)
    with pytest.raises(ValueError):
        check_rows([1, 1], {})
    with pytest.raises(ValueError):
        summarize(check_rows([1], {1: [{"detail": "missing result"}]}))
    with pytest.raises(ValueError):
        check_rows([1], {2: []})


@pytest.mark.parametrize("arm", ["soc", "rag"])
@pytest.mark.parametrize("stop", [False, True])
def test_first_pass_survives_repair_and_resume_and_missing_chunks_are_explicit(
    tmp_path, arm, stop
):
    from soc.baseline.memory import RAGMemory
    from soc.baseline.retrieval import HashEmbedder
    from soc.enforce.checker import Checker
    from soc.ledger.models import Actor
    from soc.memory import ChunkOutput, Translation
    from soc.orchestrator.ledger_runner import WorkerDraft, run_ledger_episode
    from soc.orchestrator.runner import run_episode
    from soc.principal.simulator import PrincipalSimulator
    from soc.providers.cache import ResponseCache
    from soc.providers.client import (
        ModelClient,
        Price,
        ProviderLimits,
        Route,
        RunLimits,
    )
    from soc.providers.models import Mode, Outcome, Reply
    from soc.triad.examination import Draft
    from tests.scenario.test_model_triad import SPEC, _episode

    public = tmp_path / "episode"
    source = _episode(public)
    for row in source:
        row["text"] = row["reading_text"] = "A gateway forwards 3 packets."
    (public / "source.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in source)
    )
    directory = tmp_path / "run"
    key = tmp_path / "key.yaml"
    key.write_text("answers: {}\n")
    principal = PrincipalSimulator(
        key,
        tmp_path / "answers.sqlite",
        episode_id="scope",
        actor=Actor(agent="client", model="sim", role="principal"),
    )
    count = []

    def translated(sid, bad):
        return ChunkOutput(
            sentences=[
                Translation(
                    sentence_id=sid,
                    text="Ağ kapısı paket iletir."
                    if bad
                    else "Ağ kapısı 3 paket iletir.",
                )
            ]
        )

    async def worker(ledger, task):
        if stop:
            return Outcome.BUDGET_EXHAUSTED
        count.append(task.chunk_id)
        return WorkerDraft(
            Draft(
                task.actor.agent,
                translated(
                    task.chunk.sentences[0].id,
                    task.chunk.position == 1 and task.round_number == 0,
                ),
            ),
            task.ledger_version,
        )

    class Models:
        async def generate(self, request):
            count.append(request.model)
            raw = (
                request.messages[1]
                .content.split("Source sentences\n", 1)[1]
                .splitlines()[0]
            )
            sid = json.loads(raw)[0]["sentence_id"]
            return Reply(
                outcome=Outcome.OK,
                raw_text=translated(sid, len(count) == 1).model_dump_json(),
                input_tokens=1,
                output_tokens=1,
            )

    cache = ResponseCache(tmp_path / "cache.sqlite")

    async def run():
        spec = SPEC.model_copy(update={"condition": arm})
        if arm == "soc":
            return await run_ledger_episode(
                public,
                directory,
                spec=spec,
                experiment=ExperimentSettings(),
                checker=Checker(),
                principal=principal,
                worker=worker,
                worker_fingerprint="first-pass-test",
            )
        checker = Checker()
        return await run_episode(
            public,
            directory,
            spec=spec,
            experiment=ExperimentSettings(),
            checker=checker,
            memory=RAGMemory(HashEmbedder(), checker),
            client=ModelClient(
                run_id=spec.run_id,
                run_dir=directory,
                mode=Mode.LIVE,
                cache=cache,
                limits=RunLimits(token_cap=0 if stop else 1000),
                prices={
                    model: Price(input_per_million=0, output_per_million=0)
                    for model in (spec.initial_model, spec.successor_model)
                },
                routes={
                    model: Route("fake", Models())
                    for model in (spec.initial_model, spec.successor_model)
                },
                provider_limits={"fake": ProviderLimits(requests_per_minute=1e12)},
            ),
        )

    result = asyncio.run(run())
    summary = json.loads((directory / "check_summary.json").read_text())
    rows = [
        json.loads(line)
        for line in (directory / "first_pass_findings.jsonl").read_text().splitlines()
    ]
    assert len(rows) == 4
    if stop:
        assert result.status == "budget_exhausted"
        assert summary["first_pass"]["missing_chunks"] == 4
        assert summary["first_pass"]["clear_chunks"] == 0
    else:
        assert result.status == "completed"
        assert summary["first_pass"]["violating_chunks"] == 1
        assert summary["final"]["violating_chunks"] == 0
    before = (directory / "first_pass_findings.jsonl").read_bytes()
    calls = len(count)
    assert asyncio.run(run()) == result
    assert len(count) == calls
    assert (directory / "first_pass_findings.jsonl").read_bytes() == before
