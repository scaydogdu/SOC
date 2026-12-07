import asyncio
import json
import shutil
import sqlite3
from pathlib import Path

import pytest

from eval.episode import validate
from eval.repair_precision import paired_repair_precision
from soc.baseline.retrieval import HashEmbedder
from soc.enforce.checker import Checker
from soc.episode import read_yaml
from soc.ledger.models import Actor
from soc.orchestrator.ledger_runner import LedgerRunSpec
from soc.orchestrator.model_rag import run_model_rag_episode
from soc.orchestrator.model_triad import ModelTeam, run_model_ledger_episode
from soc.orchestrator.runner import ExperimentSettings
from soc.principal.simulator import PrincipalSimulator
from soc.providers.cache import ResponseCache
from soc.providers.client import ModelClient, Price, ProviderLimits, Route, RunLimits
from soc.providers.models import Mode, Outcome, Reply
from soc.triad.agreement import AgreementRules

TOY = Path("data/episodes/toy")


@pytest.fixture(scope="module")
def recorded_pair(tmp_path_factory):
    tmp_path = tmp_path_factory.mktemp("recorded-repair-pair")
    key = tmp_path / "principal.yaml"
    key.write_text("answers: {}\n")
    principal = PrincipalSimulator(
        key,
        tmp_path / "principal.sqlite",
        episode_id="toy",
        actor=Actor(agent="client", model="simulator", role="principal"),
    )
    agreement = read_yaml(Path("config/m2-agreement.yaml"), AgreementRules)

    class FakeTriad:
        async def generate(self, request):
            assert request.schema_name == "DraftReply"
            body = json.loads(request.messages[1].content)
            rendered = []
            for sentence in body["source"]:
                terms = [
                    row["rendering"]
                    for row in body["commitments"]
                    if sentence["id"] in row["sentence_ids"]
                    and row["ref"]["commitment_id"] != "D4"
                ]
                if sentence["id"] == "9999-1-s01":
                    # Before scheduled approval, this rendering can match the
                    # baseline's later text search without having used a ruling.
                    terms.append("erişim jetonu")
                rendered.append(
                    {
                        "sentence_id": sentence["id"],
                        "text": ". ".join(terms) if terms else sentence["text"],
                    }
                )
            return Reply(
                outcome=Outcome.OK,
                raw_text=json.dumps(
                    {"sentences": rendered, "manifest": []}, ensure_ascii=False
                ),
                input_tokens=1,
                output_tokens=1,
            )

    models = FakeTriad()
    routes = {
        model: Route(model[:1], models)
        for model in ("a-executor", "a-successor", "b-peer", "c-reviewer")
    }

    async def run(arm):
        spec = LedgerRunSpec(
            run_id=f"paired-{arm}",
            condition=arm,
            episode_id="toy",
            initial_model="a-executor",
            successor_model="a-successor",
            effort="low",
            code_commit="test",
            max_in_flight=1,
        )
        directory = tmp_path / arm
        client = ModelClient(
            run_id=spec.run_id,
            mode=Mode.LIVE,
            cache=ResponseCache(tmp_path / "reply.sqlite"),
            run_dir=directory,
            limits=RunLimits(token_cap=1000),
            prices={
                model: Price(input_per_million=0, output_per_million=0)
                for model in routes
            },
            routes=routes,
            provider_limits={
                family: ProviderLimits(requests_per_minute=1e12)
                for family in ("a", "b", "c")
            },
        )
        options = dict(
            spec=spec,
            experiment=ExperimentSettings(),
            principal=principal,
            checker=Checker(),
            client=client,
            team=ModelTeam("b-peer", "c-reviewer"),
            agreement=agreement,
        )
        if arm == "soc":
            return await run_model_ledger_episode(TOY, directory, **options)
        return await run_model_rag_episode(
            TOY, directory, **options, embedder=HashEmbedder()
        )

    for arm in ("rag", "soc"):
        assert asyncio.run(run(arm)).status == "unverified"
    return tmp_path


