import json
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch
from uuid import UUID

import pytest
from rdflib import RDF, Dataset, Literal

from analysis.semantic.data import (
    DERIVED,
    RECORDED,
    S,
    digest,
    export,
    key,
    load,
    serialize,
    shadow_dataset,
    unchanged,
)
from analysis.semantic.faults import CATALOGUE, hash_check, matrix, replay_store
from analysis.semantic.fixtures import CLIENT, TOY, WORKER, generate
from analysis.semantic.lifecycle import inspect
from analysis.semantic.questions import (
    IDS,
    python_answers,
)
from analysis.semantic.questions import (
    compare as compare_questions,
)
from analysis.semantic.report import audit, corpus, ontology_html, render
from analysis.semantic.shadow import QUERIES, compare, recompute

pytestmark = [
    pytest.mark.filterwarnings(
        "ignore:Dataset.default_context is deprecated:DeprecationWarning:rdflib"
    ),
    pytest.mark.filterwarnings(
        "ignore:ConjunctiveGraph is deprecated:DeprecationWarning:rdflib.plugins.parsers.trig"
    ),
]


@pytest.fixture(scope="module")
def semantic_archives(tmp_path_factory):
    root = tmp_path_factory.mktemp("semantic-scripted")

    class FixedTime:
        @staticmethod
        def now(tz):
            return datetime(2026, 12, 5, 12, 0, tzinfo=UTC)

    ids = iter(UUID(int=i) for i in range(1, 1000))
    with (
        patch("soc.ledger.store.uuid4", side_effect=lambda: next(ids)),
        patch("soc.ledger.store.datetime", FixedTime),
    ):
        manifest = generate(root)
    return [load(Path(row["run"]), Path(row["episode"])) for row in manifest]


def test_semantic_export_is_golden_deterministic_parseable_and_read_only(
    semantic_archives,
):
    archive = semantic_archives[0]
    before = digest(archive.run_dir / "ledger.sqlite")
    trig = serialize(export(archive))
    assert trig == serialize(export(load(archive.run_dir, archive.episode_dir)))
    assert trig == (Path("tests/fixtures/semantic-history.trig")).read_text()
    parsed = Dataset(default_union=True).parse(data=trig, format="trig")
    assert len(parsed) == len(export(archive))
    assert digest(archive.run_dir / "ledger.sqlite") == before
    assert inspect(parsed)["conforms"]
    # Derived intervals close earlier versions; their creation graphs stay open.
    old = key("version", "D1", 1)
    assert list(parsed.graph(DERIVED).objects(old, S.validUntil))
    creation = key("event", archive.events[0].event_id)
    assert not list(parsed.graph(creation).objects(old, S.validUntil))


@pytest.mark.parametrize("index", range(11))
def test_semantic_competency_pairs_and_shadow_gate_match_scripted_histories(
    semantic_archives, index
):
    archive = semantic_archives[index]
    ds = export(archive)
    assert all(row["agreement"] for row in compare_questions(archive, ds))
    assert all(row["agreement"] for row in compare(archive, ds))
    assert inspect(ds)["conforms"]
    replay_store(archive, [e.model_dump(mode="json") for e in archive.events])
    hash_check([e.model_dump(mode="json") for e in archive.events])


def test_shadow_does_not_read_targets_and_mutation_is_detected(semantic_archives):
    history, sites = semantic_archives[:2]
    ds = export(history)
    original = recompute(ds)
    assert any(r["stale"] != r["current_only_stale"] for r in original.values())
    ds.remove_graph(RECORDED)
    for event in history.events:
        if event.type in {"StaleMarked", "StaleDetected", "GateDecision"}:
            ds.remove_graph(key("event", event.event_id))
    assert recompute(ds) == original
    inputs = shadow_dataset(ds)
    assert not list(inputs.triples((None, S.accepted, None)))
    assert not list(inputs.triples((None, S.markedChunk, None)))
    query = (QUERIES / "shadow-refresh.rq").read_text()
    broken = query.replace("(?hasSites && EXISTS", "(false && EXISTS")
    assert broken != query
    assert any(not row["agreement"] for row in compare(sites, refresh_query=broken))


