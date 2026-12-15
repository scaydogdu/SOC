"""Synthetic recordings only. Never connect to a service or campaign."""

import asyncio
import gzip
import json
import sqlite3
from contextlib import closing

import pytest

from scripts import pilot_operations as ops
from soc.baseline.memory import RAGMemory
from soc.baseline.retrieval import HashEmbedder
from soc.cooperation.runtime import CooperationSettings
from soc.enforce.checker import Checker
from soc.episode import load_runtime, read_yaml
from soc.ledger.models import Actor
from soc.orchestrator.ledger_runner import LedgerRunSpec
from soc.orchestrator.model_triad import ModelTeam, run_model_ledger_episode
from soc.orchestrator.reference import (
    ReferenceSlot,
    ReferenceSpec,
    _public_digest,
    run_reference_episode,
)
from soc.orchestrator.runner import ExperimentSettings
from soc.principal.simulator import PrincipalSimulator
from soc.providers.cache import ResponseCache
from soc.providers.client import ModelClient, Price, ProviderLimits, Route, RunLimits
from soc.providers.models import Mode, Outcome, Reply
from soc.triad.agreement import AgreementRules

REV = "a" * 40
NAME = ops.PILOTS[0]
MARKER = "SYNTHETIC_SECRET_004"


@pytest.fixture(scope="module")
def public_plan():
    return ops._plan()


@pytest.fixture
def packet(tmp_path, monkeypatch, public_plan):
    slots, episodes, roles, limit = public_plan
    public = tmp_path / "public"
    public.mkdir()
    source = [
        {
            "id": f"9999-1-s0{i}",
            "section": "1",
            "text": MARKER,
            "reading_text": "A test sentence.",
            "scope_keys": [],
        }
        for i in range(1, 5)
    ]
    (public / "source.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in source)
    )
    (public / "brief.yaml").write_text("clauses: []\n")
    (public / "events.yaml").write_text(
        json.dumps(
            {
                "chunks": [{"sentence_ids": [s["id"]]} for s in source],
                "executor_change_after": 2,
                "brief_change": {"chunk": 3, "clauses": [], "revisions": []},
                "approvals": [],
            }
        )
    )
    episode = load_runtime(public)
    slots = {
        key: slot | {"package_sha256": ops.digest("synthetic " + key[0])}
        for key, slot in slots.items()
    }
    monkeypatch.setattr(
        ops, "_plan", lambda: (slots, {**episodes, NAME: episode}, roles, limit)
    )
    run = tmp_path / "run"
    run.mkdir()
    spec = LedgerRunSpec(
        run_id="synthetic-1",
        episode_id=NAME,
        condition="soc-low",
        initial_model=roles["openai"]["member"],
        successor_model=roles["openai"]["successor"],
        effort="low",
        code_commit=REV,
        max_in_flight=1,
    )
    team = ModelTeam(
        peer_model=roles["google"]["member"],
        reviewer_model=roles["anthropic"]["member"],
    )
    meta = {
        **spec.model_dump(mode="json"),
        "status": "failed",
        "episode_sha256": ops.digest(episode.model_dump_json()),
        "model_protocol": {
            "agreement": read_yaml(
                ops.ROOT / "config/m2-agreement.yaml", AgreementRules
            ).model_dump(mode="json"),
            "team": {
                "peer_model": team.peer_model,
                "reviewer_model": team.reviewer_model,
            },
        },
    }
    (run / "run.json").write_text(json.dumps(meta))
    return public, run, spec, team


class LocalProvider:
    first = True

    async def generate(self, request):
        assert request.schema_name == "DraftReply"
        body = json.loads(request.messages[1].content)
        (sentence,) = body["source"]
        answer = json.dumps(
            {
                "sentences": [{"sentence_id": sentence["id"], "text": "Bir örnek."}],
                "manifest": [],
            }
        )
        raw = "invalid-json" if self.first else answer
        self.first = False
        return Reply(
            outcome=Outcome.OK,
            raw_text=raw,
            input_tokens=2,
            output_tokens=1,
            usage_reported=True,
        )