@pytest.fixture
def pair(tmp_path, recorded_pair):
    for arm in ("rag", "soc"):
        shutil.copytree(recorded_pair / arm, tmp_path / arm)
    return tmp_path


def test_paired_model_arms_measure_brief_change_repair_selection(pair):
    tmp_path = pair

    report = paired_repair_precision(validate(TOY), tmp_path / "rag", tmp_path / "soc")
    assert report["unit"] == "decision_chunk"
    assert report["after_chunk"] == 3
    assert report["rag"]["decisions"]["D1"] == {
        "selected": 3,
        "correct": 1,
        "expected": 1,
        "precision": 1 / 3,
    }
    assert report["soc"]["decisions"]["D1"] == {
        "selected": 2,
        "correct": 1,
        "expected": 1,
        "precision": 1 / 2,
    }
    assert report["soc"]["decisions"]["D5"] == report["rag"]["decisions"]["D5"]
    assert report["soc"]["total"]["correct"] == report["rag"]["total"]["correct"] == 2
    assert report["provenance"]["soc_hash_chain_verified"]
    assert len(report["provenance"]["soc_head_hash"]) == 64
    assert not report["provenance"]["rag_events_authenticated"]

    manifest = tmp_path / "rag" / "run.json"
    data = json.loads(manifest.read_text())
    data["episode_sha256"] = "different episode"
    manifest.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="supplied public episode"):
        paired_repair_precision(validate(TOY), tmp_path / "rag", tmp_path / "soc")


@pytest.mark.parametrize(
    "field,value", [("run_id", "another-run"), ("chunk_id_base", 0)]
)
def test_repair_precision_rejects_metadata_that_disagrees_with_ledger_binding(
    pair, field, value
):
    path = pair / "soc" / "run.json"
    data = json.loads(path.read_text())
    data[field] = value
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="another run|ledger binding"):
        paired_repair_precision(validate(TOY), pair / "rag", pair / "soc")


def test_repair_precision_rejects_damaged_hash_chain_before_scoring(pair):
    from soc.ledger.store import LedgerIntegrityError

    with sqlite3.connect(pair / "soc" / "ledger.sqlite") as db:
        # Simulate a damaged database, bypassing append-only write protection.
        for (name,) in db.execute(
            "SELECT name FROM sqlite_master WHERE type='trigger'"
        ):
            db.execute(f'DROP TRIGGER "{name}"')
        db.execute("UPDATE events SET hash = ? WHERE seq = 1", ("0" * 64,))
    with pytest.raises(LedgerIntegrityError):
        paired_repair_precision(validate(TOY), pair / "rag", pair / "soc")


def test_repair_precision_checks_actual_episode_binding_not_only_run_metadata(pair):
    from soc.episode import load_runtime
    from soc.ledger.store import Ledger, LedgerIntegrityError
    from tests.scenario.test_ledger_checks import POLICY

    episode = load_runtime(TOY)
    changed = episode.model_copy(
        update={
            "source": [
                episode.source[0].model_copy(update={"text": "Changed source"}),
                *episode.source[1:],
            ]
        }
    )
    target = pair / "soc" / "ledger.sqlite"
    target.unlink()
    # Metadata still names the original toy, but the database binds another source.
    with Ledger(target, "paired-soc", episode=changed, authority=POLICY):
        pass
    with pytest.raises(LedgerIntegrityError, match="binding"):
        paired_repair_precision(validate(TOY), pair / "rag", pair / "soc")


def test_repair_precision_preserves_durable_source_bytes(pair):
    paths = [pair / "soc" / "ledger.sqlite", pair / "rag" / "events.jsonl"]
    before = [path.read_bytes() for path in paths]
    first = paired_repair_precision(validate(TOY), pair / "rag", pair / "soc")
    assert [path.read_bytes() for path in paths] == before
    assert paired_repair_precision(validate(TOY), pair / "rag", pair / "soc") == first


