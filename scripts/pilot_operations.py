"""Read Pilot B run directories offline and print descriptive operations tables.

python -m scripts.pilot_operations --code-commit REV [--cache CACHE.sqlite]
    [--canaries PRIVATE_JSON_ARRAY] [RUN_DIRECTORY ...]

Use a quiescent copy of the campaign cache for worker draft ID checks. Canaries
are exact, case-sensitive markers in archived triad messages. Neither the text
nor the markers are emitted. This report cannot certify live execution, private
package versions, full outgoing prompt coverage, readiness or comparisons.
"""

import argparse
import gzip
import json
import re
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing, nullcontext
from pathlib import Path
from typing import Literal

import yaml
from pydantic import Field

from analysis.pilot_a import ratio
from analysis.pilot_b import ALIASES, PILOTS
from analysis.pipeline import AnalysisSpec
from analysis.unknowns import COUNTS, aggregate
from eval.author_review import fingerprint
from eval.judges import Panel
from eval.metrics import CallAccounting
from eval.snapshot import open_snapshot
from scripts.study_matrix import _roster, _slots
from soc.episode import load_runtime
from soc.memory import ChunkOutput
from soc.orchestrator.ledger_runner import LedgerRunSpec
from soc.orchestrator.live import LiveConfig
from soc.orchestrator.model_triad import (
    DiscussionReply,
    DraftReply,
    ResponseReply,
    ReviewReply,
    _PreparedCall,
)
from soc.orchestrator.prompts import digest
from soc.orchestrator.reference import ReferenceSlot, _BoundRun
from soc.providers.cache import cache_key
from soc.providers.models import Outcome, ProviderRequest, RecordedReply
from soc.triad.agreement import Ballot, Classification

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = {
    s.__name__: s
    for s in (
        DraftReply,
        ResponseReply,
        ReviewReply,
        DiscussionReply,
        Ballot,
        Classification,
    )
}


class Call(CallAccounting):
    cache_key: str = Field(pattern=r"^[0-9a-f]{64}$")
    source: Literal["provider", "client", "cache"]
    outcome: Outcome


def _plan():
    """Reuse the matrix's public inputs without opening any private answer keys."""
    cfg = ROOT / "config"
    live = LiveConfig.model_validate(yaml.safe_load((cfg / "m3-live.yaml").read_text()))
    roles = _roster(
        ROOT,
        live,
        Panel.model_validate(
            yaml.safe_load((cfg / "m3-judges.example.yaml").read_text())
        ),
    )
    spec = AnalysisSpec.model_validate_json((cfg / "analysis.draft.json").read_bytes())
    decision = yaml.safe_load((cfg / "decisions/2026-12-09.yaml").read_text())
    episodes, bindings = {}, {}
    for name in PILOTS:
        directory = ROOT / "data/drafts" / name
        manifest = json.loads((directory / "manifest.json").read_bytes())
        for file in ("source.jsonl", "brief.yaml", "events.yaml"):
            if digest((directory / file).read_text()) != manifest["sha256"][file]:
                raise ValueError("pilot runtime file differs from manifest")
        episodes[name] = load_runtime(directory)
        bindings[name] = {"role": "pilot", "package_sha256": fingerprint(manifest)}
    slots = _slots(
        "pilot_b", bindings, spec, decision["B6"]["form_align_effort"], roles
    )["slots"]
    return (
        {(s["episode"], s["condition"]): s for s in slots},
        episodes,
        roles,
        live.experiment.max_output_tokens,
    )


