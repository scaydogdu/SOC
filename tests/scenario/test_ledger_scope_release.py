import pytest

from soc.enforce.checker import Checker
from soc.ledger.models import ChunkBuilt, DecisionUse, GateDecision, Ruling, VersionRef
from soc.ledger.schema.validation import NAMESPACE, version_iri
from soc.ledger.store import AuthorityError
from soc.memory import ChunkInput, ChunkOutput, Translation
from soc.orchestrator.ledger import open_run_ledger
from soc.orchestrator.ledger_checks import gate_chunk
from soc.orchestrator.scheduled import record_approval
from tests.scenario.test_ledger_checks import APPROVAL, CLIENT, POLICY, WORKER
from tests.scenario.test_scope_narrowing import public_episode

RETAINED = "9999-1-s02"
RELEASED = "9999-1-s03"
ORIGINAL = VersionRef(commitment_id="D1", version=1)


def _approve(ledger, episode):
    record_approval(ledger, CLIENT, episode, episode.events.approvals[0])
    return Ruling.model_validate(
        ledger.snapshot().current["D1"].model_dump(include=set(Ruling.model_fields))
    )


def _build(ledger, chunk_id, sentence_id=None):
    sites = (
        []
        if sentence_id is None
        else [DecisionUse(ref=ORIGINAL, sentence_id=sentence_id)]
    )
    ledger.record(
        WORKER,
        ChunkBuilt(
            ledger_version=1,
            output_ref="saved",
            uses=[ORIGINAL],
            use_sites=sites,
            decisions={},
        ),
        chunk_id=chunk_id,
    )


def _revise(ledger, base, ruling, *, release=False):
    return ledger.transition(
        "Revised",
        CLIENT,
        "D1",
        base,
        ruling.model_copy(update={"state": "amended"}),
        "Narrow the approved wording",
        approval=APPROVAL,
        release_removed_sites=release,
    )


@pytest.mark.parametrize("changed", [False, True])
def test_principal_release_keeps_the_old_wording_at_removed_sites(tmp_path, changed):
    path = tmp_path / "episode"
    public_episode(path, scope_keys=["gateway"])
    ledger_path = tmp_path / "run.sqlite"
    with open_run_ledger(path, ledger_path, "run", authority=POLICY) as (
        episode,
        ledger,
    ):
        old = _approve(ledger, episode)
        _build(ledger, "chunk-2", RETAINED)
        _build(ledger, "chunk-3", RELEASED)
        _build(ledger, "chunk-4")
        revised = old.model_copy(
            update={
                "scope": ["gateway"],
                "sentence_ids": [RETAINED, "9999-1-s04"],
                "rendering": "ağ geçidi" if changed else old.rendering,
            }
        )
        event = _revise(ledger, 1, revised, release=True)

        assert event.payload["data"]["version"]["released_sentence_ids"] == [RELEASED]
        node = next(
            node
            for node in event.payload["@graph"]
            if node["@id"] == version_iri("D1", 2)
        )
        assert node[f"{NAMESPACE}releasedSentenceId"] == [RELEASED]
        state = ledger.snapshot()
        assert state.stale_chunks == (
            {"chunk-2", "chunk-4"} if changed else {"chunk-4"}
        )
        assert len(state.tombstones) == int(changed)
        assert not ledger.is_tombstoned(old.rendering, "network", sentence_id=RELEASED)
        assert (
            ledger.is_tombstoned(old.rendering, "gateway", sentence_id=RETAINED)
            is changed
        )
        assert (
            bool(
                ledger.revision_hints(
                    [ORIGINAL],
                    use_sites=[
                        DecisionUse(ref=ORIGINAL, sentence_id=RELEASED),
                        DecisionUse(ref=ORIGINAL, sentence_id=RETAINED),
                    ],
                )
            )
            is changed
        )

        sentence = next(row for row in episode.source if row.id == RELEASED)
        output = ChunkOutput(
            sentences=[Translation(sentence_id=RELEASED, text=old.rendering)]
        )
        gate = gate_chunk(
            ledger,
            WORKER,
            "chunk-3",
            ChunkInput(3, (sentence,)),
            build_number=1,
            checker=Checker(),
            load_output=lambda _: output,
        )
        assert GateDecision.model_validate(gate.payload["data"]).accepted
        state = ledger.snapshot()
        assert ledger.verify() is None
        assert ledger.rebuild() == state

    with open_run_ledger(path, ledger_path, "run", authority=POLICY) as (_, reopened):
        assert reopened.snapshot() == state


