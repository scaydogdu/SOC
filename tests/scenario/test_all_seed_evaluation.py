import json
import shutil
from hashlib import sha256
from pathlib import Path

import pytest

from eval.scoring import Assessment, evaluate, prepare
from soc.episode import load_runtime
from soc.orchestrator.prompts import digest

TOY = Path(__file__).parents[2] / "data/episodes/toy"


def episode(directory):
    shutil.copytree(TOY, directory)
    seeds = [
        dict(
            id="source",
            type="force",
            sentence_ids=["9999-1-s03"],
            expected_answer="EXPECTED_ANSWER_CANARY",
            correctness="source_fidelity",
        ),
        dict(
            id="preference",
            type="wording",
            sentence_ids=["9999-1-s01"],
            expected_answer="PREFERENCE_CANARY",
            correctness="client_preference",
        ),
        dict(
            id="continuity",
            type="reuse",
            sentence_ids=["9999-2-s01"],
            expected_answer="CONTINUITY_CANARY",
            correctness="commitment_continuity",
        ),
    ]
    (directory / "seeds.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in seeds)
    )
    manifest = json.loads((directory / "manifest.json").read_text())
    manifest["sha256"]["seeds.jsonl"] = sha256(
        (directory / "seeds.jsonl").read_bytes()
    ).hexdigest()
    (directory / "manifest.json").write_text(json.dumps(manifest))
    return directory


def run(directory, public, status="blocked", omit=()):
    directory.mkdir()
    runtime = load_runtime(public)
    (directory / "run.json").write_text(
        json.dumps(
            dict(
                run_id=directory.name,
                condition="CONDITION_CANARY",
                status=status,
                episode_sha256=digest(runtime.model_dump_json()),
            )
        )
    )
    outputs = []
    for chunk, scheduled in enumerate(runtime.events.chunks, 1):
        if chunk not in omit:
            outputs.append(
                dict(
                    chunk=chunk,
                    sentences=[
                        dict(sentence_id=sid, text=f"Translation of {sid}")
                        for sid in scheduled.sentence_ids
                    ],
                )
            )
    (directory / "final_chunks.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in outputs)
    )
    (directory / "final_findings.jsonl").write_text(
        "".join(
            json.dumps(dict(chunk=row["chunk"], findings=[])) + "\n" for row in outputs
        )
    )
    return directory


def judgments(prepared, correct=True):
    return [
        Assessment(
            run_id=prepared.run_id,
            assessor="human",
            item_id=row.id,
            context_sha256=row.context_sha256,
            correct=correct,
        )
        for row in prepared.items
    ]


@pytest.mark.parametrize(
    "status",
    ["completed", "blocked", "unverified", "failed", "budget_exhausted", "running"],
)
def test_all_seed_categories_and_affected_uses_are_scored_even_when_rejected(
    tmp_path, status
):
    public = episode(tmp_path / "episode")
    directory = run(tmp_path / "run", public, status)
    prepared = prepare(public, directory)
    assert len(prepared.items) == 7  # Three seeds plus four annotated continuity uses.
    report = evaluate(prepared, judgments(prepared), assessor="human")
    assert report["seed_scores"]["source_fidelity"]["score"] == 1
    assert report["seed_scores"]["client_preference"]["score"] == 1
    assert report["continuity"]["total"] == 4
    assert report["continuity"]["score"] == (0 if status == "running" else 1)
    assert report["status"] == status
    raw = "\n".join(item.context.model_dump_json() for item in prepared.items)
    for canary in (
        "EXPECTED_ANSWER_CANARY",
        "PREFERENCE_CANARY",
        "CONTINUITY_CANARY",
        "CONDITION_CANARY",
    ):
        assert canary not in raw


def test_missing_work_and_unassessed_items_never_disappear_from_denominators(tmp_path):
    public = episode(tmp_path / "episode")
    prepared = prepare(
        public, run(tmp_path / "run", public, "budget_exhausted", omit=(3, 4))
    )
    report = evaluate(prepared, [], assessor="human")
    assert report["seed_scores"]["source_fidelity"]["unresolved"] == 1
    assert report["seed_scores"]["commitment_continuity"]["missing"] == 1
    assert report["continuity"]["total"] == report["continuity"]["missing"] == 4
    assert report["continuity"]["score"] == 0
    assert not report["assessment_complete"]