@pytest.fixture
def recorded(packet, tmp_path, public_plan):
    public, run, spec, team = packet
    (run / "run.json").unlink()
    provider = LocalProvider()
    cache = ResponseCache(tmp_path / "cache.sqlite")
    roles = public_plan[2]
    routes = {
        model: Route(family, provider)
        for family, tier in roles.items()
        for model in tier.values()
    }
    client = ModelClient(
        run_id=spec.run_id,
        run_dir=run,
        mode=Mode.RECORD_MISSING,
        cache=cache,
        limits=RunLimits(token_cap=1000),
        prices={
            name: Price(input_per_million=0, output_per_million=0) for name in routes
        },
        routes=routes,
        provider_limits={
            family: ProviderLimits(requests_per_minute=1e12) for family in roles
        },
    )
    key = tmp_path / "answers.yaml"
    key.write_text("answers: {}\n")
    principal = PrincipalSimulator(
        key,
        tmp_path / "answers.sqlite",
        episode_id=NAME,
        actor=Actor(agent="principal", model="simulator", role="principal"),
    )
    result = asyncio.run(
        run_model_ledger_episode(
            public,
            run,
            spec=spec,
            experiment=ExperimentSettings(),
            principal=principal,
            checker=Checker(),
            client=client,
            team=team,
            agreement=read_yaml(ops.ROOT / "config/m2-agreement.yaml", AgreementRules),
        )
    )
    assert result.status == "completed"
    return run, cache.path


def only(report):
    (record,) = [row["record"] for row in report["cells"] if row["record"]]
    return record


def test_real_runner_logs_separate_repair_usage_prompt_and_cache(recorded):
    run, cache = recorded
    before = cache.read_bytes()
    report = ops.operations([run], code_commit=REV, cache=cache, canaries=[MARKER])
    assert before == cache.read_bytes()
    assert MARKER not in json.dumps(report)
    assert "Bir örnek." not in json.dumps(report, ensure_ascii=False)
    assert report["planned_runs"] == 36 and report["missing_runs"] == 35
    record = only(report)
    assert record["candidate_source"] == "ledger"
    assert record["status"] == "completed"
    assert record["assembly_accepted"] is True and record["final_id_coverage"] == 1
    assert record["canary_hit_prompts"] == record["matched_prompt_calls"] == 8
    assert record["worker_drafts_checked"] == 8 and record["worker_exact_id_rate"] == 1
    assert record["final_sentence_ids"] == record["scheduled_sentence_ids"] == 4
    calls = record["calls"]
    assert report["calls"]["logical_ids"] == calls["logical_ids"]
    assert calls["physical_attempts"] == 9 and calls["logged_input_tokens"] == 18
    assert calls["logged_output_tokens"] == 9 and calls["mean_provider_seconds"] >= 0
    assert (
        calls["parse_failed_attempts"] == 1 and calls["physical_failure_rate"] == 1 / 9
    )
    assert calls["provider_failure_rate"] == calls["terminal_parse_failure_rate"] == 0
    assert calls["provider_summaries"] == 8
    assert len(report["by_model_and_effort"]) == 3
    assert sum(row["physical_attempts"] for row in report["by_model_and_effort"]) == 9
    assert record["unknowns"]["must_checks"] > 0
    report = ops.operations([run], code_commit=REV)
    assert only(report)["worker_exact_id_rate"] is None
    assert only(report)["canary_hit_prompts"] is None


def test_missing_records_remain_visible(packet):
    _, run, *_ = packet
    report = ops.operations([run], code_commit=REV)
    assert len(report["cells"]) == 36
    assert (
        len(
            [
                s
                for s in report["cells"]
                if s["condition"].endswith("flagship") and s["record"] is None
            ]
        )
        == 9
    )
    assert only(report)["calls"] is None and only(report)["unknowns"] is None
    assert only(report)["final_id_coverage"] is None
    assert all(row["runtime_unknown_rate"] is None for row in report["by_condition"])
    assert report["by_model_and_effort"] == []
    with pytest.raises(ValueError, match="duplicate"):
        ops.operations([run, run], code_commit=REV)


@pytest.mark.parametrize(
    "change",
    [
        {"condition": "toy"},
        {"condition": "anthropic-flagship"},
        {"episode_id": "eval-01-rfc9700"},
        {"episode_sha256": "0" * 64},
        {"replicate": False},
        {"replicate": 1},
        {"status": "running"},
        {"code_commit": "bbbbbbb"},
        {"effort": "high"},
        {"resolution": "open_discussion"},
        {"condition": "hidden"},
        {"successor_model": "wrong-model"},
        {"triad_worker": "rag"},
    ],
)
def test_reject_foreign_or_stale_run(packet, change):
    _, run, *_ = packet
    path = run / "run.json"
    path.write_text(json.dumps(json.loads(path.read_bytes()) | change))
    with pytest.raises(ValueError):
        ops.operations([run], code_commit=REV)


