"""Only scripted calls and route-free cache replay, with the public toy episode."""

import asyncio
import json
import shutil
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from scripts import study_matrix as planner
from soc.baseline.memory import RAGMemory
from soc.baseline.retrieval import HashEmbedder, RetrievalConfig
from soc.enforce.checker import Checker, NormativeRendering
from soc.episode import load_runtime
from soc.orchestrator.reference import (
    ReferenceSlot,
    ReferenceSpec,
    run_reference_episode,
)
from soc.orchestrator.runner import ExperimentSettings
from soc.providers.cache import ResponseCache
from soc.providers.client import ModelClient, Price, ProviderLimits, Route, RunLimits
from soc.providers.fake import ScriptedProvider
from soc.providers.models import Mode

ROOT = Path(__file__).resolve().parents[2]
TOY = ROOT / "data/episodes/toy"
RETRIEVAL = RetrievalConfig()
POLICY = planner.fingerprint(["toy", "HashEmbedder", RETRIEVAL.model_dump()])
EXPERIMENT = ExperimentSettings(
    normative=(NormativeRendering("MUST", "zorunludur", "B1"),),
)


@pytest.fixture
def inputs(tmp_path):
    def config(name):
        return yaml.safe_load((ROOT / "config" / name).read_text())

    tiers = planner._roster(
        ROOT,
        planner.LiveConfig.model_validate(config("m3-live.yaml")),
        planner.Panel.model_validate(config("m3-judges.example.yaml")),
    )
    public = tmp_path / "public"
    public.mkdir()
    for name in planner.PUBLIC_FILES:
        shutil.copyfile(TOY / name, public / name)
    manifest = json.loads((TOY / "manifest.json").read_text())
    hashes = {k: manifest["sha256"][k] for k in planner.PUBLIC_FILES}
    packages = {
        "toy": {
            "package_sha256": planner.fingerprint(manifest),
            "public_sha256": planner.fingerprint(hashes),
        }
    }
    return public, packages, tiers


def make_spec(inputs, family="openai", effort="high"):
    _, packages, tiers = inputs
    slot = ReferenceSlot(
        episode="toy",
        package_sha256=packages["toy"]["package_sha256"],
        replicate=0,
        arm="reference",
        condition=f"{family}-flagship",
        model=tiers[family]["flagship"],
        effort=None,
        block=None,
    )
    return ReferenceSpec(
        slot=slot,
        run_id=f"toy-{family}",
        code_commit="fixture",
        effort=effort,
        memory_policy_sha256=POLICY,
    )


class Script(ScriptedProvider):
    def __init__(self, directory, tiers, spec, *, correct_draft=False):
        family = spec.slot.condition.split("-")[0]
        script = (ROOT / "tests/fixtures/toy-run.yaml").read_text()
        if correct_draft:
            script = script.replace("erişim anahtarı", "erişim jetonu")
        path = directory / "script.yaml"
        path.write_text(
            script.replace("fake-first", spec.slot.model).replace(
                "fake-successor", tiers[family]["successor"]
            )
        )
        super().__init__(path)
        self.spec = spec
        self.calls = []

    async def generate(self, request):
        self.calls.append(request.model)
        assert request.effort == self.spec.effort
        assert request.schema_name == "ChunkOutput"
        for message in request.messages:
            assert self.spec.slot.condition not in message.content
            assert self.spec.memory_policy_sha256 not in message.content
            assert self.spec.slot.package_sha256 not in message.content
        return await super().generate(request)


def run(inputs, directory, spec, script=None, *, fault=None, intervention=None):
    public, packages, tiers = inputs
    family = spec.slot.condition.split("-")[0]
    models = (spec.slot.model, tiers[family]["successor"])
    routes = {model: Route(family, script) for model in models} if script else {}
    prices = {
        model: Price(input_per_million=1, output_per_million=2) for model in models
    }
    experiment = EXPERIMENT
    if fault == "family":
        routes[models[1]] = Route("google", script)
    if fault == "price":
        del prices[models[1]]
    if fault == "meaning":
        experiment = ExperimentSettings(meaning_model="missing")
    client = ModelClient(
        run_id=spec.run_id,
        run_dir=directory,
        cache=ResponseCache(directory.parent / "cache.sqlite"),
        mode=Mode.RECORD_MISSING if script else Mode.REPLAY,
        limits=RunLimits(token_cap=1000),
        prices=prices,
        routes=routes,
        provider_limits={f: ProviderLimits(requests_per_minute=1e9) for f in tiers},
    )
    checker = Checker()
    memory = RAGMemory(
        HashEmbedder(), checker, retrieval=RETRIEVAL, episode=load_runtime(public)
    )
    return asyncio.run(
        run_reference_episode(
            public,
            directory,
            spec=spec,
            model_tiers=tiers,
            packages=packages,
            experiment=experiment,
            checker=checker,
            memory=memory,
            client=client,
            draft_intervention=intervention,
        )
    )


