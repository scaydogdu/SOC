import pytest

from eval.metrics import (
    CallAccounting,
    CaptureAssessment,
    GateAssessment,
    LostUseAssessment,
    MetricEvidence,
    ResolutionAssessment,
    audit_metrics,
    delivery_losses,
    main,
    resume_costs,
)
from soc.episode import load_runtime
from soc.ledger.models import (
    ChunkBuilt,
    DecisionCaptured,
    DecisionDeclared,
    FlagRaised,
    FlagResolved,
    GateFinding,
    ParticipantRebound,
    PrincipalAnswered,
    ResolutionBallot,
    ResolutionTrace,
    VersionRef,
)
from soc.ledger.read_only import read_events
from soc.orchestrator.ledger import open_run_ledger
from soc.orchestrator.prompts import digest
from tests.scenario.test_ledger_checks import CLIENT, POLICY, TOY, WORKER, _ratify


def _corpus(root):
    path = root / "ledger.sqlite"
    with open_run_ledger(TOY, path, "toy", authority=POLICY) as (episode, ledger):
        _ratify(ledger, "term", "erişim jetonu")
        ref = VersionRef(commitment_id="term", version=1)
        captures = ledger.capture_draft(
            WORKER,
            "chunk-1",
            lambda _: [
                DecisionCaptured(
                    ref=ref,
                    sentence_id="9999-1-s01",
                    excerpt="erişim jetonu",
                    start=0,
                    end=13,
                ),
                DecisionCaptured(
                    ref=ref,
                    sentence_id="9999-1-s02",
                    excerpt="erişim jetonu",
                    start=0,
                    end=13,
                ),
                DecisionDeclared(ref=ref, sentence_id="9999-1-s03", verified=False),
                DecisionDeclared(ref=ref, sentence_id="9999-1-s04", verified=True),
            ],
        )
        ledger.record(
            WORKER,
            ChunkBuilt(
                ledger_version=ledger.snapshot().ledger_version,
                uses=[],
                decisions={},
                output_ref="output",
            ),
            chunk_id="chunk-1",
        )
        rejected = ledger.check_builds(
            WORKER,
            {"chunk-1": 1},
            evaluate=lambda *_: [
                GateFinding(rule="numbers", detail="Missing 3", outcome="block"),
                GateFinding(
                    rule="term", detail="Advisory phrase missing", outcome="warning"
                ),
            ],
        )[0]
        accepted = ledger.check_builds(WORKER, {"chunk-1": 1}, evaluate=lambda *_: [])[
            0
        ]
        ledger.record(
            WORKER,
            FlagRaised(
                flag_id="term-flag", sentence_id="9999-1-s01", reason="Different terms"
            ),
            chunk_id="chunk-1",
        )
        resolution = ledger.record(
            WORKER,
            FlagResolved(
                flag_id="term-flag",
                trace=ResolutionTrace(
                    sentence_id="9999-1-s01",
                    decision_kind="term",
                    required="QUORUM",
                    consistency="QUORUM",
                    rendering="wrong term",
                    approvers=["b", "c"],
                    ballots=[
                        ResolutionBallot(voter="a", choice="first"),
                        ResolutionBallot(voter="b", choice="second"),
                        ResolutionBallot(voter="c", choice="second"),
                    ],
                ),
            ),
            chunk_id="chunk-1",
        )
        ledger.record(
            CLIENT,
            PrincipalAnswered(question_id="one", answer="Use the brief"),
            chunk_id="chunk-1",
        )
        evidence = MetricEvidence(
            definition_id="hand-count-fixture-v1",
            assessor="independent-author",
            run_id="toy",
            head_hash=ledger.history()[-1].hash,
            gates=[
                GateAssessment(sequence=rejected.seq, compliant=True),
                GateAssessment(sequence=accepted.seq, compliant=False),
            ],
            capture=[
                CaptureAssessment(sequence=event.seq, undeclared_choice=truth)
                for event, truth in zip(
                    captures, [True, False, True, False], strict=True
                )
            ],
            resolutions=[
                ResolutionAssessment(
                    sequence=resolution.seq,
                    correct_rendering="right term",
                    correct_voters=["a"],
                )
            ],
        )
    return read_events(path, episode), evidence, path


