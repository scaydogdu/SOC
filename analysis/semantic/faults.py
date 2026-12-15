"""Empirical fault matrix. A layer is never credited for an unexecuted check."""

from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from rdflib import RDF, Literal
from rdflib.namespace import PROV

from analysis.semantic.data import DERIVED, S, export, is_structural, key
from analysis.semantic.lifecycle import inspect
from analysis.semantic.shadow import compare
from soc.ledger.models import (
    ChunkBuilt,
    Event,
    ExecutorRebound,
    GateDecision,
    ParticipantRebound,
    Ruling,
    RulingBallot,
    VersionChange,
    VoteCast,
)
from soc.ledger.store import Ledger, _digest

CATALOGUE = (
    "non-owner-ratifier",
    "overlapping-version-interval",
    "gapped-version-interval",
    "revision-cycle",
    "revision-branch",
    "unauthorized-voter",
    "supporter-abstains",
    "quote-one-character",
    "quote-unknown-sentence",
    "missing-ratified-quote",
    "missing-ratified-rule",
    "invalid-state",
    "build-before-used-version",
    "unknown-use-site",
    "overlapping-executor-epochs",
    "remove-stale-mark",
    "flip-recorded-acceptance",
    "remove-authority-binding",
)

RDF_ONLY = frozenset(
    {
        "overlapping-version-interval",
        "gapped-version-interval",
        "revision-cycle",
        "revision-branch",
        "overlapping-executor-epochs",
        "remove-authority-binding",
    }
)


def representation(name):
    return "RDF export only" if name in RDF_ONLY else "ledger and RDF"


def summary(rows):
    return [
        {
            "representation": group,
            "faults": sum(r["representation"] == group for r in rows),
            "tested": sum(r["representation"] == group and r["tested"] for r in rows),
            "caught_by_any": sum(
                r["representation"] == group and r.get("caught_by_any", False)
                for r in rows
            ),
        }
        for group in ("ledger and RDF", "RDF export only")
    ]


def change_property(ds, subject, predicate, value):
    for graph in ds.graphs():
        if (subject, predicate, None) in graph:
            graph.remove((subject, predicate, None))
            if value is not None:
                graph.add((subject, predicate, value))


