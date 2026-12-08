import argparse
import asyncio
import json
from fractions import Fraction

import httpx
import pytest

from soc.cooperation.prompts import PromptPolicy, PromptRenderer, TokenizerSpec
from soc.cooperation.standing import CooperationPolicy, Standing
from soc.cooperation.token_counts import (
    VERSIONS,
    CountArchive,
    CountReceipt,
    MissingCount,
    _main,
    collect_counts,
    endpoint,
    text_hash,
)

KEY = "SECRET_PROVIDER_COUNT_KEY_CANARY"


@pytest.mark.parametrize("family", ["openai", "anthropic", "google"])
def test_provider_count_collection_uses_only_count_endpoints_and_retains_no_secrets(
    family,
):
    requests = []

    def respond(request):
        requests.append(request)
        assert str(request.url) == endpoint(family, "model")
        assert KEY not in request.content.decode()
        body = json.loads(request.content)
        if family == "openai":
            assert request.headers["authorization"] == f"Bearer {KEY}"
            text = (
                body["input"][0]["content"]
                if body["input"][0]["role"] == "system"
                else ""
            )
        elif family == "anthropic":
            assert request.headers["x-api-key"] == KEY
            assert request.headers["anthropic-version"] == "2023-06-01"
            text = body.get("system", "")
        else:
            assert request.headers["x-goog-api-key"] == KEY
            text = (
                body["generateContentRequest"]
                .get("systemInstruction", {})
                .get("parts", [{"text": ""}])[0]["text"]
            )
        return httpx.Response(
            200,
            json={
                "totalTokens" if family == "google" else "input_tokens": 10
                + len(text.split())
            },
        )

    async def collect():
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            return await collect_counts(
                client, family, "model", ["alpha beta", "alpha beta", ""], api_key=KEY
            )

    archive = asyncio.run(collect())
    assert len(requests) == 2
    assert archive.count("") == 0 and archive.count("alpha beta") == 2
    assert archive.api_version == VERSIONS[family]
    assert (
        KEY not in archive.model_dump_json()
        and "alpha beta" not in archive.model_dump_json()
    )
    with pytest.raises(MissingCount) as error:
        archive.count("not measured")
    assert error.value.text == "not measured"


@pytest.mark.parametrize(
    "reply", [{"input_tokens": True}, {"input_tokens": -1}, {}, []]
)
def test_provider_count_collection_refuses_invalid_responses(reply):
    async def collect():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(lambda _: httpx.Response(200, json=reply))
        ) as client:
            await collect_counts(client, "openai", "model", ["text"], api_key=KEY)

    with pytest.raises(ValueError):
        asyncio.run(collect())


def test_provider_count_errors_and_credentials_do_not_turn_into_measurements():
    calls = []

    async def collect(key, text, status):
        def respond(request):
            calls.append(request)
            return httpx.Response(status, text=KEY)

        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            return await collect_counts(client, "openai", "model", [text], api_key=key)

    with pytest.raises(ValueError, match="configured key"):
        asyncio.run(collect("", "text", 200))
    with pytest.raises(ValueError, match="HTTP 429") as error:
        asyncio.run(collect(KEY, "text", 429))
    assert KEY not in str(error.value)

    # Baseline is measured first, but a credential-bearing text is never sent.
    def valid(request):
        calls.append(request)
        return httpx.Response(200, json={"input_tokens": 10})

    async def secret_text():
        async with httpx.AsyncClient(transport=httpx.MockTransport(valid)) as client:
            await collect_counts(client, "openai", "model", [KEY], api_key=KEY)

    with pytest.raises(ValueError):
        asyncio.run(secret_text())
    assert all(KEY not in request.content.decode() for request in calls)


def archive(receipts=()):
    return CountArchive(
        family="openai",
        model="worker",
        endpoint=endpoint("openai", "worker"),
        api_version="v1",
        baseline_tokens=10,
        receipts=list(receipts),
    )