@pytest.mark.parametrize(
    "arm,updates,message",
    [
        ("rag", {"effort": "high"}, "paired runs must match"),
        ("soc", {"status": "running"}, "reached the brief change"),
        ("soc", {"chunk_id_base": True}, "unknown SOC chunk"),
        ("soc", {"chunk_id_base": 2}, "unknown SOC chunk"),
    ],
)
def test_repair_precision_rejects_unpaired_or_unfinished_inputs(
    pair, arm, updates, message
):
    path = pair / arm / "run.json"
    path.write_text(json.dumps(json.loads(path.read_text()) | updates))
    with pytest.raises(ValueError, match=message):
        paired_repair_precision(validate(TOY), pair / "rag", pair / "soc")


@pytest.mark.parametrize(
    "fault", ["missing", "duplicate", "unknown", "outside", "boolean"]
)
def test_repair_precision_rejects_incomplete_or_invalid_rag_revision_selections(
    pair, fault
):
    path = pair / "rag" / "events.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    index = next(i for i, row in enumerate(rows) if row["event"] == "revised")
    if fault == "missing":
        del rows[index]
    elif fault == "duplicate":
        rows.append(rows[index])
    elif fault == "unknown":
        rows[index]["decision"]["decision_id"] = "not-scheduled"
    else:
        rows[index]["affected_chunks"] = [4 if fault == "outside" else True]
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    with pytest.raises(ValueError, match="every scheduled revision|invalid RAG"):
        paired_repair_precision(validate(TOY), pair / "rag", pair / "soc")


def test_repair_precision_requires_annotations_and_preserves_empty_selection_denominators(
    pair,
):
    from eval.repair_precision import _scores

    episode = validate(TOY)
    with pytest.raises(ValueError, match="repair annotations"):
        paired_repair_precision(
            episode.model_copy(update={"affected": []}),
            pair / "rag",
            pair / "soc",
        )
    assert _scores({"D1": set()}, {"D1": {2}})["total"] == {
        "selected": 0,
        "correct": 0,
        "expected": 1,
        "precision": None,
    }


def test_repair_precision_cli_reports_identical_scores_to_stdout_or_file(
    pair, monkeypatch, capsys
):
    from eval.repair_precision import main

    command = [
        "repair_precision",
        str(TOY),
        "--rag",
        str(pair / "rag"),
        "--soc",
        str(pair / "soc"),
    ]
    monkeypatch.setattr("sys.argv", command)
    main()
    expected = capsys.readouterr().out
    output = pair / "repair.json"
    monkeypatch.setattr("sys.argv", [*command, "--output", str(output)])
    main()
    assert capsys.readouterr().out == ""
    assert output.read_text() == expected


def test_repair_target_projection_retains_zero_impact_and_rejects_future_chunks(pair):
    from copy import deepcopy
    from dataclasses import replace

    from eval.repair_precision import _soc_targets
    from soc.ledger.read_only import read_events

    episode = validate(TOY)
    ledger = read_events(pair / "soc" / "ledger.sqlite", episode.runtime)
    boundary = episode.runtime.events.brief_change.chunk
    ids = {row.decision_id for row in episode.runtime.events.brief_change.revisions}
    # Exercise projection semantics separately from the public reader's integrity checks.
    no_impact = replace(
        ledger, events=[row for row in ledger.events if row["type"] != "StaleMarked"]
    )
    assert _soc_targets(no_impact, boundary, ids) == {key: set() for key in ids}
    invalid = deepcopy(ledger)
    marker = next(row for row in invalid.events if row["type"] == "StaleMarked")
    marker["payload"]["data"]["chunk_ids"] = ["chunk-4"]
    with pytest.raises(ValueError, match="invalid SOC repair"):
        _soc_targets(invalid, boundary, ids)