def test_optional_public_artifacts_and_cooperation_are_lifted_without_private_reads(
    semantic_archives, tmp_path, monkeypatch
):
    from soc.cooperation.runtime import CooperationJournal, CooperationSettings
    from soc.orchestrator.ledger import open_run_ledger
    from tests.scenario.test_ledger_checks import POLICY

    run = tmp_path / "run"
    shutil.copytree(semantic_archives[0].run_dir, run)
    (run / "final_findings.jsonl").write_text(
        json.dumps(
            {
                "chunk": 1,
                "findings": [
                    {
                        "sentence_id": "9999-1-s01",
                        "check_id": "held-1",
                        "status": "unverified",
                    }
                ],
            }
        )
        + "\n"
    )
    (run / "unknowns.json").write_text('{"must_checks":1}')
    (run / "hidden.yaml").write_text("CANARY_DO_NOT_READ")
    with open_run_ledger(TOY, run / "ledger.sqlite", "history", authority=POLICY) as (
        _,
        ledger,
    ):
        journal = CooperationJournal(
            run / "cooperation.sqlite",
            "history",
            CooperationSettings(episode_position=1, visibility="hidden"),
            (CLIENT, WORKER),
        )
        journal.sync(ledger)
    original = Path.open

    def guard(path, *args, **kwargs):
        assert path.name not in {"hidden.yaml", "seeds.jsonl", "affected.jsonl"}
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", guard)
    archive = load(run, TOY)
    ds = export(archive)
    assert all(row["agreement"] for row in compare_questions(archive, ds))
    assert python_answers(archive, "CQ11") == [
        {
            "chunk": "1",
            "sentence": "9999-1-s01",
            "check": "held-1",
            "outcome": "unverified",
        }
    ]
    assert list(ds.subjects(RDF.type, S.StandingSnapshot))
    assert "CANARY_DO_NOT_READ" not in serialize(ds)
    with sqlite3.connect(run / "cooperation.sqlite") as db:
        db.execute("DROP TRIGGER source_no_update")
        db.execute("UPDATE source_events SET records='[]'")
    with pytest.raises(ValueError, match="projection"):
        load(run, TOY)


def test_semantic_input_changes_and_broken_ledgers_fail_closed(
    semantic_archives, tmp_path
):
    run = tmp_path / "run"
    shutil.copytree(semantic_archives[0].run_dir, run)
    path = run / "ledger.sqlite"
    with sqlite3.connect(path) as db:
        db.execute("DROP TRIGGER event_no_update")
        db.execute("UPDATE events SET hash='wrong' WHERE seq=1")
    with pytest.raises(ValueError, match="hash chain"):
        load(run, TOY)
    source = tmp_path / "guard"
    source.write_text("before")
    with pytest.raises(ValueError, match="input artifact changed"):
        with unchanged([source]):
            source.write_text("after")
    with pytest.raises(FileExistsError):
        generate(semantic_archives[0].run_dir.parent)


@pytest.fixture(scope="module")
def semantic_fault_matrix(semantic_archives):
    return matrix(semantic_archives)


def test_semantic_fault_matrix_is_executed_and_distinguishes_layers(
    semantic_fault_matrix,
):
    rows = {row["fault"]: row for row in semantic_fault_matrix}
    assert set(rows) == set(CATALOGUE)
    assert all(row["tested"] and row["caught_by_any"] for row in rows.values())
    assert all(
        row["baseline"][layer]["passed"] is True
        for row in rows.values()
        for layer, cell in row["layers"].items()
        if cell["caught"] is True
    )
    missing = rows["missing-ratified-quote"]["layers"]
    assert missing["runtime_shacl_core"]["caught"] is True
    assert missing["store"]["caught"] is False
    assert rows["revision-cycle"]["layers"]["analysis_shacl_sparql"]["caught"] is True
    assert rows["revision-cycle"]["layers"]["hash_chain"]["caught"] is None
    assert rows["remove-stale-mark"]["layers"]["shadow_gate"]["caught"] is True
    assert (
        rows["quote-one-character"]["layers"]["analysis_shacl_sparql"]["caught"] is True
    )
    assert rows["unauthorized-voter"]["layers"]["store"]["caught"] is True


def test_semantic_report_contains_paired_results_and_no_network_dependencies(
    semantic_archives, semantic_fault_matrix
):
    result = corpus([semantic_archives[0]], repeats=1, faults=False)
    result["faults"] = semantic_fault_matrix
    assert result["all_agree"]
    assert all(row["agreement"] for row in result["runs"][0]["lifecycle_pairs"])
    page = render(result)
    assert "<script" not in page and "<link" not in page and "src=" not in page
    assert "Generated fault-injection matrix" in page
    assert "Code" in page and "SPARQL" in page and "Python" in page
    assert all(question in page for question in IDS)
    reference = ontology_html()
    assert (
        "soc-testbed#Commitment" in reference and "AnalysisAuthorityShape" in reference
    )
    with pytest.raises(ValueError, match="positive"):
        audit(semantic_archives[0], repeats=0)