def inject(archive, name):
    ds = export(archive)
    events = [e.model_dump(mode="json") for e in archive.events]
    versions = [e for e in events if e["new_version"] is not None]
    if not versions:
        return ds, events, False, False
    first = versions[0]
    version = key("version", first["commitment_id"], first["new_version"])
    builds = [e for e in events if e["type"] == "ChunkBuilt"]
    applies = False
    event_mutation = False

    def field(prop, value, model_field):
        nonlocal applies, event_mutation
        change_property(
            ds, version, prop, Literal(value) if value is not None else None
        )
        first["payload"]["data"]["version"][model_field] = value
        applies = event_mutation = True

    if name == "non-owner-ratifier":
        change_property(ds, version, S.ratifier, key("agent", "intruder"))
        first["payload"]["data"]["version"]["ratifier"] = "intruder"
        applies = event_mutation = True
    elif (
        name in {"overlapping-version-interval", "gapped-version-interval"}
        and len(versions) > 1
    ):
        end = versions[1]["seq"] + (1 if name.startswith("overlapping") else -1)
        change_property(ds, version, S.validUntil, Literal(end))
        applies = True
    elif name == "revision-cycle":
        ds.graph(DERIVED).add((version, PROV.wasRevisionOf, version))
        applies = True
    elif name == "revision-branch" and len(versions) > 2:
        branch = key("version", first["commitment_id"], versions[2]["new_version"])
        ds.graph(DERIVED).add((branch, PROV.wasRevisionOf, version))
        applies = True
    elif name in {"unauthorized-voter", "supporter-abstains"}:
        ballots = [
            e
            for e in events
            if e["type"] == "VoteCast" and e["payload"]["data"]["choice"] is not None
        ]
        if ballots:
            ballot = ballots[0]
            node = key("event", ballot["event_id"])
            if name == "unauthorized-voter":
                change_property(ds, node, S.voter, key("agent", "intruder"))
                ballot["payload"]["data"]["voter"] = "intruder"
            else:
                change_property(ds, node, S.choice, None)
                change_property(ds, node, S.abstained, Literal(True))
                ballot["payload"]["data"]["choice"] = None
            applies = event_mutation = True
    elif name in {
        "quote-one-character",
        "quote-unknown-sentence",
        "missing-ratified-quote",
    }:
        # Choose a binding version: provisional versions need not carry a quote.
        binding = next(
            (
                e
                for e in versions
                if e["payload"]["data"]["version"]["state"] in {"ratified", "amended"}
            ),
            None,
        )
        if binding:
            first = binding
            version = key("version", first["commitment_id"], first["new_version"])
            for graph in ds.graphs():
                for quote in list(graph.objects(version, S.sourceQuote)):
                    if name == "missing-ratified-quote":
                        graph.remove((version, S.sourceQuote, quote))
                    else:
                        prop = S.text if name == "quote-one-character" else S.sentenceId
                        value = (
                            Literal("X" + str(graph.value(quote, prop)))
                            if prop == S.text
                            else Literal("unknown-sentence")
                        )
                        graph.set((quote, prop, value))
            quote = first["payload"]["data"]["version"]["source_quote"]
            if name == "missing-ratified-quote":
                first["payload"]["data"]["version"]["source_quote"] = None
            elif name == "quote-one-character":
                quote["text"] = "X" + quote["text"]
            else:
                quote["sentence_id"] = "unknown-sentence"
            applies = event_mutation = True
    elif name == "missing-ratified-rule":
        binding = next(
            (
                e
                for e in versions
                if e["payload"]["data"]["version"]["state"] in {"ratified", "amended"}
            ),
            None,
        )
        if binding:
            first = binding
            version = key("version", first["commitment_id"], first["new_version"])
            change_property(ds, version, S.checkableRule, None)
            first["payload"]["data"]["version"]["rule"] = None
            applies = event_mutation = True
    elif name == "invalid-state":
        field(S.state, "not-a-state", "state")
    elif name in {"build-before-used-version", "unknown-use-site"} and builds:
        build = builds[0]
        node = key("event", build["event_id"])
        if name == "build-before-used-version":
            change_property(ds, node, S.ledgerSnapshot, Literal(0))
            build["payload"]["data"]["ledger_version"] = 0
            applies = event_mutation = True
        elif build["payload"]["data"]["use_sites"]:
            use = key("use", build["event_id"], 0)
            change_property(ds, use, S.sentenceId, Literal("unknown-sentence"))
            build["payload"]["data"]["use_sites"][0]["sentence_id"] = "unknown-sentence"
            applies = event_mutation = True
    elif name == "overlapping-executor-epochs":
        epochs = list(ds.graph(DERIVED).subjects(RDF.type, S.ExecutorEpoch))
        if len(epochs) > 1:
            earlier = min(
                epochs, key=lambda n: int(ds.graph(DERIVED).value(n, S.validFrom))
            )
            change_property(ds, earlier, S.validUntil, None)
            applies = True
    elif name == "remove-stale-mark":
        marks = [e for e in events if e["type"] == "StaleMarked"]
        if marks:
            for mark in marks:
                ds.remove_graph(key("event", mark["event_id"]))
            events = [e for e in events if e["type"] != "StaleMarked"]
            applies = event_mutation = True
    elif name == "flip-recorded-acceptance":
        gates = [e for e in events if e["type"] == "GateDecision"]
        if gates:
            gate = gates[0]
            gate["payload"]["data"]["accepted"] = not gate["payload"]["data"][
                "accepted"
            ]
            change_property(
                ds,
                key("event", gate["event_id"]),
                S.accepted,
                Literal(gate["payload"]["data"]["accepted"]),
            )
            applies = event_mutation = True
    elif name == "remove-authority-binding" and archive.authority:
        change_property(ds, key("run", archive.run_id), S.authoritySet, Literal(False))
        applies = True
    return ds, events, applies, event_mutation


def models_check(events):
    for raw in events:
        event = Event.model_validate(raw)
        data = event.payload["data"]
        if event.new_version is not None:
            VersionChange.model_validate(data)
        elif event.type in {
            "ChunkBuilt",
            "ExecutorRebound",
            "ParticipantRebound",
            "GateDecision",
            "VoteCast",
        }:
            {
                "ChunkBuilt": ChunkBuilt,
                "ExecutorRebound": ExecutorRebound,
                "ParticipantRebound": ParticipantRebound,
                "GateDecision": GateDecision,
                "VoteCast": VoteCast,
            }[event.type].model_validate(data)