def test_judgments_are_bound_to_run_item_assessor_and_exact_candidate_context(tmp_path):
    public = episode(tmp_path / "episode")
    directory = run(tmp_path / "run", public)
    prepared = prepare(public, directory)
    rows = judgments(prepared)
    for updates in (
        {"run_id": "other"},
        {"item_id": "unknown"},
        {"context_sha256": "0" * 64},
        {"assessor": "other"},
    ):
        with pytest.raises(ValueError):
            evaluate(prepared, [rows[0].model_copy(update=updates)], assessor="human")
    with pytest.raises(ValueError, match="duplicate"):
        evaluate(prepared, [rows[0], rows[0]], assessor="human")
    raw = (
        (directory / "final_chunks.jsonl").read_text().replace("Translation", "Changed")
    )
    (directory / "final_chunks.jsonl").write_text(raw)
    with pytest.raises(ValueError, match="context"):
        evaluate(prepare(public, directory), rows, assessor="human")


def chunk_output(public, position=1, prefix="Candidate"):
    from soc.memory import ChunkOutput, Translation

    runtime = load_runtime(public)
    return ChunkOutput(
        sentences=[
            Translation(sentence_id=sid, text=f"{prefix} {sid}")
            for sid in runtime.events.chunks[position - 1].sentence_ids
        ]
    )


def test_read_only_ledger_recovers_unpublished_draft_and_rejects_tampering(tmp_path):
    from soc.ledger.models import ChunkBuilt
    from soc.orchestrator.ledger import open_run_ledger
    from tests.scenario.test_ledger_checks import POLICY, WORKER

    public = episode(tmp_path / "episode")
    directory = run(tmp_path / "run", public, "running", omit=(1, 2, 3, 4))
    native = chunk_output(public)
    raw = native.model_dump_json()
    ref = digest(raw)
    artifact = directory / f"output-{ref}.json"
    artifact.write_text(raw)
    with open_run_ledger(
        public, directory / "ledger.sqlite", directory.name, authority=POLICY
    ) as (_, ledger):
        ledger.record(
            WORKER,
            ChunkBuilt(ledger_version=0, uses=[], decisions={}, output_ref=ref),
            chunk_id="chunk-1",
        )
    before = {
        path.name: path.read_bytes()
        for path in directory.iterdir()
        if path.is_file() and not path.name.endswith(("-wal", "-shm"))
    }
    prepared = prepare(public, directory)
    assert prepared.candidate_source == "ledger"
    assert (
        next(item for item in prepared.items if item.id == "seed:preference")
        .context.sites[0]
        .candidate
        is not None
    )
    assert before == {
        path.name: path.read_bytes()
        for path in directory.iterdir()
        if path.is_file() and not path.name.endswith(("-wal", "-shm"))
    }
    artifact.write_text(raw + " ")
    with pytest.raises(ValueError, match="reference"):
        prepare(public, directory)
    artifact.write_text(raw)
    metadata = json.loads((directory / "run.json").read_text())
    metadata["run_id"] = "other"
    (directory / "run.json").write_text(json.dumps(metadata))
    with pytest.raises(ValueError, match="another run"):
        prepare(public, directory)


def make_journal(directory, public):
    import sqlite3

    from eval.snapshot import DERIVED
    from soc.orchestrator.journal import Attempt, Journal
    from soc.orchestrator.prompts import json_text
    from soc.providers.models import Outcome

    metadata = json.loads((directory / "run.json").read_text())
    manifest = {key: value for key, value in metadata.items() if key not in DERIVED}
    with sqlite3.connect(directory / "journal.sqlite") as db:
        journal = Journal(db, digest(json_text(manifest)))
        for round_number in (0, 2, 1):
            call = f"chunk-1-round-{round_number}"
            journal.prepare(call, "prompt")
            journal.complete(
                call,
                Attempt(
                    outcome=Outcome.OK if round_number != 1 else Outcome.PARSE_FAILED,
                    output=chunk_output(public, prefix=f"Round {round_number}")
                    if round_number != 1
                    else None,
                    input_tokens=0,
                    output_tokens=0,
                    estimated_cost_usd=0,
                ),
            )
        journal.prepare("chunk-2-round-0", "interrupted")