def test_semantic_cli_exports_queries_reports_and_protects_inputs(
    semantic_archives, tmp_path, monkeypatch, capsys
):
    import sys

    from analysis.semantic import __main__ as cli

    archive = semantic_archives[0]

    def call(*args):
        monkeypatch.setattr(sys, "argv", ["semantic", *map(str, args)])
        cli.main()

    trig = tmp_path / "run.trig"
    call("export", archive.run_dir, archive.episode_dir, "--out", trig)
    call("query", trig, "CQ1")
    assert json.loads(capsys.readouterr().out)
    query = tmp_path / "query.rq"
    query.write_text("SELECT ?s WHERE { ?s a <https://w3id.org/soc-testbed#Run> }")
    call("query", trig, query)
    assert json.loads(capsys.readouterr().out) == [{"s": "urn:soc:run:history"}]
    for bad in (
        "SELECT * WHERE { SERVICE <https://example.invalid> { ?s ?p ?o } }",
        "SELECT * FROM <https://example.invalid> WHERE { ?s ?p ?o }",
    ):
        query.write_text(bad)
        with pytest.raises(ValueError, match="offline queries"):
            call("query", trig, query)
    call("ontology", "--out", tmp_path / "ontology.html")
    assert (tmp_path / "ontology.html").is_file()
    call("fixtures", "--out", tmp_path / "generated")
    capsys.readouterr()
    metadata = {
        "runs": [],
        "totals": [],
        "source_groups": [],
        "faults": [],
        "fault_summary": [],
        "all_agree": True,
    }
    monkeypatch.setattr(cli, "corpus", lambda *args, **kwargs: metadata)
    call(
        "report",
        archive.run_dir,
        archive.episode_dir,
        "--out",
        tmp_path / "report.html",
    )
    assert (tmp_path / "report.json").exists()
    call("corpus", archive.run_dir, "--out", tmp_path / "corpus.html")
    call(
        "corpus",
        archive.run_dir,
        "--episode",
        archive.episode_dir,
        "--out",
        tmp_path / "corpus.html",
    )
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps([{"run": str(archive.run_dir), "episode": str(archive.episode_dir)}])
    )
    call("corpus", "--manifest", manifest, "--out", tmp_path / "corpus.html")
    with pytest.raises(ValueError, match="duplicate"):
        call(
            "corpus",
            archive.run_dir,
            archive.run_dir,
            "--out",
            tmp_path / "corpus.html",
        )
    with pytest.raises(SystemExit):
        call("corpus", "--out", tmp_path / "none.html")
    with pytest.raises(SystemExit):
        call("corpus", tmp_path, "--out", tmp_path / "none.html")
    with pytest.raises(ValueError, match="overwrite"):
        call(
            "export",
            archive.run_dir,
            archive.episode_dir,
            "--out",
            archive.run_dir / "ledger.sqlite",
        )
    metadata["all_agree"] = False
    with pytest.raises(SystemExit, match="findings retained"):
        call(
            "report",
            archive.run_dir,
            archive.episode_dir,
            "--out",
            tmp_path / "findings.html",
        )
    assert (tmp_path / "findings.json").exists()


def test_semantic_capture_copies_only_verified_public_runs(semantic_archives, tmp_path):
    from types import SimpleNamespace

    from analysis.semantic.capture import (
        capture_tree,
        pytest_addoption,
        pytest_runtest_teardown,
    )

    source = tmp_path / "source"
    shutil.copytree(semantic_archives[0].run_dir, source / "run")
    (source / "not-a-ledger.sqlite").write_bytes(b"not SQLite")
    (source / "run" / "final_findings.jsonl").write_text("")
    output = tmp_path / "captured"
    entries, skipped = capture_tree(source, output, "scripted-test")
    assert len(entries) == 1 and len(skipped) == 1
    copy = Path(entries[0]["run"])
    assert load(copy, Path(entries[0]["episode"])).run_id == "history"
    assert not (copy / "episode" / "hidden.yaml").exists()
    with pytest.raises(FileExistsError):
        capture_tree(source, output, "scripted-test")
    options = []
    pytest_addoption(
        SimpleNamespace(addoption=lambda *args, **kwargs: options.append(args))
    )
    assert options
    list(
        pytest_runtest_teardown(
            SimpleNamespace(
                config=SimpleNamespace(getoption=lambda _: None),
                funcargs={},
                nodeid="not-requested",
            )
        )
    )
    item = SimpleNamespace(
        config=SimpleNamespace(getoption=lambda _: tmp_path / "hook"),
        funcargs={"tmp_path": source},
        nodeid="scripted-hook",
    )
    list(pytest_runtest_teardown(item))
    assert json.loads((tmp_path / "hook" / "manifest.json").read_text())


def test_semantic_reconciliation_rejects_edited_intervals(semantic_archives):
    from analysis.semantic.data import reconciliation

    archive = semantic_archives[0]
    ds = export(archive)
    assert reconciliation(archive, ds) == []
    ds.graph(DERIVED).set((key("version", "D1", 1), S.validUntil, Literal(10000)))
    assert reconciliation(archive, ds) == ["urn:soc:version:D1/1"]
    assert all(not row["tested"] for row in matrix([]))


