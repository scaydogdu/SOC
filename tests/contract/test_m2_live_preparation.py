import asyncio
import sys
from decimal import Decimal
from pathlib import Path

import pytest
import yaml

from eval import precheck
from scripts.prepare_m2_live import estimate_condition
from soc.episode import read_yaml
from soc.orchestrator import live
from soc.orchestrator.live import LiveConfig, SOCCondition
from soc.triad.agreement import AgreementRules

ROOT = Path(__file__).resolve().parents[2]
FILES = sorted((ROOT / "config/m2-live").glob("*.yaml"))


@pytest.mark.parametrize("condition_file", FILES, ids=lambda path: path.stem)
def test_proposed_live_condition_keeps_unresolved_checks_unverified_and_private_key_out_of_prompts(
    tmp_path, condition_file
):
    condition = SOCCondition.model_validate(yaml.safe_load(condition_file.read_text()))
    config = LiveConfig.model_validate(
        yaml.safe_load((ROOT / "config/m1-live.yaml").read_text())
    )
    agreement = read_yaml(ROOT / "config/m2-agreement.yaml", AgreementRules)
    canary = "UNASKED_PRIVATE_PREFERENCE_908315"
    key = tmp_path / "isolated-principal" / "toy.yaml"
    key.parent.mkdir()
    key.write_text(
        yaml.safe_dump(
            {
                "answers": {
                    "Which Turkish rendering should we use for access token?": "erişim jetonu",
                    "What is the private unused preference?": canary,
                }
            },
            allow_unicode=True,
        )
    )
    assert condition.run.max_in_flight == 1
    result = asyncio.run(
        estimate_condition(
            config,
            condition,
            ROOT / "data/episodes/toy",
            key,
            tmp_path / "trial",
            agreement,
        )
    )
    assert result["status"] == "unverified" and result["unverified_must"] > 0
    assert result["physical_calls"] == (
        13 if condition.run.resolution == "principal_only" else 19
    )
    assert (
        0
        < result["expected_usd"]
        < result["scripted_path_reserved_usd"]
        < result["retry_envelope_usd"]
    )
    assert (
        result["peak_concurrent_reservation_usd"] < result["scripted_path_reserved_usd"]
    )
    for path in (tmp_path / "trial/run").glob("triad-prompt-*.json"):
        body = path.read_text()
        assert str(key) not in body and canary not in body
        assert "What is the private unused preference?" not in body
    expected = result["expected_usd"]
    from soc.orchestrator.spend_ops import spend_status

    status = spend_status(tmp_path / "trial/campaign")
    assert Decimal(str(status["settled_usd"])) == Decimal(str(expected))
    assert status["reserved_usd"] == 0


def test_live_condition_matrix_has_three_modes_and_both_keep_efforts():
    conditions = [
        SOCCondition.model_validate(yaml.safe_load(path.read_text())) for path in FILES
    ]
    assert {(c.run.resolution, c.run.effort) for c in conditions} == {
        ("cross_examination", "low"),
        ("cross_examination", "high"),
        ("open_discussion", "low"),
        ("principal_only", "low"),
    }
    assert len({c.run.run_id for c in conditions}) == 4
    assert {c.team.reviewer_model for c in conditions} == {"gemini-3.8-flash"}
    assert {c.team.peer_model for c in conditions} == {"claude-sonnet-5-5"}


def test_current_flagship_and_legacy_replay_rosters():
    config = LiveConfig.model_validate(
        yaml.safe_load((ROOT / "config/m3-live.yaml").read_text())
    )
    legacy = LiveConfig.model_validate(
        yaml.safe_load((ROOT / "config/m1-live.yaml").read_text())
    )
    assert config.spend_cap_usd == legacy.spend_cap_usd
    assert config.probe_max_output_tokens == legacy.probe_max_output_tokens
    assert config.probe_fingerprint() != legacy.probe_fingerprint()
    assert config.models.keys() - legacy.models.keys() == {"gemini-4-carbon"}
    assert legacy.models.keys() - config.models.keys() == {"gemini-4-argon"}
    for model in config.models.keys() & legacy.models.keys():
        assert config.models[model] == legacy.models[model]
    panel = yaml.safe_load((ROOT / "config/m3-judges.example.yaml").read_text())
    assert set(precheck.FLAGSHIPS) == {judge["model"] for judge in panel["judges"]}
    assert set(precheck.FLAGSHIPS) <= config.models.keys()


def test_study_probe_and_precheck_defaults_share_roster(tmp_path, monkeypatch):
    configs = []
    ceilings = []

    async def get_config(args):
        configs.append(args.config)
        ceilings.append(getattr(args, "session_ceiling_usd", None))
        return 0

    monkeypatch.setattr(live, "_main", get_config)
    monkeypatch.setattr(precheck, "_main", get_config)
    monkeypatch.setattr(sys, "argv", ["live", "probe", "--output", str(tmp_path)])
    assert live.main() == 0
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "precheck",
            "draft",
            "--campaign",
            str(tmp_path),
            "--model",
            "gemini-4-carbon",
            "--session-ceiling-usd",
            "20.00",
        ],
    )
    assert precheck.main() == 0
    monkeypatch.setattr(
        sys,
        "argv",
        ["live", "replay", "--output", str(tmp_path), "--code-commit", "history"],
    )
    assert live.main() == 0
    assert configs == [
        Path("config/m3-live.yaml"),
        Path("config/m3-live.yaml"),
        Path("config/m1-live.yaml"),
    ]
    assert ceilings == [None, Decimal("20.00"), None]