def _bind(meta, slot, roles, revision):
    """Check the recorded protocol, without inferring assignments for unrun cells."""
    if type(meta.get("replicate")) is not int or meta["replicate"] != 0:
        raise ValueError("expected Pilot B replicate zero")
    if slot["arm"] == "reference":
        ref = ReferenceSlot.model_validate(slot)
        run = _BoundRun.model_validate(
            {k: meta[k] for k in _BoundRun.model_fields if k in meta}
        )
        models = roles[ref.condition.removesuffix("-flagship")]
        if (
            run.run_id != meta["run_id"]
            or run.code_commit != revision
            or run.package_sha256 != ref.package_sha256
            or run.initial_model != ref.model
            or run.successor_model != models["successor"]
            or not run.memory_implementation.strip()
            or {"triad_worker", "model_protocol", "resolution", "cooperation"}
            & meta.keys()
        ):
            raise ValueError("reference protocol differs from planned Pilot B cell")
        return run, {run.initial_model, run.successor_model}
    if not LedgerRunSpec.model_fields.keys() <= meta.keys():
        raise ValueError("missing Pilot B protocol fields")
    spec = LedgerRunSpec.model_validate(
        {k: meta[k] for k in LedgerRunSpec.model_fields}
    )
    if (
        spec.run_id != meta["run_id"]
        or spec.code_commit != revision
        or spec.effort != slot["effort"]
    ):
        raise ValueError("unexpected code revision or effort")
    if (
        spec.resolution
        != (slot["condition"] if slot["arm"] == "form" else "cross_examination")
        or spec.chunk_id_base != 1
        or ("triad_worker" in meta) != (slot["memory"] == "rag")
        or (spec.cooperation.visibility if spec.cooperation else None)
        != (slot["condition"] if slot["arm"] == "align" else None)
        or meta["model_protocol"].get("agreement")
        != yaml.safe_load((ROOT / "config/m2-agreement.yaml").read_text())
    ):
        raise ValueError("recorded protocol does not match Pilot B condition")
    if spec.cooperation:
        expected = yaml.safe_load((ROOT / "config/m3-runtime.example.yaml").read_text())
        if (
            spec.cooperation.policy.model_dump(mode="json") != expected["policy"]
            or spec.cooperation.review_recovery_attempts
            != expected["review_recovery_attempts"]
            or spec.cooperation.prompts is None
        ):
            raise ValueError("unexpected Align cooperation protocol")
    team = meta["model_protocol"]["team"]
    successors = {row["member"]: row["successor"] for row in roles.values()}
    members = {spec.initial_model, team["peer_model"], team["reviewer_model"]}
    if (
        members != successors.keys()
        or spec.successor_model != successors[spec.initial_model]
    ):
        raise ValueError("wrong Pilot B team")
    replacements = team.get("replacements", {})
    if replacements != (
        {k: successors[k] for k in members - {spec.initial_model}}
        if spec.cooperation
        else {}
    ):
        raise ValueError("unexpected replacement roster")
    return spec, members | {spec.successor_model, *replacements.values()}


def _logs(path, run_id):
    grouped = defaultdict(list)
    if not path.exists():
        return grouped
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        for line in stream:
            row = Call.model_validate_json(line)
            if row.run_id != run_id or (
                row.attempt is not None and row.source != "provider"
            ):
                raise ValueError("wrong run or source in call log")
            rows = grouped[row.call_id]
            if rows and (
                row.cache_key != rows[0].cache_key or rows[-1].attempt is None
            ):
                raise ValueError("changed or repeated logical call")
            if row.attempt is not None and row.attempt != len(rows) + 1:
                raise ValueError("missing or duplicate physical attempt")
            rows.append(row)
    return grouped


