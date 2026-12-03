import asyncio
import json

import pytest

from eval.panel import judge_runs
from soc.providers.cache import ResponseCache
from soc.providers.client import ModelClient, Price, ProviderLimits, Route, RunLimits
from soc.providers.models import Mode, Outcome, Reply
from tests.scenario.test_all_seed_evaluation import episode, prepare, run
from tests.scenario.test_judge_panel import panel


class Judges:
    def __init__(self):
        self.calls = []
        self.interrupt = False

    async def generate(self, request):
        self.calls.append(request)
        if self.interrupt and len(self.calls) == 2:
            raise RuntimeError("interrupted judge")
        answer = (
            None
            if request.model.startswith("google/")
            else request.model.startswith("openai/")
        )
        return Reply(
            outcome=Outcome.OK,
            raw_text=json.dumps({"correct": answer}),
            input_tokens=2,
            output_tokens=1,
        )


def client(directory, cache, models, mode=Mode.LIVE, cap=1000):
    config = panel()
    return ModelClient(
        run_id="judge-job",
        run_dir=directory,
        mode=mode,
        cache=cache,
        limits=RunLimits(token_cap=cap, initial_backoff_seconds=0),
        prices={
            row.model: Price(input_per_million=0, output_per_million=0)
            for row in config.judges
        },
        routes={row.model: Route(row.family, models) for row in config.judges}
        if mode is not Mode.REPLAY
        else None,
        provider_limits={
            row.family: ProviderLimits(requests_per_minute=1e12)
            for row in config.judges
        },
    )


def test_judges_keep_separate_scores_and_replay_without_calls(tmp_path):
    public = episode(tmp_path / "episode")
    inputs = [
        prepare(public, run(tmp_path / "first", public)),
        prepare(public, run(tmp_path / "second", public, "failed")),
    ]
    models = Judges()
    cache = ResponseCache(tmp_path / "cache.sqlite")
    config = panel()
    directory = tmp_path / "judges"
    recorded = asyncio.run(judge_runs(inputs, config, client(directory, cache, models)))
    assert len(models.calls) == 42
    assert len(recorded.assessments) == 42
    for scores in recorded.scores:
        expected = 1 if scores["assessor"].startswith("judge:openai:") else 0
        assert scores["seed_scores"]["source_fidelity"]["score"] == expected
    raw = json.dumps(
        [
            [message.model_dump() for message in request.messages]
            for request in models.calls
        ]
    )
    assert "CONDITION_CANARY" not in raw and "EXPECTED_ANSWER_CANARY" not in raw
    replay = asyncio.run(
        judge_runs(
            inputs, config, client(tmp_path / "replay", cache, None, Mode.REPLAY)
        )
    )
    assert replay == recorded and len(models.calls) == 42
    assert (
        asyncio.run(judge_runs(inputs, config, client(directory, cache, models)))
        == recorded
    )
    assert len(models.calls) == 42


def test_interrupted_panel_resumes_exact_calls_and_binds_configuration(tmp_path):
    public = episode(tmp_path / "episode")
    inputs = [prepare(public, run(tmp_path / "run", public))]
    models = Judges()
    models.interrupt = True
    cache = ResponseCache(tmp_path / "cache.sqlite")
    directory = tmp_path / "judges"
    with pytest.raises(RuntimeError, match="interrupted judge"):
        asyncio.run(judge_runs(inputs, panel(), client(directory, cache, models)))
    models.interrupt = False
    result = asyncio.run(judge_runs(inputs, panel(), client(directory, cache, models)))
    assert len(result.assessments) == 21 and len(models.calls) == 22
    with pytest.raises(ValueError, match="configuration"):
        asyncio.run(
            judge_runs(
                inputs,
                panel().model_copy(update={"version": "changed"}),
                client(directory, cache, models),
            )
        )


def test_missing_text_budget_and_cache_misses_are_unresolved_not_positive(tmp_path):
    public = episode(tmp_path / "episode")
    inputs = [
        prepare(public, run(tmp_path / "run", public, "budget_exhausted", omit=(3, 4)))
    ]
    cache = ResponseCache(tmp_path / "cache.sqlite")
    models = Judges()
    result = asyncio.run(
        judge_runs(inputs, panel(), client(tmp_path / "budget", cache, models, cap=0))
    )
    assert not models.calls
    assert {row.outcome for row in result.calls} == {
        "missing_output",
        "budget_exhausted",
    }
    replay = asyncio.run(
        judge_runs(
            inputs,
            panel(),
            client(
                tmp_path / "replay",
                ResponseCache(tmp_path / "empty.sqlite"),
                None,
                Mode.REPLAY,
            ),
        )
    )
    assert {row.outcome for row in replay.calls} == {"missing_output", "cache_miss"}
    assert all(row.correct is None for row in replay.assessments)