def test_unknown_counts_pool_actual_denominators(packet, tmp_path):
    _, run, *_ = packet
    second = tmp_path / "second"
    second.mkdir()
    meta = json.loads((run / "run.json").read_bytes())
    other = ops.PILOTS[1]
    copied = meta | {
        "run_id": "synthetic-2",
        "episode_id": other,
        "episode_sha256": ops.digest(ops._plan()[1][other].model_dump_json()),
    }
    (second / "run.json").write_text(json.dumps(copied))
    for directory, data, denom, unknown in [
        (run, meta, 10, 1),
        (second, copied, 90, 0),
    ]:
        raw = {name: 0 for name in ops.COUNTS}
        raw.update({k: data[k] for k in ("run_id", "episode_id", "condition")})
        raw.update(
            must_checks=denom,
            unknown_must=unknown,
            runtime_unknowns=unknown,
            unverified=unknown,
        )
        (directory / "unknowns.json").write_text(json.dumps(raw))
    report = ops.operations([run, second], code_commit=REV)
    (group,) = [row for row in report["by_condition"] if row["condition"] == "soc-low"]
    assert group["runtime_unknown_rate"] == 0.01
    assert group["unknown_reports"] == 2
    assert "pilot_b_unknowns_pass" not in json.dumps(report)
    (run / "unknowns.json").write_bytes((second / "unknowns.json").read_bytes())
    with pytest.raises(ValueError, match="different run"):
        ops.operations([run], code_commit=REV)


def test_changed_cache_or_prompt_refused(recorded):
    run, cache = recorded
    with closing(sqlite3.connect(cache)) as db, db:
        db.execute("UPDATE calls SET reply=json_set(reply,'$.input_tokens',999)")
    with pytest.raises(ValueError, match="cached draft"):
        ops.operations([run], code_commit=REV, cache=cache)
    prompt = next(run.glob("triad-prompt-*.json"))
    data = json.loads(prompt.read_bytes())
    data["messages"][0]["content"] += "modified"
    prompt.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="logged request"):
        ops.operations([run], code_commit=REV)


def test_cache_client_terminal_parse_and_unmatched_call(packet):
    _, run, spec, _ = packet

    def event(call, source, attempt, outcome, tokens):
        return {
            "run_id": spec.run_id,
            "call_id": call,
            "cache_key": "a" * 64,
            "source": source,
            "attempt": attempt,
            "outcome": outcome,
            "input_tokens": tokens,
            "output_tokens": 0,
            "estimated_cost_usd": 0,
            "latency_seconds": 0.125,
        }

    rows = [
        event("meaning/1", "provider", 1, "parse_failed", 5),
        event("meaning/1", "provider", 2, "parse_failed", 10),
        event("meaning/1", "provider", None, "parse_failed", 15),
        event("meaning/2", "cache", None, "ok", 110),
        event("meaning/3", "client", None, "budget_exhausted", 0),
        event("meaning/4", "provider", 1, "server_error", 0),
    ]
    path = run / "calls.jsonl.gz"

    def save(items):
        path.write_bytes(
            gzip.compress("".join(json.dumps(r) + "\n" for r in items).encode())
        )

    save(rows)
    report = ops.operations([run], code_commit=REV, canaries=["unique"])
    assert only(report)["canary_hit_prompts"] is None
    (row,) = report["by_model_and_effort"]
    assert row["model"] is None
    assert row["provider_summaries"] == row["repeated_parse_failures"] == 1
    assert row["terminal_parse_failure_rate"] == 1
    assert row["logged_input_tokens"] == 15
    assert row["zero_token_attempts"] == row["missing_summaries"] == 1
    assert row["cache_summaries"] == row["client_summaries"] == 1
    for malformed in (
        rows + [rows[-1]],
        rows + [rows[2]],
        [rows[0] | {"run_id": "other"}],
        [rows[0] | {"source": "cache"}],
        rows[:2] + [rows[2] | {"input_tokens": 17}],
    ):
        save(malformed)
        with pytest.raises(ValueError):
            ops.operations([run], code_commit=REV)


