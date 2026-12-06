"""Audit runtime counts and independently assessed cooperation outcomes."""

import argparse
import gzip
import json
import re
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from soc.episode import NonBlank, Record, load_runtime
from soc.ledger.models import (
    ChunkBuilt,
    DecisionCaptured,
    DecisionDeclared,
    DecisionUse,
    Event,
    FlagResolved,
    GateDecision,
    PrincipalAnswered,
    VersionChange,
)
from soc.ledger.read_only import RecordedLedger, read_events
from soc.orchestrator.prompts import digest


class GateAssessment(Record):
    sequence: int = Field(gt=0)
    compliant: bool


class CaptureAssessment(Record):
    sequence: int = Field(gt=0)
    undeclared_choice: bool


class ResolutionAssessment(Record):
    sequence: int = Field(gt=0)
    correct_rendering: NonBlank
    correct_voters: list[NonBlank]


class LostUseAssessment(DecisionUse):
    gate_sequence: int = Field(gt=0)
    prompt_calls: list[NonBlank] = Field(min_length=1)


class MetricEvidence(Record):
    """Independent labels bound to the exact audited ledger, including its head."""

    definition_id: NonBlank
    assessor: NonBlank
    run_id: NonBlank
    head_hash: NonBlank
    gates: list[GateAssessment] = Field(default_factory=list)
    capture: list[CaptureAssessment] = Field(default_factory=list)
    resolutions: list[ResolutionAssessment] = Field(default_factory=list)
    lost_uses: list[LostUseAssessment] = Field(default_factory=list)


def delivery_losses(
    ledger: RecordedLedger, evidence: MetricEvidence, directory: Path
) -> dict[str, object]:
    """Look for exact-version delivery in the retained prompts of assessed losses."""
    audit_metrics(ledger, evidence)
    events = [Event.model_validate(row) for row in ledger.events]
    by_sequence = {event.seq: event for event in events}
    seen: set[tuple[int, str, int, str]] = set()
    results = []
    for use in evidence.lost_uses:
        key = (
            use.gate_sequence,
            use.ref.commitment_id,
            use.ref.version,
            use.sentence_id,
        )
        if key in seen:
            raise ValueError("duplicate independently assessed lost use")
        seen.add(key)
        event = by_sequence.get(use.gate_sequence)
        if event is None or event.type != "GateDecision" or event.chunk_id is None:
            raise ValueError("lost use must identify a recorded chunk gate")
        available = delivered = 0
        for call_id in use.prompt_calls:
            if (
                not call_id.startswith(f"{event.chunk_id}/r")
                or "/draft/" not in call_id
            ):
                raise ValueError("lost use must identify drafting calls for its chunk")
            prompt_path = directory / f"triad-prompt-{digest(call_id)}.json"
            if not prompt_path.is_file():
                continue
            prompt = json.loads(prompt_path.read_text(encoding="utf-8"))
            if prompt.get("call_id") != call_id:
                raise ValueError("retained prompt differs from its call identity")
            messages = prompt["messages"]
            body = json.loads(messages[1]["content"])
            task = body.get("task", body)
            refs = [row["ref"] for row in task["commitments"]]
            # Scheduled and sanction-triggered successors also receive full
            # commitment versions in their structured handover context.
            for handover in (
                task.get("handover"),
                body.get("replacement_handover"),
            ):
                if handover is not None:
                    refs.extend(
                        {
                            "commitment_id": row["commitment_id"],
                            "version": row["version"],
                        }
                        for row in handover["commitments"]
                    )
            available += 1
            delivered += use.ref.model_dump() in refs
        status = (
            "delivered_and_broken"
            if delivered
            else "never_delivered"
            if available == len(use.prompt_calls)
            else "unavailable"
        )
        results.append({**use.model_dump(mode="json"), "status": status})
    counts = Counter(row["status"] for row in results)
    return {
        "assessed_losses": len(results),
        "delivered_and_broken": counts["delivered_and_broken"],
        "never_delivered": counts["never_delivered"],
        "unavailable": counts["unavailable"],
        "uses": results,
    }


class CallAccounting(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)
    run_id: NonBlank
    call_id: NonBlank
    source: NonBlank
    attempt: int | None = Field(ge=1)
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    estimated_cost_usd: float = Field(ge=0)
    latency_seconds: float = Field(ge=0)