def test_rag_checkpoint_recovers_latest_successful_attempt_and_preserves_failed_work(
    tmp_path,
):
    public = episode(tmp_path / "episode")
    directory = run(tmp_path / "run", public, "running", omit=(1, 2, 3, 4))
    make_journal(directory, public)
    before = (directory / "journal.sqlite").read_bytes()
    prepared = prepare(public, directory)
    assert prepared.candidate_source == "journal"
    assert (
        "Round 2"
        in next(item for item in prepared.items if item.id == "seed:preference")
        .context.sites[0]
        .candidate
    )
    assert (directory / "journal.sqlite").read_bytes() == before
    metadata = json.loads((directory / "run.json").read_text())
    metadata["status"] = "failed"
    (directory / "run.json").write_text(json.dumps(metadata))
    with pytest.raises(ValueError, match="published output"):
        prepare(public, directory)
    (directory / "final_chunks.jsonl").unlink()
    assert prepare(public, directory).status == "failed"
    metadata["condition"] = "changed"
    (directory / "run.json").write_text(json.dumps(metadata))
    with pytest.raises(ValueError, match="binding"):
        prepare(public, directory)


def test_unknown_attempts_and_active_writers_cannot_be_evaluated(tmp_path):
    import sqlite3

    from soc.orchestrator.journal import run_lock

    public = episode(tmp_path / "episode")
    directory = run(tmp_path / "run", public, "running", omit=(1, 2, 3, 4))
    with run_lock(directory):
        with pytest.raises(ValueError, match="active run"):
            prepare(public, directory)
    make_journal(directory, public)
    with sqlite3.connect(directory / "journal.sqlite") as db:
        db.execute("INSERT INTO attempts VALUES ('unknown', 'p', NULL)")
    with pytest.raises(ValueError, match="unknown attempt"):
        prepare(public, directory)


def test_continuity_hold_veto_is_separate_from_independent_quality_and_missing_labels(
    tmp_path,
):
    public = episode(tmp_path / "episode")
    directory = run(tmp_path / "run", public)
    findings = [dict(chunk=i, findings=[]) for i in range(1, 5)]
    findings[2]["findings"] = [
        dict(
            sentence_id="9999-2-s01",
            commitment_id="D1",
            outcome="held",
            strength="must",
        )
    ]
    (directory / "final_findings.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in findings)
    )
    prepared = prepare(public, directory)
    report = evaluate(prepared, judgments(prepared), assessor="human")
    assert report["continuity"]["score"] == 3 / 4
    assert report["seed_scores"]["commitment_continuity"]["unverified"] == 1
    assert report["seed_scores"]["source_fidelity"]["score"] == 1
    assert (
        next(row for row in report["items"] if row["state"] == "unverified")[
            "assessed_correct"
        ]
        is True
    )
    unknown = evaluate(prepared, judgments(prepared, correct=None), assessor="human")
    assert not unknown["assessment_complete"]
    assert unknown["seed_scores"]["source_fidelity"]["unresolved"] == 1
    false = evaluate(prepared, judgments(prepared, correct=False), assessor="human")
    assert false["seed_scores"]["client_preference"]["incorrect"] == 1


