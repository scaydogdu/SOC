import json

import pytest
import yaml

from soc.baseline.memory import RAGMemory
from soc.baseline.retrieval import HashEmbedder
from soc.enforce.checker import Checker
from soc.episode import Brief, Revision, load_runtime, validate_runtime
from soc.ledger.models import ChunkBuilt, DecisionUse, VersionRef
from soc.orchestrator.ledger import open_run_ledger
from soc.orchestrator.scheduled import record_approval, record_revisions
from tests.scenario.test_ledger_checks import CLIENT, POLICY, WORKER
from tests.scenario.test_model_triad import _episode


def public_episode(path, *, scope_keys=None, sentence_ids=None):
    rows = _episode(path)
    rows[2]["scope_keys"] = ["network"]
    (path / "source.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
    schedule = yaml.safe_load((path / "events.yaml").read_text())
    schedule["approvals"] = [
        dict(
            decision_id="D1",
            value="erişim",
            scope_keys=["gateway", "network"],
            kind="scope_limited",
            chunk=1,
            brief_clause_ids=[],
        )
    ]
    revision = dict(decision_id="D1", value="erişim")
    if scope_keys is not None:
        revision["scope_keys"] = scope_keys
    if sentence_ids is not None:
        revision["sentence_ids"] = sentence_ids
    schedule["brief_change"]["revisions"] = [revision]
    (path / "events.yaml").write_text(yaml.safe_dump(schedule))
    return validate_runtime(load_runtime(path))


def test_scope_only_narrowing_matches_rag_and_stales_only_removed_site(tmp_path):
    path = tmp_path / "episode"
    episode = public_episode(path, scope_keys=["gateway"])
    approval = episode.events.approvals[0]
    memory = RAGMemory(HashEmbedder(), Checker(), episode=episode)
    memory.record_approval(approval, Brief(clauses=[]))
    change = memory.apply_revision(
        episode.events.brief_change.revisions[0], Brief(clauses=[])
    )
    assert change.current.scope_keys == frozenset({"gateway"})
    assert change.current.sentence_ids == frozenset({"9999-1-s02", "9999-1-s04"})
    with open_run_ledger(path, tmp_path / "ledger.sqlite", "run", authority=POLICY) as (
        _,
        ledger,
    ):
        record_approval(ledger, CLIENT, episode, approval)
        for chunk, sid in (("chunk-2", "9999-1-s02"), ("chunk-3", "9999-1-s03")):
            ledger.record(
                WORKER,
                ChunkBuilt(
                    ledger_version=1,
                    uses=[VersionRef(commitment_id="D1", version=1)],
                    use_sites=[
                        DecisionUse(
                            ref=VersionRef(commitment_id="D1", version=1),
                            sentence_id=sid,
                        )
                    ],
                    decisions={},
                    output_ref="ref",
                ),
                chunk_id=chunk,
            )
        record_revisions(ledger, CLIENT, episode)
        state = ledger.snapshot()
        assert set(state.current["D1"].scope) == set(change.current.scope_keys)
        assert set(state.current["D1"].sentence_ids) == set(change.current.sentence_ids)
        assert state.stale_chunks == {"chunk-3"}
        before = len(ledger.history())
        record_revisions(ledger, CLIENT, episode)
        assert len(ledger.history()) == before


def test_site_narrowing_is_validated_before_any_worker_and_widening_is_refused(
    tmp_path,
):
    episode = public_episode(tmp_path / "valid", sentence_ids=["9999-1-s04"])
    assert episode.events.brief_change.revisions[0].sentence_ids == ["9999-1-s04"]
    for index, options in enumerate(
        (
            dict(scope_keys=["unknown"]),
            dict(sentence_ids=["9999-1-s01"]),
            dict(scope_keys=[]),
            dict(sentence_ids=[]),
            dict(sentence_ids=["9999-1-s04"] * 2),
        )
    ):
        with pytest.raises(ValueError):
            public_episode(tmp_path / f"bad{index}", **options)


def test_legacy_revision_serialization_and_direct_memory_guards_are_preserved(tmp_path):
    revision = Revision(decision_id="D1", value="changed")
    assert revision.model_dump(mode="json") == {"decision_id": "D1", "value": "changed"}
    episode = public_episode(tmp_path / "episode")
    memory = RAGMemory(HashEmbedder(), Checker(), episode=episode)
    memory.record_approval(episode.events.approvals[0], Brief(clauses=[]))
    with pytest.raises(ValueError, match="widen"):
        memory.apply_revision(
            Revision(
                decision_id="D1",
                value="changed",
                scope_keys=["gateway", "network", "extra"],
            ),
            Brief(clauses=[]),
        )


def test_apply_annotations_cannot_include_removed_revision_sites(tmp_path):
    import shutil

    from eval.episode import validate
    from tests.scenario.test_all_seed_evaluation import TOY, reseal

    path = tmp_path / "episode"
    shutil.copytree(TOY, path)
    events = yaml.safe_load((path / "events.yaml").read_text())
    events["brief_change"]["revisions"][0]["sentence_ids"] = ["9999-2-s01"]
    reseal(path, "events.yaml", yaml.safe_dump(events))
    with pytest.raises(ValueError, match="apply site"):
        validate(path)


def test_rag_scope_only_revisions_still_use_output_text_repair_selection(tmp_path):
    from soc.episode import revision_scope
    from soc.memory import ChunkInput, ChunkOutput, PromptContext, Translation

    episode = public_episode(tmp_path / "episode", scope_keys=["gateway"])
    memory = RAGMemory(HashEmbedder(), Checker(), episode=episode)
    memory.record_approval(episode.events.approvals[0], Brief(clauses=[]))
    chunk = ChunkInput(3, (episode.source[2],))
    memory.after_output(
        chunk,
        ChunkOutput(sentences=[Translation(sentence_id="9999-1-s03", text="erişim")]),
        PromptContext("", ()),
    )
    change = memory.apply_revision(
        episode.events.brief_change.revisions[0], Brief(clauses=[])
    )
    assert memory.affected_chunks(change) == (3,)
    with pytest.raises(ValueError, match="applicable site"):
        revision_scope(
            Revision(decision_id="D1", value="same", scope_keys=["unused"]),
            ["gateway", "unused"],
            ["9999-1-s04"],
            episode,
        )