def hash_check(events):
    previous = "0" * 64
    for position, raw in enumerate(events, 1):
        data = dict(raw)
        hashed = data.pop("hash")
        if (
            data["seq"] != position
            or data["prev_hash"] != previous
            or _digest(data) != hashed
        ):
            raise ValueError("broken sequence/hash chain")
        previous = hashed


def replay_store(archive, events):
    """Replay mutations through actual store APIs with runtime SHACL isolated out.

    Graph-only intervals/chains have no writable API, so their store cell is N/A.
    Automatically emitted ballots, marks and tombstones are not replayed twice.
    """
    from soc.ledger.models import Actor, OperationAuthority

    with TemporaryDirectory() as tmp:
        with patch("soc.ledger.store.validate_records", return_value=0):
            with Ledger(
                Path(tmp) / "copy.sqlite",
                archive.run_id,
                episode=archive.episode,
                authority=OperationAuthority(**archive.authority)
                if archive.authority
                else None,
                chunk_id_base=archive.base,
            ) as ledger:
                mapping = {0: 0}
                for raw in events:
                    kind = raw["type"]
                    d = raw["payload"]["data"]
                    actor = Actor.model_validate(raw["actor"])
                    if raw["new_version"] is not None:
                        change = VersionChange.model_validate(d)
                        v = change.version
                        released = v.released_sentence_ids
                        if released is not None and (
                            kind != "Revised" or not raw["base_version"]
                        ):
                            raise ValueError("only a revision can release prior sites")
                        ruling = Ruling.model_validate(
                            v.model_dump(include=set(Ruling.model_fields))
                        )
                        ballots = tuple(
                            RulingBallot(
                                voter=e["payload"]["data"]["voter"],
                                choice=e["payload"]["data"]["choice"],
                            )
                            for e in events
                            if e["type"] == "VoteCast"
                            and e["payload"]["data"]["decision_id"]
                            == str(key("version", v.commitment_id, v.version))
                        )
                        kwargs = {"approval": change.approval, "ballots": ballots}
                        if kind == "Provisional":
                            ledger.propose(
                                actor,
                                change.commitment,
                                ruling,
                                change.reason,
                                **kwargs,
                            )
                        elif raw["base_version"] == 0:
                            ledger.ratify(
                                actor,
                                change.commitment,
                                0,
                                ruling,
                                change.reason,
                                **kwargs,
                            )
                        else:
                            applied = ledger.transition(
                                kind,
                                actor,
                                change.commitment.id,
                                raw["base_version"],
                                ruling,
                                change.reason,
                                release_removed_sites=released is not None,
                                **kwargs,
                            )
                            if released is not None and (
                                applied.payload["data"]["version"].get(
                                    "released_sentence_ids"
                                )
                                != released
                            ):
                                raise ValueError(
                                    "released sites differ from the narrowed ruling"
                                )
                    elif kind == "ChunkBuilt":
                        data = deepcopy(d)
                        snapshot = data["ledger_version"]
                        data["ledger_version"] = mapping.get(snapshot, snapshot)
                        ledger.record(
                            actor,
                            ChunkBuilt.model_validate(data),
                            chunk_id=raw["chunk_id"],
                            base_build=data["build_number"] - 1,
                        )
                    elif kind == "ParticipantRebound":
                        ledger.record(
                            actor,
                            ParticipantRebound.model_validate(
                                d | {"ledger_version": ledger.snapshot().ledger_version}
                            ),
                        )
                    elif kind == "ExecutorRebound":
                        ledger.record(
                            actor,
                            ExecutorRebound(
                                old_model=d["old_model"],
                                new_model=d["new_model"],
                                ledger_version=ledger.snapshot().ledger_version,
                            ),
                        )
                    elif kind == "GateDecision":
                        from soc.ledger.models import GateFinding

                        findings = [
                            GateFinding.model_validate(f)
                            for f in d["findings"]
                            if not is_structural(f)
                        ]
                        ledger.check_builds(
                            actor,
                            {raw["chunk_id"]: d["build_number"]},
                            evaluate=lambda *_, findings=findings: findings,
                        )
                    mapping[raw["seq"]] = ledger.snapshot().ledger_version


