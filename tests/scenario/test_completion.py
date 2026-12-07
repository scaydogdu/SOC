import json
import shutil

import pytest

from eval.completion import completion_report, main
from soc.orchestrator.prompts import digest
from tests.scenario.test_all_seed_evaluation import TOY, chunk_output, make_journal, run


@pytest.fixture
def public(tmp_path):
    directory = tmp_path / "public"
    directory.mkdir()
    for name in ("source.jsonl", "brief.yaml", "events.yaml"):
        shutil.copyfile(TOY / name, directory / name)
    return directory


def _bytes(directory):
    return {
        path.name: path.read_bytes()
        for path in directory.iterdir()
        if path.is_file() and not path.name.endswith(("-wal", "-shm"))
    }


@pytest.mark.parametrize(
    "status",
    ["completed", "blocked", "failed", "budget_exhausted", "unverified", "running"],
)
def test_completion_keeps_recorded_status_separate_from_full_output_coverage(
    tmp_path, public, status
):
    directory = run(tmp_path / "run", public, status)
    before = _bytes(directory)
    report = completion_report(public, directory)
    assert report["reported_status"] == status
    assert report["reported_completed"] == (status == "completed")
    assert report["output_complete"] and report["completion_claim_consistent"]
    assert report["scheduled_chunks"] == report["complete_chunks"] == 4
    assert report["scheduled_sentences"] == report["nonblank_sentences"] == 8
    assert report["sentence_coverage"] == 1
    assert report["missing_sentences"] == report["blank_sentences"] == 0
    assert report["candidate_source"] == "published"
    assert _bytes(directory) == before


def test_completion_hand_counts_blank_missing_and_absent_chunks_without_dropping_work(
    tmp_path, public
):
    directory = run(tmp_path / "run", public, "completed", omit=(3,))
    path = directory / "final_chunks.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    rows[0]["sentences"] = []
    rows[1]["sentences"] = [dict(sentence_id="9999-1-s03", text=" \n\t")]
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    report = completion_report(public, directory)
    assert report["reported_completed"]
    assert not report["output_complete"] and not report["completion_claim_consistent"]
    assert report["retained_chunks"] == 3 and report["complete_chunks"] == 1
    assert report["nonblank_sentences"] == 2
    assert report["blank_sentences"] == 1 and report["missing_sentences"] == 5
    assert report["scheduled_sentences"] == 8 and report["sentence_coverage"] == 0.25
    assert report["chunks"][1]["blank_sentence_ids"] == ["9999-1-s03"]
    assert report["chunks"][1]["missing_sentence_ids"] == ["9999-1-s04"]
    assert not report["chunks"][2]["retained"]
    previous_hash = report["snapshot_sha256"]
    rows[-1]["sentences"][0]["text"] = "Changed retained output"
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    assert completion_report(public, directory)["snapshot_sha256"] != previous_hash


def test_completion_recovers_rag_checkpoint_and_respects_active_run_lock(
    tmp_path, public
):
    from soc.orchestrator.journal import run_lock

    directory = run(tmp_path / "run", public, "running", omit=(1, 2, 3, 4))
    make_journal(directory, public)
    before = _bytes(directory)
    report = completion_report(public, directory)
    assert report["candidate_source"] == "journal"
    assert report["complete_chunks"] == 1 and report["nonblank_sentences"] == 2
    assert report["missing_sentences"] == 6 and report["sentence_coverage"] == 0.25
    assert not report["output_complete"]
    assert _bytes(directory) == before
    with run_lock(directory), pytest.raises(ValueError, match="active run"):
        completion_report(public, directory)


def test_completion_recovers_soc_checkpoint_and_refuses_changed_output(
    tmp_path, public
):
    from soc.ledger.models import ChunkBuilt
    from soc.orchestrator.ledger import open_run_ledger
    from tests.scenario.test_ledger_checks import POLICY, WORKER

    directory = run(tmp_path / "run", public, "running", omit=(1, 2, 3, 4))
    output = chunk_output(public).model_dump_json()
    ref = digest(output)
    artifact = directory / f"output-{ref}.json"
    artifact.write_text(output)
    with open_run_ledger(
        public, directory / "ledger.sqlite", directory.name, authority=POLICY
    ) as (_, ledger):
        ledger.record(
            WORKER,
            ChunkBuilt(ledger_version=0, uses=[], decisions={}, output_ref=ref),
            chunk_id="chunk-1",
        )
    before = _bytes(directory)
    report = completion_report(public, directory)
    assert report["candidate_source"] == "ledger"
    assert report["complete_chunks"] == 1 and report["missing_sentences"] == 6
    assert _bytes(directory) == before
    artifact.write_text(output + " ")
    with pytest.raises(ValueError, match="reference"):
        completion_report(public, directory)


def test_completion_cli_keeps_empty_stopped_runs_and_checks_episode_binding(
    tmp_path, public, monkeypatch, capsys
):
    directory = run(tmp_path / "run", public, "budget_exhausted", omit=(1, 2, 3, 4))
    monkeypatch.setattr("sys.argv", ["completion", str(public), str(directory)])
    main()
    report = json.loads(capsys.readouterr().out)
    assert report["missing_sentences"] == 8 and report["sentence_coverage"] == 0
    assert report["complete_chunks"] == 0 and not report["reported_completed"]
    assert report["completion_claim_consistent"] and report["descriptive_only"]
    metadata = json.loads((directory / "run.json").read_text())
    metadata["episode_sha256"] = "0" * 64
    (directory / "run.json").write_text(json.dumps(metadata))
    with pytest.raises(ValueError, match="binding"):
        main()
    assert capsys.readouterr().out == ""