def resume_costs(
    rows: Sequence[CallAccounting],
    *,
    run_id: str,
    boundary: int,
    chunk_id_base: int = 1,
) -> dict[str, object]:
    """Count physical attempts once and report cached work separately."""
    if boundary < 1 or chunk_id_base not in {0, 1}:
        raise ValueError(
            "accounting requires a positive boundary and a valid chunk ID base"
        )
    chunks: dict[int, list[CallAccounting]] = {}
    rounds: dict[int, set[int]] = {}
    unattributed: list[CallAccounting] = []
    for row in rows:
        if row.run_id != run_id:
            raise ValueError("call accounting belongs to another run")
        if row.attempt is None:
            continue
        if row.source != "provider":
            raise ValueError("physical attempt must identify the provider source")
        triad = re.match(r"^chunk-(\d+)/r(\d+)/", row.call_id)
        single = re.fullmatch(r"chunk-([1-9]\d*)-round-(\d+)", row.call_id)
        match = triad or single
        if match is None:
            unattributed.append(row)
            continue
        chunk = int(match[1]) + (1 - chunk_id_base if triad else 0)
        if chunk < 1:
            raise ValueError("call accounting identifies an invalid chunk")
        chunks.setdefault(chunk, []).append(row)
        rounds.setdefault(chunk, set()).add(int(match[2]))

    def totals(calls: Sequence[CallAccounting]) -> dict[str, int | float]:
        return {
            "physical_attempts": len(calls),
            "input_tokens": sum(row.input_tokens for row in calls),
            "output_tokens": sum(row.output_tokens for row in calls),
            "estimated_cost_usd": sum(row.estimated_cost_usd for row in calls),
            "summed_latency_seconds": sum(row.latency_seconds for row in calls),
        }

    per_chunk = [
        {
            "chunk": chunk,
            "phase": "before" if chunk <= boundary else "after",
            "repair_rounds": len(rounds[chunk] - {0}),
            **totals(calls),
        }
        for chunk, calls in sorted(chunks.items())
    ]
    return {
        "boundary_after_chunk": boundary,
        "chunks": per_chunk,
        "before": totals(
            [
                row
                for chunk, calls in chunks.items()
                if chunk <= boundary
                for row in calls
            ]
        ),
        "after": totals(
            [
                row
                for chunk, calls in chunks.items()
                if chunk > boundary
                for row in calls
            ]
        ),
        "unattributed": totals(unattributed),
        "cache_hits": sum(
            row.attempt is None and row.source == "cache" for row in rows
        ),
        "physical": totals([row for row in rows if row.attempt is not None]),
    }


def _rate(numerator: int, denominator: int) -> dict[str, int | float | None]:
    return {
        "numerator": numerator,
        "denominator": denominator,
        "rate": numerator / denominator if denominator else None,
    }


def _indexed(
    labels: Sequence[GateAssessment | CaptureAssessment | ResolutionAssessment],
    event_type: set[str],
    events: dict[int, Event],
) -> None:
    indexed: set[int] = set()
    for label in labels:
        sequence = label.sequence
        if sequence in indexed:
            raise ValueError("duplicate metric assessment")
        event = events.get(sequence)
        if event is None or event.type not in event_type:
            raise ValueError("metric assessment does not identify the required event")
        indexed.add(sequence)