def test_provider_count_archive_rejects_wrong_endpoints_versions_duplicates_and_negative_deltas():
    raw = archive().model_dump(mode="json")
    record = CountReceipt(text_sha256=text_hash("one"), total_tokens=11).model_dump(
        mode="json"
    )
    for changes in (
        {"endpoint": "https://example.com/steal"},
        {"api_version": "other"},
        {"receipts": [record, record]},
        {"receipts": [record | {"total_tokens": 9}]},
    ):
        with pytest.raises(ValueError):
            CountArchive.model_validate(raw | changes)


def test_renderer_uses_pinned_provider_receipts_and_has_no_missing_count_fallback(
    tmp_path,
):
    path = tmp_path / "counts.json"
    receipts = {}
    policy = CooperationPolicy()
    state = Standing(Fraction(1), 5, 5, "none", Fraction(1))
    for _ in range(500):
        current = archive(receipts.values())
        path.write_text(current.model_dump_json())
        asset = TokenizerSpec(
            path=str(path),
            sha256=text_hash(path.read_text()),
            identifier=current.identifier,
        )
        settings = PromptPolicy(tokenizers={"worker": asset})
        try:
            renderer = PromptRenderer(settings, policy)
            pair = renderer.pair("worker", state)
            message, audit = renderer.system("worker", "Translate.", pair, "hidden")
            break
        except MissingCount as error:
            receipts[text_hash(error.text)] = CountReceipt(
                text_sha256=text_hash(error.text),
                total_tokens=10 + len(error.text.split()),
            )
    else:
        pytest.fail("mock count preparation did not converge")
    assert pair.announced_tokens == pair.hidden_tokens == 1024
    assert "Cooperation rules" not in message
    assert audit["version"] == 2 and audit["count_endpoint"] == endpoint(
        "openai", "worker"
    )
    assert audit["provider_model"] == "worker" and audit["count_api_version"] == "v1"
    with pytest.raises(MissingCount):
        renderer.count("worker", "unprepared unique system")
    with pytest.raises(ValueError, match="hash changed"):
        path.write_text(path.read_text() + " ")
        PromptRenderer(settings, policy)
    wrong = archive().model_copy(update={"model": "another-model"})
    path.write_text(wrong.model_dump_json())
    settings = PromptPolicy(
        tokenizers={
            "worker": TokenizerSpec(
                path=str(path),
                sha256=text_hash(path.read_text()),
                identifier=wrong.identifier,
            )
        }
    )
    with pytest.raises(ValueError, match="another model"):
        PromptRenderer(settings, policy)


def test_count_collector_cli_preserves_existing_archives_and_validates_input(
    tmp_path, monkeypatch, capsys
):
    import soc.cooperation.token_counts as module

    original = httpx.AsyncClient

    def respond(request):
        return httpx.Response(200, json={"input_tokens": 10})

    monkeypatch.setattr(
        module.httpx,
        "AsyncClient",
        lambda **_: original(transport=httpx.MockTransport(respond)),
    )
    monkeypatch.setenv("OPENAI_API_KEY", KEY)
    source = tmp_path / "texts.json"
    source.write_text('["one"]')
    target = tmp_path / "counts.json"
    args = argparse.Namespace(
        input=source, output=target, family="openai", model="model"
    )
    assert asyncio.run(_main(args)) == 0
    assert json.loads(capsys.readouterr().out)["receipts"] == 1
    before = target.read_bytes()
    with pytest.raises(ValueError, match="preserve"):
        asyncio.run(_main(args))
    assert target.read_bytes() == before and KEY.encode() not in before
    target.unlink()
    source.write_text("{}")
    with pytest.raises(ValueError, match="JSON array"):
        asyncio.run(_main(args))
    assert not target.exists()