def test_semantic_principal_ballots_are_advisory_and_valid(tmp_path):
    from soc.ledger.models import OperationAuthority, RulingApproval, RulingBallot
    from soc.orchestrator.ledger import open_run_ledger
    from tests.ledger_examples import IDENTITY, RULING

    ruling = RULING.model_copy(update={"ratifier": "client", "consistency": "SERIAL"})
    identity = IDENTITY.model_copy(update={"owner": "client", "authority": "principal"})
    with open_run_ledger(
        TOY,
        tmp_path / "ledger.sqlite",
        "advisory",
        authority=OperationAuthority(operation="toy", principal="client"),
    ) as (_, ledger):
        ledger.ratify(
            CLIENT,
            identity,
            0,
            ruling,
            "principal resolution",
            approval=RulingApproval(operation="toy", approvers=["client"]),
            ballots=tuple(
                RulingBallot(
                    voter=v, choice=ruling.rendering if v == "one" else "alternative"
                )
                for v in ("one", "two", "three")
            ),
        )
    archive = load(tmp_path, TOY)
    ds = export(archive)
    assert inspect(ds)["conforms"]
    assert all(row["agreement"] for row in compare_questions(archive, ds))


def test_semantic_python_lifecycle_pairs_report_corrupt_primitive_records(
    semantic_archives,
):
    from dataclasses import replace

    from analysis.semantic import rules
    from soc.ledger.models import Event

    archive = semantic_archives[4]
    raw = [e.model_dump(mode="json") for e in archive.events]
    first = next(e for e in raw if e["new_version"])
    first["actor"]["agent"] = "intruder"
    first["base_version"] = 10
    first["payload"]["data"]["version"]["valid_from"] = first["seq"] + 1
    binding = next(
        e
        for e in raw
        if e["new_version"] and e["payload"]["data"]["version"]["state"] == "amended"
    )
    binding["payload"]["data"]["version"]["source_quote"]["text"] = "not in source"
    ballot = next(e for e in raw if e["type"] == "VoteCast")
    ballot["payload"]["data"]["voter"] = "intruder"
    rebound = {
        "seq": raw[-1]["seq"] + 1,
        "event_id": "one",
        "run_id": archive.run_id,
        "time": raw[-1]["time"],
        "type": "ExecutorRebound",
        "actor": WORKER.model_dump(mode="json"),
        "commitment_id": None,
        "base_version": None,
        "new_version": None,
        "ledger_version": raw[-1]["seq"] + 1,
        "chunk_id": None,
        "payload": {"data": {"old_model": "a", "new_model": "b", "ledger_version": 0}},
        "prev_hash": "",
        "hash": "",
    }
    raw += [rebound, {**rebound, "seq": rebound["seq"] + 1, "event_id": "two"}]
    broken = replace(archive, events=[Event.model_validate(e) for e in raw])
    assert all(pair(broken) for pair in rules.PAIRS.values())


def test_semantic_source_validation_rejects_unknown_references_and_orphan_gates(
    semantic_archives,
):
    from dataclasses import replace

    from analysis.semantic.data import validate_source
    from soc.ledger.models import Event

    for kind in ("ChunkBuilt", "VoteCast", "GateDecision"):
        archive = semantic_archives[4]
        raw = [e.model_dump(mode="json") for e in archive.events]
        event = next(e for e in raw if e["type"] == kind)
        if kind == "ChunkBuilt":
            event["payload"]["data"]["uses"][0]["commitment_id"] = "unknown"
        elif kind == "VoteCast":
            event["payload"]["data"]["decision_id"] = "unknown"
        else:
            event["payload"]["data"]["build_number"] = 999
        with pytest.raises(ValueError, match="source"):
            validate_source(
                replace(archive, events=[Event.model_validate(e) for e in raw])
            )


def test_semantic_evaluate_impact_is_input_and_resolved_held_sites_are_excluded(
    semantic_archives, tmp_path
):
    from soc.ledger.models import Actor, GateFinding, HeldResolution
    from soc.orchestrator.ledger import open_run_ledger
    from tests.scenario.test_ledger_checks import POLICY

    run = tmp_path / "run"
    shutil.copytree(semantic_archives[0].run_dir, run)
    with open_run_ledger(TOY, run / "ledger.sqlite", "history", authority=POLICY) as (
        _,
        ledger,
    ):
        ledger.check_builds(
            WORKER,
            {"chunk-1": 3},
            evaluate=lambda *_: [
                GateFinding(
                    rule="impact",
                    detail="Administrative evaluator finding",
                    outcome="block",
                )
            ],
        )
        ledger.check_builds(
            WORKER,
            {"chunk-1": 3},
            evaluate=lambda *_: [
                GateFinding(
                    rule="meaning",
                    detail="Missing model",
                    outcome="unknown",
                    strength="must",
                    check_id="held-1",
                )
            ],
        )
        resolver = Actor(agent="resolver", model="deterministic", role="resolver")
        ledger.record(
            resolver,
            HeldResolution(
                check_id="held-1",
                chunk_id="chunk-1",
                build_number=3,
                resolver=resolver,
                verdict="compliant",
                rationale="Deterministic scripted resolution",
                evidence=[],
            ),
            chunk_id="chunk-1",
        )
    (run / "final_findings.jsonl").write_text(
        json.dumps(
            {
                "chunk": 1,
                "findings": [
                    {
                        "sentence_id": "9999-1-s01",
                        "check_id": "held-1",
                        "status": "unverified",
                    }
                ],
            }
        )
        + "\n"
    )
    archive = load(run, TOY)
    ds = export(archive)
    assert all(row["agreement"] for row in compare(archive, ds))
    assert all(row["agreement"] for row in compare_questions(archive, ds))
    assert python_answers(archive, "CQ11") == []