def _prompts(directory, spec, models, limit, episode):
    prompts = {}
    sentences = {s.id: s.model_dump(mode="json") for s in episode.source}
    for path in directory.glob("triad-prompt-*.json"):
        record = _PreparedCall.model_validate_json(path.read_bytes())
        match = re.fullmatch(r"chunk-([1-9]\d*)/r\d+/(.+)", record.call_id)
        if (
            not match
            or int(match[1]) > len(episode.events.chunks)
            or path.name != f"triad-prompt-{digest(record.call_id)}.json"
            or record.model not in models
            or record.schema_name not in SCHEMAS
            or [m.role for m in record.messages] != ["system", "user"]
        ):
            raise ValueError("invalid archived triad prompt")
        ids = None
        if record.schema_name == "DraftReply":
            ids = episode.events.chunks[int(match[1]) - 1].sentence_ids
            payload = json.loads(record.messages[1].content)
            task = payload.get("task", payload)
            if not match[2].startswith("draft/") or task.get("source") != [
                sentences[i] for i in ids
            ]:
                raise ValueError("draft prompt differs from pilot chunk")
        key = cache_key(
            ProviderRequest(
                model=record.model,
                effort=spec.effort,
                messages=record.messages,
                schema_name=record.schema_name,
                output_schema=SCHEMAS[record.schema_name].model_json_schema(),
                sampling={"max_output_tokens": limit},
            ),
            spec.replicate,
        )
        prompts[record.call_id] = record, key, ids
    return prompts


def _deliveries(directory, spec, episode, hashes):
    """Reference calls archive delivery metadata, not the outgoing message bodies."""
    path = directory / "delivered_decisions.jsonl"
    if not path.exists():
        return {}
    if not isinstance(hashes, dict):
        raise ValueError("reference deliveries require manifest prompt hashes")
    journal = directory / "journal.sqlite"
    if journal.exists():
        with closing(
            sqlite3.connect(journal.resolve().as_uri() + "?mode=ro", uri=True)
        ) as db:
            recorded = dict(db.execute("SELECT call_id,prompt_hash FROM attempts"))
        if any(recorded.get(k) != v for k, v in hashes.items()):
            raise ValueError("reference prompt hash differs from journal")
    result = {}
    for line in path.read_text().splitlines():
        row = json.loads(line)
        call_id, chunk, round_number = row["call_id"], row["chunk"], row["round"]
        model = row["model"]
        if (
            type(chunk) is not int
            or not 1 <= chunk <= len(episode.events.chunks)
            or type(round_number) is not int
            or round_number < 0
            or call_id != f"chunk-{chunk}-round-{round_number}"
            or call_id in result
            or row["prompt_hash"] != hashes.get(call_id)
            or not re.fullmatch("[0-9a-f]{64}", row["prompt_hash"])
            or model not in {spec.initial_model, spec.successor_model}
            or (
                chunk > episode.events.executor_change_after
                and model != spec.successor_model
            )
            or (
                round_number == 0
                and chunk <= episode.events.executor_change_after
                and model != spec.initial_model
            )
        ):
            raise ValueError("invalid reference delivery")
        result[call_id] = model, episode.events.chunks[chunk - 1].sentence_ids
    return result


def _draft_ids(db, row, expected, schema):
    if db is None:
        return None
    cache = db.execute(
        "SELECT reply FROM calls WHERE run_id=? AND call_id=? AND key=?",
        (row.run_id, row.call_id, row.cache_key),
    ).fetchone()
    if not cache:
        return None
    reply = RecordedReply.model_validate_json(cache[0])
    if (reply.outcome, reply.input_tokens, reply.output_tokens) != (
        row.outcome,
        row.input_tokens,
        row.output_tokens,
    ):
        raise ValueError("cached draft differs from call summary")
    output = schema.model_validate_json(reply.raw_text)
    return Counter(s.sentence_id for s in output.sentences) == Counter(expected)