def test_metrics_match_hand_count_and_read_only_artifacts(tmp_path):
    recorded, evidence, path = _corpus(tmp_path)
    before = path.read_bytes()
    report = audit_metrics(recorded, evidence)
    assert report["counts"] == {
        "chunks_built": 1,
        "builds": 1,
        "repair_builds": 0,
        "gate_verdicts": 2,
        "rejected_verdicts": 1,
        "check_findings": 2,
        "warning_findings": 1,
        "unresolved_findings": 0,
        "silent_decision_records": 2,
        "manifest_records": 2,
        "resolved_flags": 1,
        "rendering_changes": 0,
        "principal_burden": 1,
        "model_changes": {},
    }
    independent = report["independent_assessments"]
    for metric in (
        "false_blocks",
        "accepted_noncompliant",
        "lone_correct_readings_lost",
    ):
        assert independent[metric] == {"numerator": 1, "denominator": 1, "rate": 1.0}
    assert independent["capture_precision"]["rate"] == 0.5
    assert independent["capture_recall_within_assessed_records"]["rate"] == 0.5
    assert independent["capture_confusion"] == dict(
        true_positive=1, false_positive=1, false_negative=1, true_negative=1
    )
    assert independent["resolution_accuracy"]["rate"] == 0.0
    assert all(row["rate"] == 1.0 for row in independent["coverage"].values())
    assert audit_metrics(recorded)["independent_assessments"] is None
    assert path.read_bytes() == before


def test_metric_labels_cannot_silently_bind_to_another_context(tmp_path):
    recorded, evidence, _ = _corpus(tmp_path)
    with pytest.raises(ValueError, match="recorded ledger"):
        audit_metrics(recorded, evidence.model_copy(update={"head_hash": "other"}))
    with pytest.raises(ValueError, match="duplicate"):
        audit_metrics(
            recorded, evidence.model_copy(update={"gates": evidence.gates * 2})
        )
    with pytest.raises(ValueError, match="required event"):
        audit_metrics(
            recorded,
            evidence.model_copy(
                update={
                    "gates": [
                        GateAssessment(
                            sequence=evidence.resolutions[0].sequence, compliant=True
                        )
                    ]
                }
            ),
        )
    wrong = evidence.resolutions[0].model_copy(
        update={"correct_voters": ["unrecorded"]}
    )
    with pytest.raises(ValueError, match="recorded ballot"):
        audit_metrics(recorded, evidence.model_copy(update={"resolutions": [wrong]}))
    partial = audit_metrics(
        recorded, evidence.model_copy(update={"capture": [], "gates": []})
    )
    assert partial["independent_assessments"]["false_blocks"]["rate"] is None
    assert partial["independent_assessments"]["capture_precision"]["rate"] is None
    assert (
        partial["independent_assessments"]["coverage"]["capture_records"]["rate"] == 0
    )


def test_metric_cli_and_empty_counts(tmp_path, monkeypatch, capsys):
    import json

    recorded, evidence, path = _corpus(tmp_path)
    labels = tmp_path / "labels.json"
    labels.write_text(evidence.model_dump_json())
    monkeypatch.setattr(
        "sys.argv", ["metrics", str(TOY), str(path), "--evidence", str(labels)]
    )
    main()
    assert json.loads(capsys.readouterr().out) == audit_metrics(recorded, evidence)
    monkeypatch.setattr("sys.argv", ["metrics", str(TOY), str(path)])
    main()
    assert json.loads(capsys.readouterr().out)["independent_assessments"] is None
    empty_path = tmp_path / "empty.sqlite"
    with open_run_ledger(TOY, empty_path, "empty", authority=POLICY):
        pass
    report = audit_metrics(read_events(empty_path, load_runtime(TOY)))
    assert report["counts"]["builds"] == 0 and report["head_hash"] == ""