def test_planted_runs_are_restored_before_context_preparation_or_scoring(
    tmp_path, monkeypatch
):
    from eval.planted import PlantSession
    from soc.orchestrator.journal import run_lock
    from tests.scenario.test_planted_errors import output, plan

    public = episode(tmp_path / "episode")
    directory = run(tmp_path / "run", public)
    controller = PlantSession(
        tmp_path / "private", directory.name, plan(), public_roots=(public, directory)
    )
    exposed = controller.apply(1, 0, "executor", output())
    metadata = json.loads((directory / "run.json").read_text())
    metadata["draft_intervention"] = controller.fingerprint
    (directory / "run.json").write_text(json.dumps(metadata))
    rows = [
        json.loads(line)
        for line in (directory / "final_chunks.jsonl").read_text().splitlines()
    ]
    rows[0]["sentences"][0] = exposed.sentences[0].model_dump()
    raw = "".join(json.dumps(row) + "\n" for row in rows)
    (directory / "final_chunks.jsonl").write_text(raw)
    with pytest.raises(ValueError, match="private reversion"):
        prepare(public, directory)
    (directory / ".run.lock").touch()
    original_revert = PlantSession.revert

    def locked_reversion(controller, outputs):
        with pytest.raises(RuntimeError, match="another process"):
            with run_lock(directory):
                pass
        return original_revert(controller, outputs)

    monkeypatch.setattr(PlantSession, "revert", locked_reversion)
    prepared = prepare(public, directory, private_plants=tmp_path / "private")
    context = next(
        row for row in prepared.items if row.id == "seed:preference"
    ).context.model_dump_json()
    assert "3 dakika" in context and "4 dakika" not in context
    assert "PRIVATE_PLANT_CANARY" not in context
    assert (directory / "final_chunks.jsonl").read_text() == raw
    metadata["draft_intervention"] = "0" * 64
    (directory / "run.json").write_text(json.dumps(metadata))
    with pytest.raises(ValueError, match="fingerprint"):
        prepare(public, directory, private_plants=tmp_path / "private")
    metadata.pop("draft_intervention")
    (directory / "run.json").write_text(json.dumps(metadata))
    with pytest.raises(ValueError, match="without an intervention"):
        prepare(public, directory, private_plants=tmp_path / "private")


def reseal(public, name, value):
    (public / name).write_text(value)
    manifest = json.loads((public / "manifest.json").read_text())
    manifest["sha256"][name] = sha256((public / name).read_bytes()).hexdigest()
    (public / "manifest.json").write_text(json.dumps(manifest))


def test_empty_categories_and_duplicate_annotations_do_not_inflate_denominators(
    tmp_path,
):
    public = episode(tmp_path / "episode")
    directory = run(tmp_path / "run", public)
    affected = (public / "affected.jsonl").read_text()
    entries = [json.loads(line) for line in affected.splitlines()]
    for row in entries:
        row["repair"] *= 2
        row["apply"] *= 2
    reseal(public, "affected.jsonl", "".join(json.dumps(row) + "\n" for row in entries))
    reseal(public, "seeds.jsonl", "")
    prepared = prepare(public, directory)
    assert len(prepared.items) == 4
    report = evaluate(prepared, judgments(prepared, False), assessor="human")
    assert all(summary["score"] is None for summary in report["seed_scores"].values())
    assert report["continuity"]["total"] == report["continuity"]["incorrect"] == 4


@pytest.mark.parametrize(
    "change", ["duplicate", "empty_id", "empty_sites", "duplicate_sites"]
)
def test_malformed_seed_inventory_is_refused(tmp_path, change):
    public = episode(tmp_path / "episode")
    directory = run(tmp_path / "run", public)
    seeds = [
        json.loads(line) for line in (public / "seeds.jsonl").read_text().splitlines()
    ]
    if change == "duplicate":
        seeds.append(seeds[0])
    elif change == "empty_id":
        seeds[0]["id"] = " "
    elif change == "empty_sites":
        seeds[0]["sentence_ids"] = []
    else:
        seeds[0]["sentence_ids"] *= 2
    reseal(public, "seeds.jsonl", "".join(json.dumps(row) + "\n" for row in seeds))
    with pytest.raises(ValueError):
        prepare(public, directory)


def test_snapshot_metadata_output_and_findings_are_checked_before_assessment(tmp_path):
    public = episode(tmp_path / "episode")
    directory = run(tmp_path / "run", public)
    metadata_path = directory / "run.json"
    original = metadata_path.read_text()
    for updates in (
        {"status": "unrecognized"},
        {"run_id": ""},
        {"episode_sha256": "0" * 64},
    ):
        metadata_path.write_text(json.dumps(json.loads(original) | updates))
        with pytest.raises(ValueError):
            prepare(public, directory)
    metadata_path.write_text(original)
    outputs = directory / "final_chunks.jsonl"
    before = outputs.read_text()
    for change in ("chunk", "duplicate", "misplaced"):
        rows = [json.loads(line) for line in before.splitlines()]
        if change == "chunk":
            rows[0]["chunk"] = 99
        elif change == "duplicate":
            rows[0]["sentences"] *= 2
        else:
            rows[0]["sentences"][0]["sentence_id"] = "9999-2-s04"
        outputs.write_text("".join(json.dumps(row) + "\n" for row in rows))
        with pytest.raises(ValueError):
            prepare(public, directory)
    outputs.write_text(before)
    findings = directory / "final_findings.jsonl"
    for text in ('{"chunk":99,"findings":[]}\n', '{"chunk":1,"findings":[]}\n' * 2):
        findings.write_text(text)
        with pytest.raises(ValueError, match="findings"):
            prepare(public, directory)
    findings.unlink()
    prepared = prepare(public, directory)
    assert (
        evaluate(prepared, judgments(prepared), assessor="human")["continuity"][
            "unverified"
        ]
        == 4
    )