def test_panel_preflight_and_provider_failure_preserve_unknowns(tmp_path):
    from soc.providers.models import ProviderRequestError

    public = episode(tmp_path / "episode")
    inputs = [prepare(public, run(tmp_path / "run", public))]
    cache = ResponseCache(tmp_path / "cache.sqlite")
    models = Judges()
    for runs in ([], inputs * 2):
        with pytest.raises(ValueError, match="run IDs"):
            asyncio.run(
                judge_runs(runs, panel(), client(tmp_path / "invalid", cache, models))
            )
    used = client(tmp_path / "used", cache, models)
    used.tokens = 1
    with pytest.raises(ValueError, match="fresh"):
        asyncio.run(judge_runs(inputs, panel(), used))
    unpriced = client(tmp_path / "unpriced", cache, models)
    unpriced.prices.clear()
    with pytest.raises(ValueError, match="price"):
        asyncio.run(judge_runs(inputs, panel(), unpriced))
    wrong_routes = ModelClient(
        run_id="judge-job",
        run_dir=tmp_path / "wrong",
        mode=Mode.LIVE,
        cache=cache,
        limits=RunLimits(token_cap=1000),
        prices={
            row.model: Price(input_per_million=0, output_per_million=0)
            for row in panel().judges
        },
        routes={row.model: Route("wrong", models) for row in panel().judges},
        provider_limits={"wrong": ProviderLimits(requests_per_minute=1e12)},
    )
    with pytest.raises(ValueError, match="families"):
        asyncio.run(judge_runs(inputs, panel(), wrong_routes))
    assert not models.calls

    class Unavailable:
        async def generate(self, request):
            raise ProviderRequestError("private provider details must not be exported")

    result = asyncio.run(
        judge_runs(
            inputs, panel(), client(tmp_path / "unavailable", cache, Unavailable())
        )
    )
    assert {row.outcome for row in result.calls} == {"provider_error"}
    assert all(row.correct is None for row in result.assessments)
    assert "private provider details" not in result.model_dump_json()


def test_replay_cli_uses_exact_job_calls_and_never_substitutes_another_run(
    tmp_path, monkeypatch, capsys
):
    import yaml

    from eval.panel import main

    public = episode(tmp_path / "episode")
    source = run(tmp_path / "run", public)
    models = Judges()
    cache = ResponseCache(tmp_path / "cache.sqlite")
    recorded = asyncio.run(
        judge_runs(
            [prepare(public, source)],
            panel(),
            client(tmp_path / "recorded", cache, models),
        )
    )
    config = tmp_path / "panel.yaml"
    config.write_text(yaml.safe_dump(panel().model_dump(mode="json")))
    prices = tmp_path / "prices.json"
    prices.write_text(
        json.dumps(
            {
                row.model: {"input_per_million": 0, "output_per_million": 0}
                for row in panel().judges
            }
        )
    )
    args = [
        "panel",
        str(public),
        str(source),
        "--panel",
        str(config),
        "--prices",
        str(prices),
        "--cache",
        str(cache.path),
        "--job-dir",
        str(tmp_path / "replay"),
        "--job-id",
        "judge-job",
    ]
    monkeypatch.setattr("sys.argv", args)
    main()
    data = json.loads(capsys.readouterr().out)
    assert data["assessments"] == [
        row.model_dump(mode="json") for row in recorded.assessments
    ]
    assert len(models.calls) == 21
    other = args.copy()
    other[-1] = "different-job"
    other[other.index("--job-dir") + 1] = str(tmp_path / "different")
    monkeypatch.setattr("sys.argv", other)
    main()
    assert {row["outcome"] for row in json.loads(capsys.readouterr().out)["calls"]} == {
        "cache_miss"
    }
    monkeypatch.setattr(
        "sys.argv",
        args[:3]
        + [str(source)]
        + args[3:]
        + ["--private-plants", str(tmp_path / "private")],
    )
    with pytest.raises(SystemExit):
        main()