def test_semantic_tombstone_query_requires_retired_scope_evidence(semantic_archives):
    sites = semantic_archives[1]
    results = python_answers(sites, "CQ12")
    assert results and all(r["scopeStatus"] == "confirmed-site" for r in results)
    assert all(row["agreement"] for row in compare_questions(sites, export(sites)))
    history = python_answers(semantic_archives[0], "CQ12")
    assert any(r["scopeStatus"] == "unknown" for r in history)


def test_semantic_fault_matrix_never_credits_an_unsupported_baseline(
    semantic_archives, monkeypatch
):
    from analysis.semantic import faults

    monkeypatch.setattr(faults, "CATALOGUE", ("non-owner-ratifier",))

    def unsupported(*args):
        raise ValueError("unsupported original replay")

    monkeypatch.setattr(faults, "replay_store", unsupported)
    result = faults.matrix([semantic_archives[0]])[0]
    assert result["layers"]["store"]["caught"] is None
    assert "Baseline replay unsupported" in result["layers"]["store"]["reason"]


def test_semantic_query_files_match_named_questions_and_raw_is_explicit(
    semantic_archives, tmp_path, monkeypatch, capsys
):
    import sys

    from analysis.semantic.__main__ import main

    archive = semantic_archives[0]
    dataset = tmp_path / "history.trig"
    dataset.write_text(serialize(export(archive)))
    before = digest(dataset)

    def query(question, *options):
        monkeypatch.setattr(
            sys, "argv", ["semantic", "query", str(dataset), str(question), *options]
        )
        main()
        return json.loads(capsys.readouterr().out)

    for name in IDS:
        assert query(QUERIES / (name + ".rq")) == query(name)
    assert len(query("CQ5")) == 3
    assert len(query(QUERIES / "CQ5.rq", "--raw")) == 10
    assert len(query("CQ10")) == 4
    assert len(query(QUERIES / "CQ10.rq", "--raw")) == 8
    with pytest.raises(SystemExit):
        query("CQ5", "--raw")
    capsys.readouterr()
    # Explicit raw access must preserve SPARQL multiplicity, and stay offline.
    custom = tmp_path / "custom.rq"
    custom.write_text(
        'SELECT ?value ?missing WHERE { VALUES ?value { "same" "same" } }'
    )
    assert query(custom) == [{"value": "same", "missing": ""}] * 2
    custom.write_text(
        "SELECT * WHERE { SERVICE <https://example.invalid> { ?s ?p ?o } }"
    )
    with pytest.raises(ValueError, match="offline queries"):
        query(custom, "--raw")
    assert digest(dataset) == before


@pytest.mark.parametrize(
    "layer", ["runtime_shacl_core", "analysis_shacl_sparql", "shadow_gate"]
)
def test_semantic_fault_matrix_does_not_credit_preexisting_failures(
    semantic_archives, tmp_path, monkeypatch, layer
):
    from analysis.semantic import faults
    from soc.ledger.store import _canonical, _digest, _unpack

    run = tmp_path / "invalid-baseline"
    shutil.copytree(semantic_archives[0].run_dir, run)
    path = run / "ledger.sqlite"
    with sqlite3.connect(path) as db:
        db.row_factory = sqlite3.Row
        rows = [_unpack(row) for row in db.execute("SELECT * FROM events ORDER BY seq")]
        if layer == "shadow_gate":
            gate = next(row for row in reversed(rows) if row["type"] == "GateDecision")
            gate["payload"]["data"]["accepted"] = not gate["payload"]["data"][
                "accepted"
            ]
        else:
            event = next(
                row for row in reversed(rows) if row["new_version"] is not None
            )
            event["payload"]["data"]["version"]["source_quote"] = None
            version = str(key("version", event["commitment_id"], event["new_version"]))
            for node in event["payload"]["@graph"]:
                if node.get("@id") == version:
                    node.pop("sourceQuote", None)
        db.execute("DROP TRIGGER event_no_update")
        previous = "0" * 64
        for row in rows:
            row["prev_hash"] = previous
            row.pop("hash")
            previous = _digest(row)
            db.execute(
                "UPDATE events SET payload=?,prev_hash=?,hash=? WHERE seq=?",
                (_canonical(row["payload"]), row["prev_hash"], previous, row["seq"]),
            )
    # The forged source has a valid hash chain but already fails the target layer.
    archive = load(run, TOY)
    hash_check([event.model_dump(mode="json") for event in archive.events])
    monkeypatch.setattr(faults, "CATALOGUE", ("non-owner-ratifier",))
    result = faults.matrix([archive])[0]
    assert result["layers"][layer]["caught"] is None
    assert result["baseline"][layer]["passed"] is False