def test_metric_changes_and_independent_correct_resolution(tmp_path):
    recorded, evidence, path = _corpus(tmp_path)
    with open_run_ledger(TOY, path, "toy", authority=POLICY) as (episode, ledger):
        ledger.record(
            WORKER,
            FlagRaised(flag_id="unresolved", sentence_id="9999-1-s01", reason="Open"),
            chunk_id="chunk-1",
        )
        no_trace = ledger.record(
            WORKER, FlagResolved(flag_id="unresolved"), chunk_id="chunk-1"
        )
        successor = WORKER.model_copy(update={"model": "small"})
        ledger.record(
            successor,
            ParticipantRebound(
                predecessor=WORKER,
                successor=successor,
                ledger_version=ledger.snapshot().ledger_version,
                reason="replacement",
            ),
        )
        evidence = evidence.model_copy(update={"head_hash": ledger.history()[-1].hash})
    updated = read_events(path, episode)
    report = audit_metrics(updated, evidence)
    assert report["counts"]["model_changes"] == {"ParticipantRebound": 1}
    correct = evidence.resolutions[0].model_copy(
        update={"correct_rendering": "wrong term", "correct_voters": ["b", "c"]}
    )
    report = audit_metrics(
        updated, evidence.model_copy(update={"resolutions": [correct]})
    )
    assert report["independent_assessments"]["resolution_accuracy"]["rate"] == 1.0
    assert (
        report["independent_assessments"]["lone_correct_readings_lost"]["rate"] is None
    )
    with pytest.raises(ValueError, match="completed resolution trace"):
        audit_metrics(
            updated,
            evidence.model_copy(
                update={
                    "resolutions": [
                        correct.model_copy(update={"sequence": no_trace.seq})
                    ]
                }
            ),
        )


def test_resume_costs_count_physical_retries_without_duplicating_summaries(
    tmp_path, monkeypatch, capsys
):
    import gzip
    import json

    def call(call_id, attempt=1, source="provider"):
        return CallAccounting(
            run_id="toy",
            call_id=call_id,
            attempt=attempt,
            source=source,
            input_tokens=10,
            output_tokens=2,
            estimated_cost_usd=0.01,
            latency_seconds=0.5,
        )

    calls = [
        call("chunk-1/r0/draft/executor"),
        call("chunk-1/r0/draft/executor", attempt=2),
        call("chunk-1/r0/draft/executor", attempt=None),
        call("chunk-1/r1/draft/peer"),
        call("chunk-3/r0/draft/executor"),
        call("chunk-3-round-1"),
        call("meaning/global"),
        call("chunk-4/r0/draft/executor", attempt=None, source="cache"),
    ]
    report = resume_costs(calls, run_id="toy", boundary=2)
    assert report["physical"] == {
        "physical_attempts": 6,
        "input_tokens": 60,
        "output_tokens": 12,
        "estimated_cost_usd": pytest.approx(0.06),
        "summed_latency_seconds": 3,
    }
    assert report["before"]["physical_attempts"] == 3
    assert report["after"]["physical_attempts"] == 2
    assert (
        report["unattributed"]["physical_attempts"] == 1 and report["cache_hits"] == 1
    )
    assert [(row["chunk"], row["repair_rounds"]) for row in report["chunks"]] == [
        (1, 1),
        (3, 1),
    ]
    zero_base = resume_costs(
        [call("chunk-0/r0/draft/executor")], run_id="toy", boundary=2, chunk_id_base=0
    )
    assert zero_base["chunks"][0]["chunk"] == 1
    for overrides in ({"boundary": 0}, {"run_id": "other"}):
        with pytest.raises(ValueError):
            resume_costs(calls, **({"run_id": "toy", "boundary": 2} | overrides))
    with pytest.raises(ValueError, match="provider source"):
        resume_costs([call("chunk-1/r0/a", source="cache")], run_id="toy", boundary=2)
    with pytest.raises(ValueError, match="invalid chunk"):
        resume_costs([call("chunk-0/r0/a")], run_id="toy", boundary=2)

    recorded, _, path = _corpus(tmp_path)
    log = tmp_path / "calls.jsonl.gz"
    with gzip.open(log, "wt") as stream:
        stream.write("\n".join(row.model_dump_json() for row in calls))
    monkeypatch.setattr(
        "sys.argv", ["metrics", str(TOY), str(path), "--calls", str(log)]
    )
    main()
    assert json.loads(capsys.readouterr().out)["resume_costs"] == report


