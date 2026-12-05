import sqlite3

import pytest

from analysis.standing import describe
from soc.cooperation.runtime import CooperationJournal, CooperationSettings
from soc.cooperation.standing import CooperationPolicy
from soc.ledger.models import ChunkBuilt, DecisionDeclared, GateFinding, VersionRef
from soc.orchestrator.ledger import open_run_ledger
from tests.scenario.test_ledger_checks import CLIENT, POLICY, TOY, WORKER, _ratify


@pytest.mark.parametrize("visibility", ["announced", "hidden"])
def test_standing_description_uses_frozen_prior_state_and_keeps_unknowns(
    tmp_path, visibility
):
    with open_run_ledger(TOY, tmp_path / "ledger.sqlite", "toy", authority=POLICY) as (
        _,
        ledger,
    ):
        _ratify(ledger, "term", "erişim jetonu")
        journal = CooperationJournal(
            tmp_path / "cooperation.sqlite",
            "toy",
            CooperationSettings(
                episode_position=1,
                visibility=visibility,
                policy=CooperationPolicy(minimum_checks=1, window=5),
            ),
            (WORKER,),
        )
        journal.freeze(ledger, "chunk-1", 0, (WORKER,))
        ledger.capture_draft(
            WORKER,
            "chunk-1",
            lambda _: [
                DecisionDeclared(
                    ref=VersionRef(commitment_id="term", version=1),
                    sentence_id="9999-1-s01",
                    verified=False,
                )
            ],
        )
        journal.freeze(ledger, "chunk-1", 1, (WORKER,))
        ledger.record(
            WORKER,
            ChunkBuilt(ledger_version=1, uses=[], decisions={}, output_ref="ref"),
            chunk_id="chunk-1",
        )
        ledger.check_builds(
            CLIENT,
            {"chunk-1": 1},
            path="gate",
            evaluate=lambda *_: [
                GateFinding(rule="term", detail="Unresolved", outcome="unknown")
            ],
        )
        journal.sync(ledger)
        before = journal.path.read_bytes()
        report = describe(ledger, journal)
        assert report == describe(ledger, journal)
        assert journal.path.read_bytes() == before
        assert report["unmatched_checks"] == 0
        first, second = report["observations"]
        assert first["outcome"] == "fail"
        assert first["standing_before_attempt"]["score"] == "1"
        assert first["displayed"] == (visibility == "announced")
        assert second["round"] == 1
        assert second["standing_before_attempt"]["sanction"] == "replacement"
        assert second["outcome"] == "unknown"
        assert any(row["failure_rate"] is None for row in report["summaries"])
        assert report["descriptive_only"] is True
        with sqlite3.connect(journal.path) as db:
            db.execute("DROP TRIGGER attempts_no_update")
            db.execute("UPDATE attempts SET snapshot='[]' WHERE round=0")
        with pytest.raises(ValueError, match="snapshot"):
            describe(ledger, journal)


def test_standing_description_rejects_stale_projection_and_does_not_invent_exposure(
    tmp_path,
):
    with open_run_ledger(TOY, tmp_path / "ledger.sqlite", "toy", authority=POLICY) as (
        _,
        ledger,
    ):
        journal = CooperationJournal(
            tmp_path / "cooperation.sqlite",
            "toy",
            CooperationSettings(episode_position=1, visibility="hidden"),
            (WORKER,),
        )
        journal.freeze(ledger, "chunk-2", 0, (WORKER,))
        _ratify(ledger, "term", "erişim jetonu")
        with pytest.raises(ValueError, match="complete verified"):
            describe(ledger, journal)
        ledger.capture_draft(
            WORKER,
            "chunk-1",
            lambda _: [
                DecisionDeclared(
                    ref=VersionRef(commitment_id="term", version=1),
                    sentence_id="9999-1-s01",
                    verified=False,
                )
            ],
        )
        journal.sync(ledger)
        report = describe(ledger, journal)
        assert report["unmatched_checks"] == 1
        assert report["observations"] == report["summaries"] == []
        wrong = CooperationJournal(journal.path, "other", journal.settings, (WORKER,))
        with pytest.raises(ValueError, match="run binding"):
            describe(ledger, wrong)
        wrong = CooperationJournal(
            journal.path,
            "toy",
            journal.settings.model_copy(update={"visibility": "announced"}),
            (WORKER,),
        )
        with pytest.raises(ValueError, match="configuration"):
            describe(ledger, wrong)


def test_standing_description_cli_reads_artifacts_without_modifying_them(
    tmp_path, monkeypatch, capsys
):
    import json
    import sys

    from analysis.standing import main

    path = tmp_path / "ledger.sqlite"
    with open_run_ledger(TOY, path, "toy", authority=POLICY) as (_, ledger):
        journal = CooperationJournal(
            tmp_path / "cooperation.sqlite",
            "toy",
            CooperationSettings(episode_position=1, visibility="hidden"),
            (WORKER,),
        )
        journal.freeze(ledger, "chunk-1", 0, (WORKER,))
    original = (path.read_bytes(), journal.path.read_bytes())
    monkeypatch.setattr(
        sys, "argv", ["standing", str(TOY), str(path), str(journal.path)]
    )
    main()
    report = json.loads(capsys.readouterr().out)
    assert report["attempts"] == 1
    assert report["observations"] == []
    assert (path.read_bytes(), journal.path.read_bytes()) == original


@pytest.mark.parametrize(
    "column,value", [("source_count", 999), ("source_hash", "wrong")]
)
def test_standing_description_rejects_changed_attempt_prefix(tmp_path, column, value):
    with open_run_ledger(TOY, tmp_path / "ledger.sqlite", "toy", authority=POLICY) as (
        _,
        ledger,
    ):
        journal = CooperationJournal(
            tmp_path / "cooperation.sqlite",
            "toy",
            CooperationSettings(episode_position=1, visibility="hidden"),
            (WORKER,),
        )
        journal.freeze(ledger, "chunk-1", 0, (WORKER,))
        with sqlite3.connect(journal.path) as db:
            db.execute("DROP TRIGGER attempts_no_update")
            db.execute(f"UPDATE attempts SET {column}=?", (value,))
        with pytest.raises(ValueError, match="snapshot"):
            describe(ledger, journal)


def test_standing_description_does_not_assign_predecessor_exposure_to_successor(
    tmp_path,
):
    from soc.ledger.models import ExecutorRebound

    with open_run_ledger(TOY, tmp_path / "ledger.sqlite", "toy", authority=POLICY) as (
        _,
        ledger,
    ):
        journal = CooperationJournal(
            tmp_path / "cooperation.sqlite",
            "toy",
            CooperationSettings(episode_position=1, visibility="hidden"),
            (WORKER,),
        )
        _ratify(ledger, "term", "erişim jetonu")
        journal.freeze(ledger, "chunk-1", 0, (WORKER,))
        successor = WORKER.model_copy(update={"model": "next-model"})
        ledger.record(
            successor,
            ExecutorRebound(
                old_model=WORKER.model, new_model=successor.model, ledger_version=1
            ),
        )
        ledger.capture_draft(
            successor,
            "chunk-1",
            lambda _: [
                DecisionDeclared(
                    ref=VersionRef(commitment_id="term", version=1),
                    sentence_id="9999-1-s01",
                    verified=False,
                )
            ],
        )
        journal.sync(ledger)
        report = describe(ledger, journal)
        assert report["unmatched_checks"] == 1
        assert report["observations"] == []