def test_partial_cache_denominators_and_inexact_draft_ids(recorded):
    run, cache = recorded
    with closing(sqlite3.connect(cache)) as db, db:
        db.execute("DELETE FROM calls WHERE rowid=(SELECT min(rowid) FROM calls)")
        rid, raw = db.execute("SELECT rowid,reply FROM calls LIMIT 1").fetchone()
        reply = json.loads(raw)
        payload = json.loads(reply["raw_text"])
        payload["sentences"][0]["sentence_id"] = "unexpected"
        reply["raw_text"] = json.dumps(payload)
        db.execute("UPDATE calls SET reply=? WHERE rowid=?", (json.dumps(reply), rid))
    row = only(
        ops.operations([run], code_commit=REV, cache=cache, canaries=["absent-marker"])
    )
    assert row["worker_drafts_checked"] == 7
    assert row["worker_exact_id_rate"] == 6 / 7
    assert row["canary_hit_prompts"] == 0
    assert row["final_id_coverage"] == 1
    (run / "assembly.json").write_text('{"status":"completed","accepted":false}')
    with pytest.raises(ValueError, match="assembly"):
        ops.operations([run], code_commit=REV)


def test_cli_empty_inventory_and_bad_markers(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr("sys.argv", ["pilot_operations", "--code-commit", REV])
    ops.main()
    report = json.loads(capsys.readouterr().out)
    assert report["missing_runs"] == 36 and report["calls"] is None
    path = tmp_path / "markers.json"
    path.write_text(json.dumps({"secret": MARKER}))
    monkeypatch.setattr(
        "sys.argv", ["pilot_operations", "--code-commit", REV, "--canaries", str(path)]
    )
    with pytest.raises(SystemExit):
        ops.main()
    assert MARKER not in capsys.readouterr().err


def test_all_cells_and_paired_align_positions(packet, tmp_path):
    """Terminal metadata only. No invented calls, outputs or provider receipts."""
    _, run, *_ = packet
    base = json.loads((run / "run.json").read_bytes())
    slots, episodes, roles, _ = ops._plan()
    directories = []
    for (name, condition), slot in slots.items():
        directory = tmp_path / f"test-{name}-{condition}"
        directory.mkdir()
        meta = json.loads(json.dumps(base)) | {
            "run_id": directory.name,
            "condition": condition,
            "effort": slot["effort"],
            "episode_id": name,
            "episode_sha256": ops.digest(episodes[name].model_dump_json()),
        }
        if slot["arm"] == "reference":
            meta = {
                k: v
                for k, v in meta.items()
                if k in ops._BoundRun.model_fields or k in {"episode_sha256", "status"}
            }
            meta.update(
                initial_model=slot["model"],
                successor_model=roles[condition.removesuffix("-flagship")]["successor"],
                effort="high",
                package_sha256=slot["package_sha256"],
                memory_policy_sha256="1" * 64,
                memory_implementation="synthetic.LocalMemory",
            )
        if slot.get("memory") == "rag":
            meta["triad_worker"] = "0" * 64
        if slot["arm"] == "form":
            meta["resolution"] = condition
        if slot["arm"] == "align":
            template = read_yaml(
                ops.ROOT / "config/m3-runtime.example.yaml", CooperationSettings
            )
            meta["cooperation"] = template.model_dump(mode="json") | {
                "visibility": condition,
                "prompts": {
                    "tokenizers": {
                        "test": {
                            "identifier": "synthetic",
                            "sha256": "0" * 64,
                            "path": "unused",
                        }
                    }
                },
            }
            meta["model_protocol"]["team"]["replacements"] = {
                roles[f]["member"]: roles[f]["successor"]
                for f in ("google", "anthropic")
            }
        (directory / "run.json").write_text(json.dumps(meta))
        directories.append(directory)
    report = ops.operations(directories, code_commit=REV)
    assert report["observed_runs"] == 36 and report["missing_runs"] == 0
    assert report["run_status_counts"] == {"failed": 36}
    assert report["calls"] is None and report["by_model_and_effort"] == []
    path = tmp_path / f"test-{NAME}-announced" / "run.json"
    changed = json.loads(path.read_bytes())
    changed["cooperation"]["episode_position"] = 7
    path.write_text(json.dumps(changed))
    with pytest.raises(ValueError, match="unpaired"):
        ops.operations(directories, code_commit=REV)


@pytest.fixture
def reference(packet, tmp_path):
    public, _, _, _ = packet
    slots, episodes, roles, _ = ops._plan()
    episode = episodes[NAME]
    slot = ReferenceSlot.model_validate(slots[NAME, "google-flagship"])
    spec = ReferenceSpec(
        slot=slot,
        run_id="reference-test",
        code_commit=REV,
        effort="high",
        memory_policy_sha256="b" * 64,
    )
    models = (slot.model, roles["google"]["successor"])
    directory = tmp_path / "reference"
    cache = ResponseCache(tmp_path / "reference-cache.sqlite")
    scheduled = iter(episode.events.chunks)

    class LocalReference:
        async def generate(self, request):
            assert request.schema_name == "ChunkOutput"
            (sid,) = next(scheduled).sentence_ids
            output = {"sentences": [{"sentence_id": sid, "text": "Örnek."}]}
            return Reply(
                outcome=Outcome.OK,
                raw_text=json.dumps(output),
                input_tokens=3,
                output_tokens=2,
                usage_reported=True,
            )

    client = ModelClient(
        run_id=spec.run_id,
        run_dir=directory,
        mode=Mode.RECORD_MISSING,
        cache=cache,
        routes={model: Route("google", LocalReference()) for model in models},
        prices={
            model: Price(input_per_million=1, output_per_million=2) for model in models
        },
        provider_limits={"google": ProviderLimits(requests_per_minute=1e12)},
        limits=RunLimits(token_cap=1000),
    )
    checker = Checker()
    result = asyncio.run(
        run_reference_episode(
            public,
            directory,
            spec=spec,
            packages={
                NAME: {
                    "package_sha256": slot.package_sha256,
                    "public_sha256": _public_digest(public),
                }
            },
            model_tiers=roles,
            experiment=ExperimentSettings(),
            client=client,
            memory=RAGMemory(HashEmbedder(), checker, episode=episode),
            checker=checker,
            draft_intervention=None,
        )
    )
    assert result.status == "completed"
    return directory, cache.path, models


def test_reference_actual_recording_and_incomplete_delivery_evidence(reference):
    directory, cache, models = reference
    report = ops.operations(
        [directory], code_commit=REV, cache=cache, canaries=[MARKER]
    )
    record = only(report)
    assert record["reference"]["memory_policy_sha256"] == "b" * 64
    assert record["candidate_source"] == "journal"
    assert record["effort"] == "high"
    assert record["matched_reference_deliveries"] == 4
    assert record["canary_hit_prompts"] is None
    assert record["worker_drafts_checked"] == 4 and record["worker_exact_id_rate"] == 1
    assert record["calls"]["logged_input_tokens"] == 12
    assert {
        r["model"]: r["physical_attempts"] for r in report["by_model_and_effort"]
    } == dict.fromkeys(models, 2)
    assert report["missing_runs"] == 35
    (directory / "delivered_decisions.jsonl").unlink()
    report = ops.operations([directory], code_commit=REV, cache=cache)
    assert only(report)["unattributed_calls"] == 4
    assert only(report)["worker_exact_id_rate"] is None
    assert report["by_model_and_effort"][0]["model"] is None
    (directory / "calls.jsonl.gz").unlink()
    assert ops.operations([directory], code_commit=REV)["calls"] is None


def test_reference_drift_rejected(reference):
    directory, cache, models = reference
    path = directory / "run.json"
    meta = json.loads(path.read_bytes())
    for altered in [
        {"package_sha256": "a" * 64},
        {"initial_model": models[1]},
        {"successor_model": models[0]},
        {"triad_worker": "other"},
        {"effort": "low"},
        {"memory_policy_sha256": "c" * 64},
        {"memory_implementation": ""},
    ]:
        path.write_text(json.dumps(meta | altered))
        with pytest.raises(ValueError):
            ops.operations([directory], code_commit=REV)
    path.write_text(json.dumps(meta))
    delivery = directory / "delivered_decisions.jsonl"
    lines = delivery.read_text().splitlines()
    for change in ({"model": models[1]}, {"prompt_hash": "d" * 64}, {"round": 3}):
        delivery.write_text(
            "\n".join([json.dumps(json.loads(lines[0]) | change), *lines[1:]])
        )
        with pytest.raises(ValueError, match="invalid reference delivery"):
            ops.operations([directory], code_commit=REV, cache=cache)