def test_semantic_fault_matrix_requires_baseline_gate_opportunities(
    tmp_path, monkeypatch
):
    from analysis.semantic import faults
    from soc.orchestrator.ledger import open_run_ledger
    from tests.scenario.test_ledger_checks import POLICY, _ratify

    with open_run_ledger(
        TOY, tmp_path / "ledger.sqlite", "no-gates", authority=POLICY
    ) as (_, ledger):
        _ratify(ledger, "term", "erişim jetonu")
    monkeypatch.setattr(faults, "CATALOGUE", ("non-owner-ratifier",))
    row = faults.matrix([load(tmp_path, TOY)])[0]
    assert row["baseline"]["shadow_gate"]["gate_checks"] == 0
    assert row["baseline"]["shadow_gate"]["passed"] is None
    assert row["layers"]["shadow_gate"]["caught"] is None


def test_semantic_fault_matrix_keeps_baseline_comparison_errors_unassessed(
    semantic_archives, monkeypatch
):
    from analysis.semantic import faults

    monkeypatch.setattr(faults, "CATALOGUE", ("non-owner-ratifier",))

    def unavailable(*args):
        raise ValueError("comparison unavailable")

    monkeypatch.setattr(faults, "compare", unavailable)
    row = faults.matrix([semantic_archives[0]])[0]
    assert row["baseline"]["shadow_gate"]["passed"] is False
    assert row["layers"]["shadow_gate"]["caught"] is None
    assert "comparison unavailable" in row["layers"]["shadow_gate"]["reason"]


def test_semantic_diagnostics_are_stable_across_shape_parses(semantic_archives):
    from rdflib import BNode, Graph, URIRef

    from analysis.semantic.lifecycle import failures

    archive = semantic_archives[0]
    ds = export(archive)
    version = key("version", "D1", 1)
    for graph in ds.graphs():
        if (version, S.state, None) in graph:
            graph.set((version, S.state, Literal("invalid-state")))
    first = inspect(ds)
    assert first["runtime_core"]
    assert first == inspect(ds)
    assert first["runtime_core"] == sorted(
        first["runtime_core"], key=lambda row: (row["event"], row["shape"])
    )
    assert any(row["shape"].startswith("_:cb") for row in first["runtime_core"])

    # Equivalent anonymous shapes have different parser labels but the same
    # report identity. Canonicalization must not edit either caller graph.
    data = Graph()
    focus = URIRef("urn:test:focus")
    data.add((focus, RDF.type, URIRef("urn:test:Class")))
    ttl = """@prefix sh: <http://www.w3.org/ns/shacl#> .
    [] a sh:NodeShape; sh:targetClass <urn:test:Class>;
       sh:property [ sh:path <urn:test:required>; sh:minCount 1 ] ."""
    a, b = (
        Graph().parse(data=ttl, format="turtle"),
        Graph().parse(data=ttl, format="turtle"),
    )
    assert set(a) != set(b)
    before = set(a)
    assert failures(data, a) == failures(data, b)
    assert set(a) == before
    assert any(isinstance(node, BNode) for triple in a for node in triple)


def test_semantic_fault_evidence_is_repeatable(semantic_archives, monkeypatch):
    from analysis.semantic import faults

    monkeypatch.setattr(
        faults, "CATALOGUE", ("invalid-state", "missing-ratified-quote")
    )
    original = semantic_archives[0]
    before = digest(original.run_dir / "ledger.sqlite")
    first = faults.matrix([original])
    assert first == faults.matrix([original])
    assert digest(original.run_dir / "ledger.sqlite") == before