def test_lost_uses_require_independent_labels_and_exact_prompt_versions(
    tmp_path, monkeypatch, capsys
):
    import json

    recorded, evidence, path = _corpus(tmp_path)
    call_id = "chunk-1/r0/draft/executor"
    first = LostUseAssessment(
        gate_sequence=evidence.gates[0].sequence,
        sentence_id="9999-1-s01",
        ref=VersionRef(commitment_id="term", version=1),
        prompt_calls=[call_id],
    )
    absent = first.model_copy(
        update={"ref": VersionRef(commitment_id="term", version=2)}
    )
    unavailable = first.model_copy(
        update={
            "sentence_id": "9999-1-s02",
            "prompt_calls": ["chunk-1/r0/draft/peer"],
        }
    )
    labels = evidence.model_copy(update={"lost_uses": [first, absent, unavailable]})
    prepared = tmp_path / f"triad-prompt-{digest(call_id)}.json"
    prompt = {
        "call_id": call_id,
        "messages": [
            {"role": "system", "content": "Translate"},
            {
                "role": "user",
                "content": json.dumps(
                    {"commitments": [{"ref": first.ref.model_dump()}]}
                ),
            },
        ],
    }
    prepared.write_text(json.dumps(prompt))
    report = delivery_losses(recorded, labels, tmp_path)
    assert (
        report["delivered_and_broken"],
        report["never_delivered"],
        report["unavailable"],
    ) == (1, 1, 1)
    assert report["assessed_losses"] == 3
    for bad, message in [
        ([first, first], "duplicate"),
        ([first.model_copy(update={"gate_sequence": 1})], "chunk gate"),
        (
            [first.model_copy(update={"prompt_calls": ["chunk-2/r0/draft/executor"]})],
            "drafting calls",
        ),
    ]:
        with pytest.raises(ValueError, match=message):
            delivery_losses(
                recorded, labels.model_copy(update={"lost_uses": bad}), tmp_path
            )
    label_file = tmp_path / "labels.json"
    label_file.write_text(labels.model_dump_json())
    monkeypatch.setattr(
        "sys.argv", ["metrics", str(TOY), str(path), "--evidence", str(label_file)]
    )
    main()
    assert json.loads(capsys.readouterr().out)["delivery_losses"] == report

    # A reference delivered only in either successor handover still counts.
    # Full version records contain extra fields, unlike a direct VersionRef.
    for replacement in (False, True):
        task = {"commitments": []}
        handover = {"commitments": [{**first.ref.model_dump(), "rendering": "terim"}]}
        body = (
            {"task": task, "replacement_handover": handover}
            if replacement
            else {**task, "handover": handover}
        )
        prompt["messages"][1]["content"] = json.dumps(body)
        prepared.write_text(json.dumps(prompt))
        assert delivery_losses(recorded, labels, tmp_path) == report

    # Unstructured mentions do not establish delivery of an applicable version.
    prompt["messages"][1]["content"] = json.dumps(
        {"task": {"commitments": [], "previous": first.ref.model_dump()}}
    )
    prepared.write_text(json.dumps(prompt))
    assert delivery_losses(recorded, labels, tmp_path)["never_delivered"] == 2
    prepared.write_text(json.dumps({**prompt, "call_id": "another"}))
    with pytest.raises(ValueError, match="call identity"):
        delivery_losses(recorded, labels, tmp_path)