def catches(call):
    try:
        call()
    except (ValueError, KeyError, TypeError) as error:
        return {"caught": True, "reason": type(error).__name__ + ": " + str(error)}
    return {"caught": False, "reason": "Executed without rejection"}


def baseline_checks(archive):
    """Attest the original source for every layer before granting fault credit."""
    events = [event.model_dump(mode="json") for event in archive.events]
    checks = {}
    for layer, call in (
        ("pydantic", lambda: models_check(events)),
        ("hash_chain", lambda: hash_check(events)),
        ("store", lambda: replay_store(archive, events)),
    ):
        result = catches(call)
        checks[layer] = {"passed": not result["caught"], "reason": result["reason"]}
    dataset = export(archive)
    validation = inspect(dataset)
    for layer, key_ in (
        ("runtime_shacl_core", "runtime_core"),
        ("analysis_shacl_sparql", "analysis_sparql"),
    ):
        issues = validation[key_]
        checks[layer] = {"passed": not bool(issues), "reason": issues}
    try:
        rows = compare(archive, dataset)
        differences = [row for row in rows if not row["agreement"]]
        checks["shadow_gate"] = {
            "passed": not bool(differences) if rows else None,
            "gate_checks": len(rows),
            "reason": differences
            if rows
            else "No baseline gate observations; shadow detection cannot be assessed",
        }
    except (ValueError, KeyError, TypeError) as error:
        checks["shadow_gate"] = {
            "passed": False,
            "reason": "Cannot form baseline gate comparison: " + str(error),
        }
    return checks


def matrix(archives):
    rows = []
    baselines = {}
    for name in CATALOGUE:
        # Use the first applicable source; history restoration is essential for a
        # missing mark test, and triad sources are essential for ballot tests.
        candidate = None
        for source in archives:
            injected = inject(source, name)
            if injected[2]:
                candidate = (source, injected)
                break
        if candidate is None:
            rows.append(
                {
                    "fault": name,
                    "representation": representation(name),
                    "tested": False,
                    "layers": {},
                    "reason": "No applicable source in this corpus",
                }
            )
            continue
        archive, (ds, events, _, event_mutation) = candidate
        source_key = str(archive.run_dir.resolve())
        if source_key not in baselines:
            baselines[source_key] = baseline_checks(archive)
        original = baselines[source_key]
        layers = {}
        layers["pydantic"] = (
            catches(lambda events=events: models_check(events))
            if event_mutation
            else {
                "caught": None,
                "reason": "Graph-only mutation; no corresponding payload field",
            }
        )
        layers["hash_chain"] = (
            catches(lambda events=events: hash_check(events))
            if event_mutation
            else {"caught": None, "reason": "Graph-only mutation; ledger not edited"}
        )
        layers["store"] = (
            catches(
                lambda archive=archive, events=events: replay_store(archive, events)
            )
            if event_mutation
            else {"caught": None, "reason": "No writable store API for graph-only fact"}
        )
        validation = inspect(ds)
        layers["runtime_shacl_core"] = {
            "caught": bool(validation["runtime_core"]),
            "reason": validation["runtime_core"],
        }
        layers["analysis_shacl_sparql"] = {
            "caught": bool(validation["analysis_sparql"]),
            "reason": validation["analysis_sparql"],
        }
        try:
            mutated = replace(archive, events=[Event.model_validate(e) for e in events])
            differences = [row for row in compare(mutated, ds) if not row["agreement"]]
            layers["shadow_gate"] = {"caught": bool(differences), "reason": differences}
        except (ValueError, KeyError, TypeError) as error:
            layers["shadow_gate"] = {
                "caught": None,
                "reason": "Cannot form a gate comparison: " + str(error),
            }
        for layer, baseline in original.items():
            if baseline["passed"] is not True:
                prefix = (
                    "Baseline replay unsupported"
                    if layer == "store"
                    else "Baseline validation failed or unassessed"
                )
                layers[layer] = {
                    "caught": None,
                    "reason": prefix + ": " + str(baseline["reason"]),
                }
        rows.append(
            {
                "fault": name,
                "representation": representation(name),
                "tested": True,
                "baseline": original,
                "source": archive.run_id,
                "layers": layers,
                "caught_by_any": any(
                    cell["caught"] is True for cell in layers.values()
                ),
            }
        )
    return rows
