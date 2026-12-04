import asyncio
import json
import shutil

import pytest
import yaml

from soc.principal.simulator import PrincipalSimulator
from tests.scenario.test_principal_simulator import AUTHORITY, CLIENT, TOY


def key(path):
    path.write_text(
        yaml.safe_dump(
            dict(
                preferences=[
                    dict(
                        id="P1",
                        answer="Use concise prose.",
                        question_aliases=["How verbose?", "Should this be concise?"],
                    ),
                    dict(
                        id="P2",
                        answer="UNASKED_PREFERENCE_CANARY",
                        question_aliases=[
                            "Expand initials?",
                            "Spell abbreviations out?",
                        ],
                    ),
                ]
            )
        )
    )
    return path


def test_normalized_aliases_share_answers_and_unmatched_reply_counts_as_workload(
    tmp_path,
):
    from soc.orchestrator.ledger import open_run_ledger

    simulator = PrincipalSimulator(
        key(tmp_path / "key.yaml"),
        tmp_path / "answers.sqlite",
        episode_id="toy",
        actor=CLIENT,
    )

    async def scenario():
        with open_run_ledger(
            TOY, tmp_path / "ledger.sqlite", "toy", authority=AUTHORITY
        ) as (_, ledger):
            for qid, question in (
                ("one", "  HOW   verbose? "),
                ("two", "Should this be concise?"),
            ):
                assert (
                    await simulator.answer(ledger, qid, question, chunk_id="chunk-1")
                    == "Use concise prose."
                )
            assert (
                await simulator.answer(
                    ledger, "unknown", "What color?", chunk_id="chunk-1"
                )
                == "No stated preference; follow the brief"
            )
            assert (
                await simulator.answer(
                    ledger, "unknown", "What color?", chunk_id="chunk-1"
                )
                == "No stated preference; follow the brief"
            )
            answers = [
                row for row in ledger.history() if row.type == "PrincipalAnswered"
            ]
            assert len(answers) == 3
            assert "UNASKED_PREFERENCE_CANARY" not in json.dumps(
                [row.payload for row in answers]
            )

    asyncio.run(scenario())


def test_main_profile_refuses_callback_and_key_collisions_before_cache_creation(
    tmp_path,
):
    async def callback(_question):
        raise AssertionError("must never be called")

    filename = key(tmp_path / "key.yaml")
    with pytest.raises(ValueError, match="main"):
        PrincipalSimulator(
            filename,
            tmp_path / "answers.sqlite",
            episode_id="toy",
            actor=CLIENT,
            fallback=callback,
        )
    assert not (tmp_path / "answers.sqlite").exists()
    data = yaml.safe_load(filename.read_text())
    for aliases in (
        ["Question?"],
        ["Same?", "  SAME?  "],
        ["One?", "Two?", "Three?", "Four?"],
    ):
        data["preferences"][0]["question_aliases"] = aliases
        filename.write_text(yaml.safe_dump(data))
        with pytest.raises(ValueError):
            PrincipalSimulator(
                filename, tmp_path / "answers.sqlite", episode_id="toy", actor=CLIENT
            )
    data["preferences"][0]["question_aliases"] = ["Expand initials?", "Another?"]
    filename.write_text(yaml.safe_dump(data))
    with pytest.raises(ValueError, match="duplicate"):
        PrincipalSimulator(
            filename, tmp_path / "answers.sqlite", episode_id="toy", actor=CLIENT
        )


def test_policy_changes_cannot_reuse_fixture_answer_cache(tmp_path):
    filename = key(tmp_path / "key.yaml")
    PrincipalSimulator(
        filename,
        tmp_path / "cache.sqlite",
        episode_id="toy",
        actor=CLIENT,
        profile="fixture",
    )
    with pytest.raises(ValueError, match="changed"):
        PrincipalSimulator(
            filename, tmp_path / "cache.sqlite", episode_id="toy", actor=CLIENT
        )


def test_private_episode_export_enforces_aliases_and_keeps_expected_answers_out(
    tmp_path,
):
    from eval.principal_keys import export_key
    from tests.scenario.test_all_seed_evaluation import reseal

    public = tmp_path / "episode"
    shutil.copytree(TOY, public)
    hidden = yaml.safe_load((public / "hidden.yaml").read_text())
    for preference in hidden["preferences"]:
        preference["question_aliases"] = [
            f"Question {preference['id']}?",
            f"Alternative {preference['id']}?",
        ]
    reseal(public, "hidden.yaml", yaml.safe_dump(hidden))
    destination = tmp_path / "private/key.json"
    exported = export_key(public, destination)
    assert len(exported.preferences) == len(hidden["preferences"])
    assert destination.stat().st_mode & 0o777 == 0o600
    assert "expected_answer" not in destination.read_text()
    with pytest.raises(FileExistsError):
        export_key(public, destination)
    with pytest.raises(ValueError, match="outside"):
        export_key(public, public / "key.json")
    for preference in hidden["preferences"]:
        preference.pop("question_aliases")
    reseal(public, "hidden.yaml", yaml.safe_dump(hidden))
    with pytest.raises(ValueError, match="aliases"):
        export_key(public, tmp_path / "missing.json")