def test_release_requires_explicit_narrowing_in_a_principal_revision(tmp_path):
    path = tmp_path / "episode"
    public_episode(path, scope_keys=["gateway"])
    with open_run_ledger(path, tmp_path / "run.sqlite", "run", authority=POLICY) as (
        episode,
        ledger,
    ):
        old = _approve(ledger, episode)
        assert (
            "released_sentence_ids"
            not in ledger.history()[0].payload["data"]["version"]
        )
        with pytest.raises(ValueError, match="strict narrowing"):
            _revise(ledger, 1, old, release=True)
        narrowed = old.model_copy(update={"sentence_ids": [RETAINED]})
        with pytest.raises(AuthorityError, match="binding principal revision"):
            ledger.transition(
                "Superseded",
                CLIENT,
                "D1",
                1,
                narrowed,
                "Change the scope",
                approval=APPROVAL,
                release_removed_sites=True,
            )
        assert ledger.snapshot().ledger_version == 1


@pytest.mark.parametrize("earlier_invalidation", [False, True])
def test_release_history_preserves_older_invalidations_and_survives_later_revisions(
    tmp_path, earlier_invalidation
):
    path = tmp_path / "episode"
    public_episode(path, scope_keys=["gateway"])
    with open_run_ledger(path, tmp_path / "run.sqlite", "run", authority=POLICY) as (
        episode,
        ledger,
    ):
        old = _approve(ledger, episode)
        _build(ledger, "chunk-3", RELEASED)
        narrowed = old.model_copy(update={"sentence_ids": [RETAINED, "9999-1-s04"]})
        if earlier_invalidation:
            _revise(ledger, 1, old.model_copy(update={"rendering": "ağ geçidi"}))
        else:
            _revise(ledger, 1, narrowed, release=True)
        _revise(ledger, 2, old)
        _revise(ledger, 3, narrowed, release=True)
        last = _revise(
            ledger, 4, narrowed.model_copy(update={"rendering": "yeni terim"})
        )

        assert "released_sentence_ids" not in last.payload["data"]["version"]
        use = DecisionUse(ref=ORIGINAL, sentence_id=RELEASED)
        assert (
            bool(ledger.revision_hints([ORIGINAL], use_sites=[use]))
            is earlier_invalidation
        )
        assert ("chunk-3" in ledger.snapshot().stale_chunks) is earlier_invalidation
        assert ledger.verify() is None


@pytest.mark.filterwarnings(
    "ignore:Dataset.default_context is deprecated:DeprecationWarning:rdflib"
)
@pytest.mark.parametrize("prior_change", [False, True])
def test_released_sites_survive_semantic_replay_and_history_queries(
    tmp_path, prior_change
):
    from analysis.semantic.data import export, load
    from analysis.semantic.faults import replay_store
    from analysis.semantic.lifecycle import inspect
    from analysis.semantic.questions import python_answers, sparql_answers
    from analysis.semantic.shadow import compare

    path = tmp_path / "episode"
    public_episode(path, scope_keys=["gateway"], release_removed_sites=True)
    with open_run_ledger(path, tmp_path / "ledger.sqlite", "run", authority=POLICY) as (
        episode,
        ledger,
    ):
        old = _approve(ledger, episode)
        _build(ledger, "chunk-2", RETAINED)
        _build(ledger, "chunk-3", RELEASED)
        _build(ledger, "chunk-4")
        if prior_change:
            _revise(ledger, 1, old.model_copy(update={"rendering": "geçit"}))
        narrowed = old.model_copy(
            update={
                "sentence_ids": [RETAINED, "9999-1-s04"],
                "rendering": "ağ geçidi",
                "scope": ["gateway"],
            }
        )
        _revise(ledger, 1 + prior_change, narrowed, release=True)
        _revise(
            ledger,
            2 + prior_change,
            narrowed.model_copy(update={"rendering": "değişiklik"}),
        )
        ledger.check_builds(
            WORKER, {"chunk-2": 1, "chunk-3": 1, "chunk-4": 1}, evaluate=lambda *_: []
        )
    archive = load(tmp_path, path)
    dataset = export(archive)
    assert inspect(dataset)["conforms"]
    expected = python_answers(archive, "CQ3")
    assert len(expected) == (9 if prior_change else 4)
    assert sparql_answers(dataset, "CQ3") == expected
    checks = compare(archive, dataset)
    assert len(checks) == 3 and all(row["agreement"] for row in checks)
    events = [e.model_dump(mode="json") for e in archive.events]
    replay_store(archive, events)
    release = next(
        e["payload"]["data"]["version"]
        for e in events
        if e["new_version"] == 2 + prior_change
    )
    release["released_sentence_ids"] = [RETAINED]
    with pytest.raises(ValueError, match="released sites differ"):
        replay_store(archive, events)
    events[0]["payload"]["data"]["version"]["released_sentence_ids"] = [RELEASED]
    with pytest.raises(ValueError, match="only a revision"):
        replay_store(archive, events)