def _tally(rows, counter):
    summary = rows[-1] if rows[-1].attempt is None else None
    attempts = rows[:-1] if summary else rows
    counter["logical_ids"] += 1
    counter["physical_attempts"] += len(attempts)
    for row in attempts:
        counter["failed_attempts"] += row.outcome != Outcome.OK
        counter["logged_input_tokens"] += row.input_tokens
        counter["logged_output_tokens"] += row.output_tokens
        counter["zero_token_attempts"] += row.input_tokens + row.output_tokens == 0
        counter["summed_attempt_seconds"] += row.latency_seconds
        counter["parse_failed_attempts"] += row.outcome == Outcome.PARSE_FAILED
    if not summary:
        counter["missing_summaries"] += 1
    elif summary.source != "provider":
        counter[f"{summary.source}_summaries"] += 1
    else:
        # A failed reservation or permanent provider rejection can terminate
        # a retry before another physical attempt is recorded.
        if attempts and summary.outcome not in {
            attempts[-1].outcome,
            Outcome.BUDGET_EXHAUSTED,
            Outcome.PARSE_FAILED,
        }:
            raise ValueError("provider summary outcome differs from last attempt")
        if attempts and any(
            sum(getattr(row, f) for row in attempts) != getattr(summary, f)
            for f in ("input_tokens", "output_tokens")
        ):
            raise ValueError("provider token summary differs from attempts")
        counter["provider_summaries"] += 1
        counter["provider_summaries_without_attempts"] += not attempts
        counter["failed_provider_calls"] += summary.outcome != Outcome.OK
        counter["terminal_parse_failures"] += summary.outcome == Outcome.PARSE_FAILED
        counter["repeated_parse_failures"] += (
            summary.outcome == Outcome.PARSE_FAILED
            and sum(r.outcome == Outcome.PARSE_FAILED for r in attempts) >= 2
        )
        counter["summed_provider_seconds"] += summary.latency_seconds


def _rates(c):
    if not c:
        return None
    physical, logical = c["physical_attempts"], c["provider_summaries"]
    return {
        **{
            key: c[key]
            for key in (
                "logical_ids",
                "physical_attempts",
                "failed_attempts",
                "provider_summaries",
                "failed_provider_calls",
                "terminal_parse_failures",
                "repeated_parse_failures",
                "parse_failed_attempts",
                "cache_summaries",
                "client_summaries",
                "missing_summaries",
                "provider_summaries_without_attempts",
            )
        },
        **{
            key: c[key] if physical else None
            for key in (
                "logged_input_tokens",
                "logged_output_tokens",
                "zero_token_attempts",
                "summed_attempt_seconds",
            )
        },
        "physical_failure_rate": ratio(c["failed_attempts"], physical),
        "provider_failure_rate": ratio(c["failed_provider_calls"], logical),
        "terminal_parse_failure_rate": ratio(c["terminal_parse_failures"], logical),
        "mean_provider_seconds": ratio(c["summed_provider_seconds"], logical),
    }


def _measure(directory, spec, models, limit, episode, db, markers, per_model, meta):
    calls = _logs(directory / "calls.jsonl.gz", spec.run_id)
    reference = isinstance(spec, _BoundRun)
    deliveries = {}
    prompts = {}
    if reference:
        if (
            any(directory.glob("triad-prompt-*.json"))
            or (directory / "ledger.sqlite").exists()
        ):
            raise ValueError("triad evidence in a reference directory")
        deliveries = _deliveries(directory, spec, episode, meta.get("prompt_hashes"))
    else:
        prompts = _prompts(directory, spec, models, limit, episode)
    total = Counter()
    verified = delivered = eligible = retained = checked = 0
    for call_id, rows in calls.items():
        model = ids = None
        if call_id in prompts:
            record, key, ids = prompts[call_id]
            if rows[0].cache_key != key:
                raise ValueError("archived prompt differs from logged request")
            model = record.model
            verified += 1
        elif call_id in deliveries:
            model, ids = deliveries[call_id]
            delivered += 1
        elif reference and not (
            call_id.startswith("meaning/")
            or re.fullmatch(r"chunk-[1-9]\d*-round-\d+", call_id)
        ):
            raise ValueError("foreign call type in reference log")
        if ids and rows[-1].attempt is None and rows[-1].outcome == Outcome.OK:
            eligible += 1
            result = _draft_ids(
                db, rows[-1], ids, ChunkOutput if reference else DraftReply
            )
            if result is not None:
                checked += 1
                retained += result
        _tally(rows, total)
        _tally(rows, per_model[(model, spec.effort)])
    hits = sum(
        any(token in m.content for token in markers for m in record.messages)
        for record, _, _ in prompts.values()
    )
    return {
        "calls": _rates(total),
        "archived_triad_prompts": len(prompts),
        "matched_prompt_calls": verified,
        "matched_reference_deliveries": delivered,
        "reference_deliveries_without_call": len(deliveries) - delivered,
        "unattributed_calls": len(calls) - verified - delivered,
        "prompts_without_call": len(prompts) - verified,
        "canary_hit_prompts": hits if markers and prompts else None,
        "successful_archived_drafts": eligible,
        "worker_drafts_checked": checked,
        "worker_drafts_with_exact_ids": retained if checked else None,
        "worker_exact_id_rate": ratio(retained, checked),
    }