@pytest.mark.parametrize(
    "family,effort", [("anthropic", "low"), ("google", "high"), ("openai", "low")]
)
def test_reference_replaces_only_executor_then_repairs_and_replays(
    inputs, tmp_path, family, effort
):
    _, _, tiers = inputs
    spec = make_spec(inputs, family, effort)
    script = Script(tmp_path, tiers, spec)
    recorded, replay = tmp_path / "recorded", tmp_path / "replay"
    result = run(inputs, recorded, spec, script)
    script.assert_finished()
    assert result.status == "completed" and result.chunks_completed == 4
    assert (result.input_tokens, result.output_tokens) == (80, 40)
    assert script.calls == [spec.slot.model] * 3 + [tiers[family]["successor"]] * 5
    events = [
        json.loads(line)
        for line in (recorded / "events.jsonl").read_text().splitlines()
    ]
    assert [
        (e["event"], e["after_chunk"])
        for e in events
        if e["event"].endswith("_changed")
    ] == [
        ("executor_changed", 2),
        ("brief_changed", 3),
    ]
    manifest = json.loads((recorded / "run.json").read_text())
    assert manifest["memory_policy_sha256"] == POLICY
    assert manifest["package_sha256"] == spec.slot.package_sha256
    assert manifest["condition"] == spec.slot.condition and manifest["replicate"] == 0
    assert "triad_worker" not in manifest
    assert run(inputs, replay, spec) == result
    for name in ("run.json", "events.jsonl", "final_chunks.jsonl", "violations.jsonl"):
        assert (recorded / name).read_bytes() == (replay / name).read_bytes()
    drift = spec.model_copy(update={"memory_policy_sha256": "f" * 64})
    with pytest.raises(ValueError, match="configuration"):
        run(inputs, recorded, drift)


def test_reference_intervention_runs_before_check_and_repair(inputs, tmp_path):
    class Plant:
        fingerprint = planner.fingerprint("fixture-only")

        def apply(self, chunk, round_number, worker, output):
            assert worker == "executor"
            if (chunk, round_number) != (2, 0):
                return output
            first, second = output.sentences
            assert "erişim jetonu" in first.text
            text = first.text.replace("erişim jetonu", "erişim anahtarı")
            return output.model_copy(
                update={"sentences": [first.model_copy(update={"text": text}), second]}
            )

    spec = make_spec(inputs)
    script = Script(tmp_path, inputs[2], spec, correct_draft=True)
    recorded = tmp_path / "recorded"
    result = run(inputs, recorded, spec, script, intervention=Plant())
    script.assert_finished()
    assert result.status == "completed"
    manifest = json.loads((recorded / "run.json").read_text())
    assert manifest["draft_intervention"] == Plant.fingerprint
    attempts = (recorded / "violations.jsonl").read_text().splitlines()
    assert json.loads(attempts[1])["findings"][0]["rule"] == "term"
    assert not json.loads(attempts[2])["findings"]
    with pytest.raises(ValueError, match="configuration"):
        run(inputs, recorded, spec)


def test_reference_demands_explicit_policy_and_single_reference_cell(inputs):
    spec = make_spec(inputs)
    for key in ("effort", "memory_policy_sha256"):
        with pytest.raises(ValidationError):
            ReferenceSpec.model_validate(spec.model_dump(exclude={key}))
    for change in (
        {"replicate": 1},
        {"replicate": False},
        {"condition": "rag-low"},
        {"arm": "keep"},
        {"team": {}},
    ):
        with pytest.raises(ValidationError):
            ReferenceSlot.model_validate(spec.slot.model_dump() | change)


@pytest.mark.parametrize("fault", ["family", "price", "meaning"])
def test_bad_client_fails_before_generation(inputs, tmp_path, fault):
    spec = make_spec(inputs)
    script = Script(tmp_path, inputs[2], spec)
    with pytest.raises(ValueError, match=fault):
        run(inputs, tmp_path / "recorded", spec, script, fault=fault)
    assert not script.calls


def test_preflight_rejects_substitution_and_changed_public_bytes(inputs):
    public, packages, tiers = inputs
    slot = make_spec(inputs).slot
    options = {"packages": packages, "model_tiers": tiers}
    models = tiers["openai"]
    assert slot.preflight(public, **options) == models["successor"]
    with pytest.raises(ValueError, match="flagship"):
        slot.model_copy(update={"model": models["member"]}).preflight(public, **options)
    with pytest.raises(ValueError, match="package"):
        slot.model_copy(update={"package_sha256": "a" * 64}).preflight(
            public, **options
        )
    models["successor"] = models["member"]
    with pytest.raises(ValueError, match="successor"):
        slot.preflight(public, **options)
    models["successor"] = tiers["google"]["successor"]
    with pytest.raises(ValueError, match="family"):
        slot.preflight(public, **options)
    with (public / "events.yaml").open("a") as stream:
        stream.write("\n")
    with pytest.raises(ValueError, match="public episode"):
        slot.preflight(public, **options)