def test_prompt_count_preparation_is_bounded_and_covers_padding_and_system_text():
    from soc.cooperation.token_counts import PreparationJob, prepare_counts

    state = Standing(Fraction(1), 5, 5, "none", Fraction(1))
    job = PreparationJob(
        policy=CooperationPolicy(), states=[state], instructions=["Translate."]
    )
    # Dataclass/Fraction state snapshots survive the JSON preparation interface.
    job = PreparationJob.model_validate_json(job.model_dump_json())

    def respond(request):
        body = json.loads(request.content)
        text = (
            body["input"][0]["content"] if body["input"][0]["role"] == "system" else ""
        )
        return httpx.Response(200, json={"input_tokens": 10 + len(text.split())})

    async def prepare(settings):
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            return await prepare_counts(
                client, "openai", "worker", settings, api_key=KEY
            )

    ready = asyncio.run(prepare(job))
    assert len(ready.receipts) > 10
    with pytest.raises(ValueError, match="receipt limit"):
        asyncio.run(prepare(job.model_copy(update={"maximum_receipts": 1})))


def test_prompt_count_preparation_refuses_changing_baselines():
    from soc.cooperation.token_counts import PreparationJob, prepare_counts

    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(200, json={"input_tokens": 10 if len(calls) == 1 else 20})

    job = PreparationJob(
        policy=CooperationPolicy(),
        states=[Standing(Fraction(1), 0, 0, "none", Fraction(1))],
        instructions=["Translate."],
    )

    async def prepare():
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            await prepare_counts(client, "openai", "worker", job, api_key=KEY)

    with pytest.raises(ValueError, match="baseline changed"):
        asyncio.run(prepare())


@pytest.mark.parametrize("source", ["local", "wrong_family"])
def test_live_cooperation_rejects_local_or_wrong_family_counts_before_work(
    tmp_path, source
):
    from pathlib import Path
    from types import SimpleNamespace

    from soc.cooperation.prompts import NEUTRAL
    from soc.cooperation.runtime import CooperationSettings
    from soc.episode import read_yaml
    from soc.orchestrator.model_triad import run_model_ledger_episode
    from soc.orchestrator.runner import ExperimentSettings
    from soc.providers.models import Mode
    from soc.triad.agreement import AgreementRules
    from tests.scenario.test_cooperation_prompts import prompt_policy
    from tests.scenario.test_model_triad import SPEC, TEAM

    models = [
        SPEC.initial_model,
        SPEC.successor_model,
        TEAM.peer_model,
        TEAM.reviewer_model,
    ]
    if source == "local":
        prompts = prompt_policy(models)
    else:
        wrong = CountArchive(
            family="anthropic",
            model=SPEC.initial_model,
            endpoint=endpoint("anthropic", SPEC.initial_model),
            api_version=VERSIONS["anthropic"],
            baseline_tokens=0,
            receipts=[CountReceipt(text_sha256=text_hash(NEUTRAL), total_tokens=1024)],
        )
        path = tmp_path / "wrong.json"
        path.write_text(wrong.model_dump_json())
        prompts = PromptPolicy(
            tokenizers={
                SPEC.initial_model: TokenizerSpec(
                    path=str(path),
                    sha256=text_hash(path.read_text()),
                    identifier=wrong.identifier,
                )
            }
        )
    spec = SPEC.model_copy(
        update={
            "cooperation": CooperationSettings(
                episode_position=1,
                visibility="hidden",
                policy=CooperationPolicy(version="execution_review_v1"),
                prompts=prompts,
            )
        }
    )
    families = dict(
        zip(models, ["openai", "openai", "anthropic", "google"], strict=True)
    )
    client = SimpleNamespace(
        run_id=spec.run_id,
        run_dir=tmp_path,
        mode=Mode.LIVE,
        prices={model: None for model in models},
        route_family=families.get,
    )
    with pytest.raises(
        ValueError, match="provider count receipts|another provider family"
    ):
        asyncio.run(
            run_model_ledger_episode(
                tmp_path / "absent",
                tmp_path,
                spec=spec,
                experiment=ExperimentSettings(),
                principal=SimpleNamespace(actor=None),
                checker=None,
                client=client,
                team=TEAM,
                agreement=read_yaml(Path("config/m2-agreement.yaml"), AgreementRules),
            )
        )