def _unknowns(directory, meta):
    path = directory / "unknowns.json"
    if not path.exists():
        return None
    raw = json.loads(path.read_bytes())
    if any(raw[key] != meta[key] for key in ("run_id", "episode_id", "condition")):
        raise ValueError("unknown report belongs to a different run")
    (row,) = aggregate([path])
    return {key: row[key] for key in COUNTS}


def operations(directories, *, code_commit, cache=None, canaries=()):
    """Read the supplied runs only. Preserve every missing cell and denominator."""
    if not re.fullmatch(r"[a-f0-9]{7,64}", code_commit):
        raise ValueError("expected a pinned code revision")
    if not isinstance(canaries, (list, tuple)) or not all(
        type(v) is str and v.strip() for v in canaries
    ):
        raise ValueError("expected an array of nonempty canary markers")
    slots, episodes, roles, limit = _plan()
    seen, runs, per_model, positions = set(), {}, defaultdict(Counter), {}
    if cache is not None:
        if Path(str(cache) + "-wal").exists():
            raise ValueError("use a checkpointed cache copy without a WAL")
        connection = closing(
            sqlite3.connect(cache.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
        )
    else:
        connection = nullcontext(None)
    with connection as db:
        for directory in directories:
            path = directory / "run.json"
            original = path.read_bytes()
            meta = json.loads(original)
            condition = ALIASES.get(meta["condition"], meta["condition"])
            key = meta["episode_id"], condition
            if key not in slots or key in runs or meta["run_id"] in seen:
                raise ValueError("foreign or duplicate Pilot B cell or run")
            spec, models = _bind(meta, slots[key], roles, code_commit)
            if (
                isinstance(spec, LedgerRunSpec)
                and spec.cooperation
                and positions.setdefault(key[0], spec.cooperation.episode_position)
                != spec.cooperation.episode_position
            ):
                raise ValueError("unpaired Align episode positions")
            seen.add(spec.run_id)
            episode = episodes[key[0]]
            with open_snapshot(directory, episode) as snapshot:
                if snapshot.metadata != meta or meta["status"] == "running":
                    raise ValueError("expected a stable terminal pilot run")
                if "chunks_completed" in meta and meta["chunks_completed"] != len(
                    snapshot.outputs
                ):
                    raise ValueError("published chunk count differs from snapshot")
                measured = _measure(
                    directory,
                    spec,
                    models,
                    limit,
                    episode,
                    db,
                    canaries,
                    per_model,
                    meta,
                )
                assembly = directory / "assembly.json"
                accepted = None
                if assembly.exists():
                    decision = json.loads(assembly.read_bytes())
                    accepted = decision["accepted"]
                    if decision["status"] != meta["status"] or accepted is not (
                        meta["status"] == "completed"
                    ):
                        raise ValueError("assembly differs from run status")
                final_ids = None
                if (
                    snapshot.source != "published"
                    or (directory / "final_chunks.jsonl").exists()
                ):
                    final_ids = sum(
                        len(out.sentences) for out in snapshot.outputs.values()
                    )
                runs[key] = {
                    "run_id": spec.run_id,
                    "effort": spec.effort,
                    "status": meta["status"],
                    "assembly_accepted": accepted,
                    "episode_sha256": meta["episode_sha256"],
                    "run_manifest_sha256": digest(original.decode()),
                    "candidate_source": snapshot.source,
                    "scheduled_sentence_ids": len(episode.source),
                    "final_sentence_ids": final_ids,
                    "final_id_coverage": ratio(final_ids, len(episode.source))
                    if final_ids is not None
                    else None,
                    "unknowns": _unknowns(directory, meta),
                    **measured,
                }
                if isinstance(spec, _BoundRun):
                    runs[key]["reference"] = spec.model_dump(
                        include={
                            "package_sha256",
                            "memory_policy_sha256",
                            "memory_implementation",
                            "initial_model",
                            "successor_model",
                        }
                    )
                if path.read_bytes() != original:
                    raise ValueError("run changed during measurement")
    by_condition = []
    for condition in sorted({c for _, c in slots}):
        found = [row for (_, c), row in runs.items() if c == condition]
        reports = [row["unknowns"] for row in found if row["unknowns"] is not None]
        counts = Counter()
        for report in reports:
            counts.update(report)
        by_condition.append(
            {
                "condition": condition,
                "planned_runs": len(PILOTS),
                "observed_runs": len(found),
                "status_counts": dict(Counter(row["status"] for row in found)),
                "unknown_reports": len(reports),
                "unknown_counts": dict(counts) if reports else None,
                "runtime_unknown_rate": ratio(
                    counts["runtime_unknowns"], counts["must_checks"]
                ),
            }
        )
    total = Counter()
    for counts in per_model.values():
        total.update(counts)
    return {
        "scope": "Pilot B operations only. No readiness decision, comparisons or main evidence.",
        "limitations": [
            "Public runtime hashes and declared revisions bind records. Private inputs and live provenance are unverified.",
            "Physical totals use logged attempts only. Usage completeness and wall time are unavailable. Provider summaries exclude cache and client results.",
            "Terminal parse failures can include request errors. Repeated parse failures require two observed failed parses.",
            "A null model means no matching triad request or reference delivery. Worker IDs use successful linked drafts with matching cache replies only.",
            "Canary hits cover supplied literal markers in saved triad messages only. Full outgoing prompt coverage is unverified.",
            "Reference model attribution uses delivery metadata and prompt hashes. The text, request keys and memory policies cannot be independently reconstructed from those hashes.",
        ],
        "code_commit": code_commit,
        "planned_runs": len(slots),
        "observed_runs": len(runs),
        "missing_runs": len(slots) - len(runs),
        "run_status_counts": dict(Counter(row["status"] for row in runs.values())),
        "calls": _rates(total),
        "canary_markers": len(canaries),
        "cells": [
            {"episode": p, "condition": c, "record": runs.get((p, c))}
            for p, c in sorted(slots)
        ],
        "by_condition": by_condition,
        "by_model_and_effort": [
            {"model": model, "effort": effort, **_rates(counts)}
            for (model, effort), counts in sorted(
                per_model.items(), key=lambda pair: (pair[0][0] or "", pair[0][1])
            )
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--code-commit", required=True)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--canaries", type=Path)
    parser.add_argument("directories", nargs="*", type=Path)
    args = parser.parse_args()
    try:
        report = operations(
            args.directories,
            code_commit=args.code_commit,
            cache=args.cache,
            canaries=json.loads(args.canaries.read_bytes()) if args.canaries else (),
        )
    except (ValueError, TypeError, KeyError, OSError, sqlite3.Error, EOFError) as exc:
        # Avoid echoing prompt, cache or marker content in diagnostics.
        parser.error(
            str(exc)
            if type(exc) is ValueError
            else "invalid or unavailable pilot evidence"
        )
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