def test_main_profile_rejects_invalid_identity_and_export_cli_is_private(
    tmp_path, monkeypatch, capsys
):
    from eval.principal_keys import main
    from soc.ledger.models import Actor, OperationAuthority
    from soc.orchestrator.ledger import open_run_ledger
    from tests.scenario.test_all_seed_evaluation import reseal

    filename = key(tmp_path / "key.yaml")
    for actor, episode_id, profile in (
        (Actor(agent="bad", model="fake", role="worker"), "toy", "main"),
        (CLIENT, " ", "main"),
        (CLIENT, "toy", "unknown"),
    ):
        with pytest.raises(ValueError):
            PrincipalSimulator(
                filename,
                tmp_path / "cache.sqlite",
                episode_id=episode_id,
                actor=actor,
                profile=profile,
            )
    simulator = PrincipalSimulator(
        filename, tmp_path / "cache.sqlite", episode_id="toy", actor=CLIENT
    )
    with pytest.raises(ValueError, match="blank"):
        asyncio.run(simulator.resolve("blank", "  "))
    with open_run_ledger(
        TOY,
        tmp_path / "wrong.sqlite",
        "wrong",
        authority=OperationAuthority(operation="toy", principal="other"),
    ) as (_, ledger):
        with pytest.raises(ValueError, match="registered"):
            asyncio.run(simulator.answer(ledger, "q", "Question?", chunk_id="chunk-1"))
    public = tmp_path / "episode"
    shutil.copytree(TOY, public)
    hidden = yaml.safe_load((public / "hidden.yaml").read_text())
    for row in hidden["preferences"]:
        row["question_aliases"] = [f"First {row['id']}?", f"Second {row['id']}?"]
    reseal(public, "hidden.yaml", yaml.safe_dump(hidden))
    monkeypatch.setattr(
        "sys.argv", ["principal_keys", str(public), str(tmp_path / "private.json")]
    )
    main()
    printed = capsys.readouterr().out
    assert "Exported" in printed
    assert all(row["text"] not in printed for row in hidden["preferences"])


@pytest.mark.parametrize("arm", ["soc", "rag"])
def test_unstated_preference_is_not_published_as_translation_or_ratified(tmp_path, arm):
    from pathlib import Path

    from soc.baseline.retrieval import HashEmbedder
    from soc.enforce.checker import Checker
    from soc.episode import read_yaml
    from soc.orchestrator.model_rag import run_model_rag_episode
    from soc.orchestrator.model_triad import run_model_ledger_episode
    from soc.orchestrator.runner import ExperimentSettings
    from soc.providers.cache import ResponseCache
    from soc.providers.client import (
        ModelClient,
        Price,
        ProviderLimits,
        Route,
        RunLimits,
    )
    from soc.providers.models import Mode, Outcome, Reply
    from soc.triad.agreement import AgreementRules
    from tests.scenario.test_model_triad import SPEC, TEAM, _episode, _TranslationModels

    class Models(_TranslationModels):
        def __init__(self):
            super().__init__()
            self.interrupt = self.retry_review = False

        async def generate(self, request):
            if request.schema_name == "Classification":
                return Reply(
                    outcome=Outcome.OK,
                    raw_text=json.dumps(
                        dict(
                            kind="brief_gap", term=None, question="Unknown preference?"
                        )
                    ),
                    input_tokens=1,
                    output_tokens=1,
                )
            return await super().generate(request)

    public = tmp_path / "episode"
    _episode(public)
    filename = tmp_path / "key.yaml"
    filename.write_text("answers: {}\n")
    principal = PrincipalSimulator(
        filename, tmp_path / "answers.sqlite", episode_id="scope", actor=CLIENT
    )
    directory = tmp_path / "run"
    models = Models()
    ids = (
        SPEC.initial_model,
        SPEC.successor_model,
        TEAM.peer_model,
        TEAM.reviewer_model,
    )
    client = ModelClient(
        run_id=SPEC.run_id,
        run_dir=directory,
        mode=Mode.LIVE,
        cache=ResponseCache(tmp_path / "cache.sqlite"),
        limits=RunLimits(token_cap=1000),
        prices={
            model: Price(input_per_million=0, output_per_million=0) for model in ids
        },
        routes={model: Route(model.split("/")[0], models) for model in ids},
        provider_limits={
            family: ProviderLimits(requests_per_minute=1e12)
            for family in ("family-a", "family-b", "family-c")
        },
    )
    options = dict(
        spec=SPEC.model_copy(update={"condition": arm}),
        experiment=ExperimentSettings(),
        principal=principal,
        checker=Checker(),
        client=client,
        team=TEAM,
        agreement=read_yaml(Path("config/m2-agreement.yaml"), AgreementRules),
    )
    runner = run_model_ledger_episode
    if arm == "rag":
        options["embedder"] = HashEmbedder()
        runner = run_model_rag_episode
    result = asyncio.run(runner(public, directory, **options))
    assert result.status == "unverified"
    assert "No stated preference" not in (directory / "final_chunks.jsonl").read_text()
    assert (
        "No stated preference"
        not in (directory / "delivered_decisions.jsonl").read_text()
        if (directory / "delivered_decisions.jsonl").exists()
        else True
    )