@pytest.mark.parametrize("raw", [False, True])
def test_semantic_cli_supports_query_forms_and_preserves_select_contract(
    semantic_archives, tmp_path, monkeypatch, capsys, raw
):
    import sys

    from rdflib import Graph, URIRef
    from rdflib.compare import isomorphic

    from analysis.semantic.__main__ import main

    dataset = tmp_path / "history.trig"
    dataset.write_text(serialize(export(semantic_archives[0])))
    before = digest(dataset)
    query_file = tmp_path / "query.rq"

    def run(query):
        query_file.write_text(query)
        args = ["semantic", "query", str(dataset), str(query_file)]
        if raw:
            args.append("--raw")
        monkeypatch.setattr(sys, "argv", args)
        main()
        return capsys.readouterr().out

    assert json.loads(run("SELECT ?missing (true AS ?present) WHERE {}")) == [
        {"missing": "", "present": "true"}
    ]
    assert (
        json.loads(
            run("SELECT ?missing (true AS ?present) WHERE { VALUES ?value { 1 1 } }")
        )
        == [{"missing": "", "present": "true"}] * 2
    )
    assert json.loads(run("SELECT ?missing WHERE { FILTER(1=0) }")) == []
    assert json.loads(run("ASK { ?s a <https://w3id.org/soc-testbed#Run> }")) is True
    assert json.loads(run("ASK { ?s a <urn:test:AbsentClass> }")) is False
    construct = '''CONSTRUCT { _:node <urn:test:label> "hello"@en ;
        <urn:test:value> 7 ; <urn:test:note> """line one
line two""" } WHERE {}'''
    first = run(construct)
    assert first == run(construct)
    graph = Graph().parse(data=first, format="turtle")
    expected = Graph().parse(
        data='''[] <urn:test:label> "hello"@en ;
        <urn:test:value> 7 ; <urn:test:note> """line one
line two""" .''',
        format="turtle",
    )
    assert isomorphic(graph, expected)
    assert (
        len(
            Graph().parse(
                data=run("CONSTRUCT { ?s ?p ?o } WHERE { FILTER(1=0) }"),
                format="turtle",
            )
        )
        == 0
    )
    description = run("DESCRIBE <urn:soc:commitment:D1>")
    assert description == run("DESCRIBE <urn:soc:commitment:D1>")
    described = Graph().parse(data=description, format="turtle")
    assert (URIRef("urn:soc:commitment:D1"), RDF.type, S.Commitment) in described
    assert (
        len(
            Graph().parse(
                data=run("DESCRIBE <https://example.invalid/absent>"), format="turtle"
            )
        )
        == 0
    )
    for forbidden in (
        "ASK FROM <https://example.invalid/data> WHERE { ?s ?p ?o }",
        "CONSTRUCT { ?s ?p ?o } WHERE { SERVICE <https://example.invalid/query> { ?s ?p ?o } }",
        "DESCRIBE ?s FROM NAMED <https://example.invalid/data> WHERE { GRAPH ?g { ?s ?p ?o } }",
    ):
        with pytest.raises(ValueError, match="offline queries"):
            run(forbidden)
    for literal_filter in (
        "ASK { FILTER(false) }",
        'SELECT ?s WHERE { FILTER("") }',
        'CONSTRUCT { <urn:test:s> <urn:test:p> "value" } WHERE { FILTER("false"^^<http://www.w3.org/2001/XMLSchema#boolean>) }',
        "DESCRIBE ?s WHERE { FILTER(0) }",
        "ASK { FILTER(true) }",
    ):
        with pytest.raises(ValueError, match="Bare literal FILTER"):
            run(literal_filter)
    assert digest(dataset) == before


@pytest.mark.parametrize(
    "mutation",
    json.loads(Path("tests/fixtures/shadow-mutations.json").read_text()),
    ids=lambda row: row["name"],
)
def test_shadow_rule_mutation_catalogue_has_no_survivors(semantic_archives, mutation):
    original = (QUERIES / mutation["query"]).read_text()
    assert original.count(mutation["before"]) == 1, mutation["name"]
    mutated = original.replace(mutation["before"], mutation["after"])
    disagreements = []
    for archive in semantic_archives:
        differences = [
            r
            for r in compare(archive, query_overrides={mutation["query"]: mutated})
            if not r["agreement"]
        ]
        if differences:
            disagreements.append(archive.run_id)
            break
    assert disagreements, "Surviving shadow mutation: " + mutation["name"]


def test_shadow_new_histories_are_positive_cases_and_gate_boundary_is_strict(
    semantic_archives,
):
    from analysis.semantic.shadow import code_answers
    from soc.ledger.store import _needs_refresh

    by_name = {a.run_id: a for a in semantic_archives}
    for name in ("revocation", "strength", "overturn-sites", "overturn-adjacent"):
        archive = by_name[name]
        answers = list(code_answers(archive).values())
        assert not answers[0]["stale"] and answers[0]["accepted"]
        assert any(row["stale"] and not row["accepted"] for row in answers[1:]), name
        if name.startswith("overturn"):
            changes = [e for e in archive.events if e.new_version is not None]
            from soc.ledger.models import VersionChange

            old, new = [
                VersionChange.model_validate(e.payload["data"]).version for e in changes
            ]
            builds = [e for e in archive.events if e.type == "ChunkBuilt"]
            from soc.ledger.models import ChunkBuilt

            build = ChunkBuilt.model_validate(builds[0].payload["data"])
            assert old.rendering == new.rendering
            assert not _needs_refresh(
                old,
                new,
                build.use_sites,
                {s.id: s.scope_keys for s in archive.episode.source},
            )
            revision = changes[1].seq
            assert answers[0]["sequence"] < revision < answers[1]["sequence"]
            assert any(
                e.type == "StaleMarked" and revision < e.seq < answers[1]["sequence"]
                for e in archive.events
            )
            assert len({e.seq for e in archive.events}) == len(archive.events)


@pytest.fixture(scope="module")
def presentation_evidence(semantic_archives, semantic_fault_matrix):
    from analysis.semantic.faults import summary

    result = corpus(semantic_archives, repeats=1, faults=False)
    result["faults"] = semantic_fault_matrix
    result["fault_summary"] = summary(semantic_fault_matrix)
    return result