def test_approved_meaning_model_is_costed_without_fabricating_a_semantic_pass(tmp_path):
    config = LiveConfig.model_validate(
        yaml.safe_load((ROOT / "config/m3-live.yaml").read_text())
    )
    assert config.experiment.meaning_model == "claude-opus-5-5"
    condition = SOCCondition.model_validate(yaml.safe_load(FILES[0].read_text()))
    key = tmp_path / "key.yaml"
    key.write_text("answers: {}\n")
    result = asyncio.run(
        estimate_condition(
            config,
            condition,
            ROOT / "data/episodes/toy",
            key,
            tmp_path / "trial",
            read_yaml(ROOT / "config/m2-agreement.yaml", AgreementRules),
        )
    )
    assert result["meaning_model"] == "claude-opus-5-5"
    assert result["schemas"]["MeaningReply"] > 0
    assert result["status"] == "unverified" and result["unverified_must"] > 0
    assert result["expected_usd"] > 0


def test_live_condition_uses_explicit_code_revision_for_record_and_replay(
    tmp_path, monkeypatch
):
    from argparse import Namespace

    from soc.orchestrator import live
    from soc.orchestrator.ledger_runner import LedgerRunResult
    from soc.providers.models import Outcome

    seen = []

    async def fake_run(_config, _root, _episode, _directory, **kwargs):
        seen.append((kwargs["condition"].run.code_commit, kwargs["principal_cache"]))
        return LedgerRunResult("completed", Outcome.OK, {})

    monkeypatch.setattr(live, "run_live_soc", fake_run)
    principal_cache = tmp_path / "principal.sqlite"
    for command in ("soc", "soc-replay"):
        args = Namespace(
            config=ROOT / "config/m1-live.yaml",
            command=command,
            condition=FILES[0],
            agreement=ROOT / "config/m2-agreement.yaml",
            output=tmp_path / "campaign",
            episode=ROOT / "data/episodes/toy",
            run_dir=tmp_path / command,
            principal_key=tmp_path / "private.yaml",
            principal_cache=principal_cache,
            code_commit="approved-recorded-revision",
        )
        assert asyncio.run(live._main(args)) == 0
    assert seen == [("approved-recorded-revision", principal_cache)] * 2


def test_soc_replay_can_use_a_separate_cache_for_a_revised_principal_key(
    tmp_path, monkeypatch
):
    from soc.orchestrator.ledger_runner import LedgerRunResult
    from soc.principal.simulator import MAIN_POLICY
    from soc.providers.models import Mode, Outcome

    question = "What wording should we use?"
    original_key = tmp_path / "original.yaml"
    revised_key = tmp_path / "revised.yaml"
    original_key.write_text(yaml.safe_dump({"answers": {question: "Original wording"}}))
    revised_key.write_text(yaml.safe_dump({"answers": {question: "Revised wording"}}))
    campaign = tmp_path / "campaign"
    revised_cache = tmp_path / "revised.sqlite"
    seen = []

    async def fake_run(_episode, _directory, *, principal, client, **_):
        assert client.mode is Mode.REPLAY
        resolved = await principal.resolve("test-question", question)
        seen.append((principal.fingerprint, resolved.answer))
        return LedgerRunResult("completed", Outcome.OK, {})

    monkeypatch.setattr(live, "run_model_ledger_episode", fake_run)

    def replay(label, key, cache=None):
        args = [
            "live",
            "soc-replay",
            "--config",
            str(ROOT / "config/m3-live.yaml"),
            "--output",
            str(campaign),
            "--episode",
            str(ROOT / "data/episodes/toy"),
            "--condition",
            str(FILES[0]),
            "--principal-key",
            str(key),
            "--run-dir",
            str(tmp_path / label),
            "--agreement",
            str(ROOT / "config/m2-agreement.yaml"),
        ]
        if cache is not None:
            args.extend(("--principal-cache", str(cache)))
        monkeypatch.setattr(sys, "argv", args)
        return live.main()

    assert replay("original", original_key) == 0
    assert (campaign / f"{MAIN_POLICY}.sqlite").is_file()
    assert replay("revised", revised_key, revised_cache) == 0
    assert revised_cache.is_file()
    with pytest.raises(ValueError, match="answer key changed"):
        replay("conflicting", revised_key)
    assert replay("original-again", original_key) == 0
    assert [answer for _, answer in seen] == [
        "Original wording",
        "Revised wording",
        "Original wording",
    ]
    assert seen[0][0] == seen[2][0] != seen[1][0]