def audit_metrics(
    ledger: RecordedLedger, evidence: MetricEvidence | None = None
) -> dict[str, object]:
    """Keep observed runtime facts separate from externally assessed correctness."""
    events = [Event.model_validate(row) for row in ledger.events]
    head = events[-1].hash if events else ""
    by_sequence = {event.seq: event for event in events}
    if evidence is not None and (
        evidence.run_id != ledger.run_id or evidence.head_hash != head
    ):
        raise ValueError("metric evidence differs from the recorded ledger")
    if evidence is not None:
        _indexed(evidence.gates, {"GateDecision"}, by_sequence)
        _indexed(
            evidence.capture, {"DecisionDeclared", "DecisionCaptured"}, by_sequence
        )
        _indexed(evidence.resolutions, {"FlagResolved"}, by_sequence)

    gates: dict[int, GateDecision] = {}
    captures: dict[int, bool] = {}
    resolutions: dict[int, FlagResolved] = {}
    builds: dict[str, int] = {}
    changes: dict[str, str] = {}
    flips = checks = warnings = holds = 0
    principal_questions: set[str] = set()
    replacements: Counter[str] = Counter()
    for event in events:
        data = event.payload["data"]
        if event.type == "ChunkBuilt":
            assert event.chunk_id is not None
            builds[event.chunk_id] = ChunkBuilt.model_validate(data).build_number
        elif event.type == "GateDecision":
            verdict = GateDecision.model_validate(data)
            gates[event.seq] = verdict
            checks += len(verdict.findings)
            warnings += sum(row.outcome == "warning" for row in verdict.findings)
            holds += sum(
                row.outcome in {"unknown", "held", "unverified"}
                for row in verdict.findings
            )
        elif event.type == "DecisionCaptured":
            DecisionCaptured.model_validate(data)
            captures[event.seq] = True
        elif event.type == "DecisionDeclared":
            DecisionDeclared.model_validate(data)
            captures[event.seq] = False
        elif event.type == "FlagResolved":
            resolution = FlagResolved.model_validate(data)
            if resolution.trace is not None:
                resolutions[event.seq] = resolution
        elif event.new_version is not None:
            change = VersionChange.model_validate(data)
            previous = changes.get(change.commitment.id)
            flips += previous is not None and previous != change.version.rendering
            changes[change.commitment.id] = change.version.rendering
        elif event.type == "PrincipalAnswered":
            principal_questions.add(PrincipalAnswered.model_validate(data).question_id)
        elif event.type in {"ExecutorRebound", "ParticipantRebound"}:
            replacements[event.type] += 1

    rejected = sum(not row.accepted for row in gates.values())
    result: dict[str, object] = {
        "schema_version": 1,
        "run_id": ledger.run_id,
        "head_hash": head,
        "descriptive_only": True,
        "counts": {
            "chunks_built": len(builds),
            "builds": sum(event.type == "ChunkBuilt" for event in events),
            "repair_builds": sum(max(0, number - 1) for number in builds.values()),
            "gate_verdicts": len(gates),
            "rejected_verdicts": rejected,
            "check_findings": checks,
            "warning_findings": warnings,
            "unresolved_findings": holds,
            "silent_decision_records": sum(captures.values()),
            "manifest_records": len(captures) - sum(captures.values()),
            "resolved_flags": len(resolutions),
            "rendering_changes": flips,
            "principal_burden": len(principal_questions),
            "model_changes": dict(sorted(replacements.items())),
        },
        "independent_assessments": None,
    }
    if evidence is None:
        return result

    false_blocks = sum(
        row.compliant and not gates[row.sequence].accepted for row in evidence.gates
    )
    rejected_assessed = sum(not gates[row.sequence].accepted for row in evidence.gates)
    rubber_stamps = sum(
        not row.compliant and gates[row.sequence].accepted for row in evidence.gates
    )
    accepted_assessed = sum(gates[row.sequence].accepted for row in evidence.gates)
    true_positive = false_positive = false_negative = true_negative = 0
    for row in evidence.capture:
        predicted = captures[row.sequence]
        true_positive += predicted and row.undeclared_choice
        false_positive += predicted and not row.undeclared_choice
        false_negative += not predicted and row.undeclared_choice
        true_negative += not predicted and not row.undeclared_choice
    cassandra = lost = correct = 0
    for assessed_resolution in evidence.resolutions:
        resolved = resolutions.get(assessed_resolution.sequence)
        if resolved is None or resolved.trace is None:
            raise ValueError(
                "resolution assessment requires a completed resolution trace"
            )
        trace = resolved.trace
        voters = {ballot.voter for ballot in trace.ballots}
        correct_voters = set(assessed_resolution.correct_voters)
        if (
            len(correct_voters) != len(assessed_resolution.correct_voters)
            or not correct_voters <= voters
        ):
            raise ValueError(
                "correct voters must be distinct recorded ballot participants"
            )
        correct += trace.rendering == assessed_resolution.correct_rendering
        if len(correct_voters) == 1:
            cassandra += 1
            lost += trace.rendering != assessed_resolution.correct_rendering
    result["independent_assessments"] = {
        "definition_id": evidence.definition_id,
        "assessor": evidence.assessor,
        "false_blocks": _rate(false_blocks, rejected_assessed),
        "accepted_noncompliant": _rate(rubber_stamps, accepted_assessed),
        "capture_precision": _rate(true_positive, true_positive + false_positive),
        "capture_recall_within_assessed_records": _rate(
            true_positive, true_positive + false_negative
        ),
        "capture_confusion": {
            "true_positive": true_positive,
            "false_positive": false_positive,
            "false_negative": false_negative,
            "true_negative": true_negative,
        },
        "resolution_accuracy": _rate(correct, len(evidence.resolutions)),
        "lone_correct_readings_lost": _rate(lost, cassandra),
        "coverage": {
            "gates": _rate(len(evidence.gates), len(gates)),
            "capture_records": _rate(len(evidence.capture), len(captures)),
            "resolutions": _rate(len(evidence.resolutions), len(resolutions)),
        },
    }
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=Path, help="Public episode directory")
    parser.add_argument("ledger", type=Path)
    parser.add_argument(
        "--evidence", type=Path, help="Independent assessments bound to this ledger"
    )
    parser.add_argument(
        "--calls",
        type=Path,
        help="Recorded calls.jsonl.gz for physical cost accounting",
    )
    args = parser.parse_args()
    evidence = (
        MetricEvidence.model_validate_json(args.evidence.read_bytes())
        if args.evidence is not None
        else None
    )
    episode = load_runtime(args.episode)
    ledger = read_events(args.ledger, episode)
    report = audit_metrics(ledger, evidence)
    if args.calls is not None:
        with gzip.open(args.calls, "rt", encoding="utf-8") as stream:
            calls = [CallAccounting.model_validate_json(line) for line in stream]
        report["resume_costs"] = resume_costs(
            calls,
            run_id=ledger.run_id,
            boundary=episode.events.executor_change_after,
            chunk_id_base=ledger.chunk_id_base,
        )
    if evidence is not None and evidence.lost_uses:
        report["delivery_losses"] = delivery_losses(
            ledger, evidence, args.ledger.parent
        )
    print(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