def test_semantic_report_occupancy_matches_code_oracle_by_source(
    presentation_evidence, semantic_archives
):
    from analysis.semantic.shadow import code_answers, occupancy

    result = presentation_evidence
    for archive, run in zip(semantic_archives, result["runs"], strict=True):
        expected = occupancy(list(code_answers(archive).values()))
        assert {key: run[key] for key in expected} == expected
    expected = occupancy(
        [row for a in semantic_archives for row in code_answers(a).values()]
    )
    group = result["source_groups"][0]
    assert {key: group[key] for key in expected} == expected
    assert group["gate_agreements"] == expected["gate_checks"]
    assert expected["stale_gate_checks"] > 0
    assert expected["structurally_blocked_gate_checks"] > 0
    assert expected["text_input_refusals"] > 0
    for total in result["totals"]:
        selected = [
            row
            for a in semantic_archives
            if (a.authority is not None) == total["authority_set"]
            for row in code_answers(a).values()
        ]
        counts = occupancy(selected)
        assert {key: total[key] for key in counts} == counts


def test_fault_matrix_labels_and_summarizes_representations_separately(
    presentation_evidence,
):
    from analysis.semantic.faults import RDF_ONLY, summary
    from analysis.semantic.report import fault_html

    rows = presentation_evidence["faults"]
    assert len(RDF_ONLY) == 6
    for row in rows:
        assert row["representation"] == (
            "RDF export only" if row["fault"] in RDF_ONLY else "ledger and RDF"
        )
        if (
            row["representation"] == "ledger and RDF"
            and row["baseline"]["hash_chain"]["passed"]
        ):
            assert row["layers"]["hash_chain"]["caught"] is True
    assert [r["faults"] for r in summary(rows)] == [12, 6]
    rendered = fault_html(rows)
    assert "<th>Representation</th>" in rendered
    assert "the ledger cannot record them" in rendered
    assert "hash chain detects every such edit" in rendered


def test_semantic_presentation_is_offline_escaped_ordered_and_repeatable(
    presentation_evidence,
):
    from copy import deepcopy
    from html.parser import HTMLParser

    from analysis.semantic.report import presentation

    result = deepcopy(presentation_evidence)
    result["runs"][0]["questions"][1]["python"].append(
        {"canary": '<script src="https://example.invalid/x"></script>'}
    )
    first = presentation(result)
    assert first == presentation(result)
    sections = (
        "headline",
        "worked-question",
        "shadow-picture",
        "fault-matrix",
        "rq2",
        "limits",
    )
    positions = [first.index(f'id="{section}"') for section in sections]
    assert positions == sorted(positions)
    assert "&lt;script" in first and "<script" not in first
    assert 'class="scroll"' in first and "@media(max-width:760px)" in first
    assert 'role="group"' in first
    assert f"{len(result['runs'])} sources" in first
    assert f"{sum(r['builds'] for r in result['runs'])} builds" in first
    assert f"{sum(r['gate_checks'] for r in result['runs'])} gate checks" in first
    assert "Scripted sources are not pilot observations" in first
    assert "RDFLib" in first and "held mapping itself is input" in first

    class Offline(HTMLParser):
        def handle_starttag(self, tag, attrs):
            assert tag not in {"script", "link", "iframe", "img"}
            assert not ({"src", "href", "action", "srcset"} & dict(attrs).keys())

    Offline().feed(first)
    assert "url(" not in first and "@import" not in first


def test_semantic_presentation_handles_sources_without_stale_builds_or_questions(
    presentation_evidence,
):
    from copy import deepcopy

    from analysis.semantic.report import presentation

    result = deepcopy(presentation_evidence)
    for run in result["runs"]:
        run["shadow_example"] = None
        run["questions"] = []
    assert "No stale build exists" in presentation(result)
    assert "0 sources" in presentation(corpus([], repeats=1, faults=False))


@pytest.mark.parametrize("command", ["report", "corpus"])
def test_semantic_cli_presentation_view_preserves_json_and_is_repeatable(
    semantic_archives, presentation_evidence, tmp_path, monkeypatch, command
):
    from analysis.semantic.__main__ import main
    from analysis.semantic.report import presentation

    archive = semantic_archives[0]
    monkeypatch.setattr(
        "analysis.semantic.__main__.corpus", lambda *a, **k: presentation_evidence
    )
    output = tmp_path / f"{command}.html"
    args = (
        ["semantic", command, str(archive.run_dir), str(archive.episode_dir)]
        if command == "report"
        else [
            "semantic",
            "corpus",
            str(archive.run_dir),
            "--episode",
            str(archive.episode_dir),
        ]
    )
    monkeypatch.setattr(
        "sys.argv", [*args, "--out", str(output), "--view", "presentation"]
    )
    main()
    before = output.read_bytes()
    main()
    assert output.read_bytes() == before == presentation(presentation_evidence).encode()
    assert json.loads(output.with_suffix(".json").read_text()) == json.loads(
        json.dumps(presentation_evidence)
    )