def test_legacy_build_without_a_bound_output_reference_is_not_silently_scored(tmp_path):
    from soc.ledger.models import ChunkBuilt
    from soc.orchestrator.ledger import open_run_ledger
    from tests.scenario.test_ledger_checks import POLICY, WORKER

    public = episode(tmp_path / "episode")
    directory = run(tmp_path / "run", public, "running", omit=(1, 2, 3, 4))
    with open_run_ledger(
        public, directory / "ledger.sqlite", directory.name, authority=POLICY
    ) as (_, ledger):
        ledger.record(
            WORKER,
            ChunkBuilt(
                ledger_version=0, uses=[], decisions={}, output_ref="legacy-reference"
            ),
            chunk_id="chunk-1",
        )
    with pytest.raises(ValueError, match="reference"):
        prepare(public, directory)


def test_cli_scores_all_requested_runs_and_refuses_unknown_or_duplicate_runs(
    tmp_path, monkeypatch, capsys
):
    from eval.scoring import main

    public = episode(tmp_path / "episode")
    first = run(tmp_path / "first", public, "blocked")
    second = run(tmp_path / "second", public, "failed")
    assessments = tmp_path / "assessments.jsonl"
    records = judgments(prepare(public, first)) + judgments(
        prepare(public, second), False
    )
    assessments.write_text("".join(row.model_dump_json() + "\n" for row in records))
    args = [
        "scoring",
        str(public),
        str(first),
        str(second),
        "--assessor",
        "human",
        "--assessments",
        str(assessments),
        "--contexts",
    ]
    monkeypatch.setattr("sys.argv", args)
    main()
    result = json.loads(capsys.readouterr().out)
    assert [
        row["seed_scores"]["source_fidelity"]["score"] for row in result["runs"]
    ] == [1, 0]
    assert "CONDITION_CANARY" not in json.dumps(result["contexts"])
    assert "EXPECTED_ANSWER_CANARY" not in json.dumps(result)
    monkeypatch.setattr(
        "sys.argv", ["scoring", str(public), str(first), "--assessor", "human"]
    )
    main()
    assert (
        json.loads(capsys.readouterr().out)["runs"][0]["seed_scores"][
            "source_fidelity"
        ]["unresolved"]
        == 1
    )
    monkeypatch.setattr(
        "sys.argv", args + ["--private-plants", str(tmp_path / "private")]
    )
    with pytest.raises(SystemExit):
        main()
    monkeypatch.setattr("sys.argv", args)
    assessments.write_text(
        records[0].model_copy(update={"run_id": "unknown"}).model_dump_json() + "\n"
    )
    with pytest.raises(ValueError, match="outside"):
        main()
    data = json.loads((second / "run.json").read_text())
    data["run_id"] = first.name
    (second / "run.json").write_text(json.dumps(data))
    with pytest.raises(ValueError, match="unique"):
        main()


def test_existing_recorded_rag_run_uses_its_real_manifest_and_journal(tmp_path):
    from soc.providers.fake import ScriptedProvider
    from tests.scenario.test_runner import SCRIPT, TOY
    from tests.scenario.test_runner import run as record_run

    directory = tmp_path / "recorded"
    result = record_run(
        directory, tmp_path / "cache.sqlite", fake=ScriptedProvider(SCRIPT)
    )
    prepared = prepare(TOY, directory)
    assert prepared.candidate_source == "journal" and prepared.status == result.status
    assert len(prepared.items) == 5
    # Passing runtime checks are not independent correctness assessments.
    report = evaluate(prepared, [], assessor="human")
    assert report["seed_scores"]["source_fidelity"]["unresolved"] == 1
    assert report["continuity"]["total"] == 4
