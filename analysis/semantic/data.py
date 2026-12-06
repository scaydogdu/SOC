"""Verified inputs and deterministic RDF dataset export."""

import hashlib
import json
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from rdflib import RDF, BNode, Dataset, Graph, Literal, Namespace, URIRef
from rdflib.compare import to_canonical_graph
from rdflib.namespace import FOAF, PROV, VOID, XSD

from soc.episode import Episode, load_runtime
from soc.ledger.models import Event, VersionChange
from soc.ledger.read_only import read_events
from soc.ledger.schema.validation import ASSETS, NAMESPACE, iri, version_iri

S = Namespace(NAMESPACE)
META = URIRef("urn:soc:graph:meta")
DERIVED = URIRef("urn:soc:graph:derived")
INPUTS = URIRef("urn:soc:graph:inputs")
TEXT = URIRef("urn:soc:graph:text-inputs")
RECORDED = URIRef("urn:soc:graph:comparison-targets")


def key(kind, *parts):
    return URIRef(iri(kind, *parts))


def executor_models(event):
    """Read scheduled or automatic executor transitions without treating peers as executors."""
    data = event.payload["data"]
    if event.type == "ExecutorRebound":
        return data["old_model"], data["new_model"]
    if event.type == "ParticipantRebound" and event.actor.role == "executor":
        return data["predecessor"]["model"], data["successor"]["model"]
    return None


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@contextmanager
def unchanged(paths):
    paths = tuple(dict.fromkeys(Path(p) for p in paths if Path(p).is_file()))
    before = {p: digest(p) for p in paths}
    try:
        yield before
    finally:
        if any(not p.is_file() or digest(p) != value for p, value in before.items()):
            raise ValueError("input artifact changed during semantic audit")


@dataclass
class Archive:
    run_dir: Path
    episode_dir: Path
    episode: Episode
    run_id: str
    events: list[Event]
    authority: dict | None
    base: int
    optional: dict = field(default_factory=dict)
    hashes: dict = field(default_factory=dict)

    @property
    def versions(self):
        return [
            VersionChange.model_validate(e.payload["data"])
            for e in self.events
            if e.new_version is not None
        ]


def load(run_dir: Path, episode_dir: Path) -> Archive:
    paths = [
        run_dir / name
        for name in (
            "ledger.sqlite",
            "ledger.sqlite-wal",
            "cooperation.sqlite",
            "cooperation.sqlite-wal",
            "final_findings.jsonl",
            "unknowns.json",
            "semantic_source.json",
        )
    ]
    paths += [
        episode_dir / name for name in ("source.jsonl", "brief.yaml", "events.yaml")
    ]
    with unchanged(paths) as hashes:
        episode = load_runtime(episode_dir)
        recorded = read_events(run_dir / "ledger.sqlite", episode)
        with closing(
            sqlite3.connect(
                (run_dir / "ledger.sqlite").resolve().as_uri() + "?mode=ro", uri=True
            )
        ) as db:
            tables = {
                r[0]
                for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
            authority = (
                db.execute(
                    "SELECT operation,principal FROM operation_authority WHERE id=1"
                ).fetchone()
                if "operation_authority" in tables
                else None
            )
        optional = {}
        for name in ("final_findings.jsonl", "unknowns.json"):
            path = run_dir / name
            if path.exists():
                optional[name] = (
                    [
                        json.loads(line)
                        for line in path.read_text().splitlines()
                        if line.strip()
                    ]
                    if path.suffix == ".jsonl"
                    else json.loads(path.read_text())
                )
        path = run_dir / "cooperation.sqlite"
        if path.exists():
            with closing(
                sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
            ) as db:
                db.execute("BEGIN")
                binding = json.loads(
                    db.execute("SELECT value FROM binding WHERE id=1").fetchone()[0]
                )
                if binding[0] != recorded.run_id:
                    raise ValueError("cooperation sidecar belongs to another run")
                optional["cooperation"] = {
                    "binding": binding,
                    "records": db.execute(
                        "SELECT sequence,source_hash,records FROM source_events ORDER BY sequence"
                    ).fetchall(),
                }
                # Recompute public evidence, never trust edited standing projections.
                from soc.cooperation.runtime import (
                    CooperationSettings,
                    _json,
                    _Projection,
                )
                from soc.ledger.models import Actor

                projection = _Projection(
                    CooperationSettings.model_validate(binding[1]),
                    tuple(Actor.model_validate(a) for a in binding[2]),
                )
                expected = [
                    (e.seq, e.hash, _json(projection.rows(e)))
                    for e in map(Event.model_validate, recorded.events)
                ]
                if optional["cooperation"]["records"] != expected:
                    raise ValueError("cooperation projection is incomplete or changed")
        archive = Archive(
            run_dir,
            episode_dir,
            episode,
            recorded.run_id,
            list(map(Event.model_validate, recorded.events)),
            dict(zip(("operation", "principal"), authority, strict=True))
            if authority
            else None,
            recorded.chunk_id_base,
            optional,
            {str(p): h for p, h in hashes.items()},
        )

        validate_source(archive)
        return archive


def validate_source(archive):
    versions = {
        (c.version.commitment_id, c.version.version): c.version
        for c in archive.versions
    }
    known = {str(key("version", *ref)) for ref in versions}
    builds = {}
    for event in archive.events:
        data = event.payload["data"]
        if event.type == "ChunkBuilt":
            for ref in data["uses"]:
                if (ref["commitment_id"], ref["version"]) not in versions:
                    raise ValueError(
                        "source build refers to an unknown commitment version"
                    )
            builds[event.chunk_id] = data["build_number"]
        elif event.type == "VoteCast" and data["decision_id"] not in known:
            raise ValueError("source ballot refers to an unknown commitment version")
        elif event.type == "GateDecision" and (
            event.chunk_id not in builds
            or data["build_number"] not in {None, builds.get(event.chunk_id)}
        ):
            raise ValueError("source gate has no matching current build")


def add(graph, subject, predicate, value, *, resource=False):
    if value is not None:
        graph.add((subject, predicate, URIRef(value) if resource else Literal(value)))


def copy_canonical(target, source, salt):
    for triple in to_canonical_graph(source):
        target.add(
            tuple(
                key("node", salt, str(n)) if isinstance(n, BNode) else n for n in triple
            )
        )


def export(archive: Archive) -> Dataset:
    if any(
        not Path(p).is_file() or digest(Path(p)) != value
        for p, value in archive.hashes.items()
    ):
        raise ValueError("input artifact changed since archive verification")
    with unchanged(archive.hashes):
        return _export(archive)


def _export(archive: Archive) -> Dataset:
    ds = Dataset(default_union=True)
    meta, derived, inputs, text, targets = [
        ds.graph(g) for g in (META, DERIVED, INPUTS, TEXT, RECORDED)
    ]
    copy_canonical(
        meta, Graph().parse(ASSETS / "ontology.ttl", format="turtle"), "ontology"
    )
    run = key("run", archive.run_id)
    meta.add((run, RDF.type, S.Run))
    add(meta, run, S.authoritySet, archive.authority is not None)
    add(meta, run, S.runId, archive.run_id)
    if archive.authority:
        meta.add((run, S.principal, key("agent", archive.authority["principal"])))
    for position, chunk in enumerate(archive.episode.events.chunks, archive.base):
        chunk_node = key("chunk", f"chunk-{position}")
        meta.add((chunk_node, RDF.type, S.Chunk))
        add(meta, chunk_node, S.chunkId, f"chunk-{position}")
        for sid in chunk.sentence_ids:
            meta.add((chunk_node, S.sentence, key("sentence", sid)))
    for sentence in archive.episode.source:
        node = key("sentence", sentence.id)
        meta.add((node, RDF.type, S.Sentence))
        add(meta, node, S.sentenceId, sentence.id)
        add(meta, node, S.text, sentence.text)
        for scope in sentence.scope_keys:
            add(meta, node, S.scope, scope)
    for clause in archive.episode.brief.clauses:
        node = key("clause", clause.id, 0)
        meta.add((node, RDF.type, S.BriefCitation))
        for prop, val in (
            (S.clauseId, clause.id),
            (S.clauseText, clause.text),
            (S.validFrom, 0),
        ):
            add(meta, node, prop, val)
    versions = {}
    builds = {}
    epochs = {}
    for event in archive.events:
        node = key("event", event.event_id)
        recorded = ds.graph(node)
        payload = event.payload
        raw = Graph().parse(
            data=canonical(
                {"@context": payload["@context"], "@graph": payload["@graph"]}
            ),
            format="json-ld",
        )
        copy_canonical(recorded, raw, event.event_id)
        data = payload["data"]
        actor = key("agent", event.actor.agent)
        instance = key("instance", archive.run_id, event.actor.agent, event.actor.model)
        meta.add(
            (
                actor,
                RDF.type,
                PROV.Person if event.actor.model == "human" else PROV.SoftwareAgent,
            )
        )
        if event.actor.model == "human":
            meta.add((actor, RDF.type, FOAF.Person))
        meta.add(
            (
                instance,
                RDF.type,
                PROV.SoftwareAgent if event.actor.model != "human" else PROV.Person,
            )
        )
        meta.add((instance, PROV.actedOnBehalfOf, actor))
        association = key("association", event.event_id)
        recorded.add((node, PROV.qualifiedAssociation, association))
        recorded.add((association, PROV.agent, instance))
        recorded.add((association, PROV.hadRole, key("role", event.actor.role)))
        for graph in (
            recorded
            if event.type
            in {"StaleMarked", "StaleDetected", "Tombstoned", "HeldResolved"}
            else inputs,
        ):
            graph.add((node, RDF.type, S.LedgerEvent))
            for prop, val in (
                (S.sequence, event.seq),
                (S.eventType, event.type),
                (S.chunkId, event.chunk_id),
            ):
                add(graph, node, prop, val)
            graph.add((node, S.actor, actor))
        if event.new_version is not None:
            change = VersionChange.model_validate(data)
            v = change.version
            vn = URIRef(version_iri(v.commitment_id, v.version))
            # Copy only this creation's version/identity subgraph. Reconciled interval below.
            for triple in recorded:
                if triple[0] == vn or triple[0] == key("commitment", v.commitment_id):
                    if triple[1] != S.validUntil:
                        derived.add(triple)
            for root in (S.sourceQuote, S.checkableRule, S.briefCitation):
                for linked in recorded.objects(vn, root):
                    for triple in recorded.triples((linked, None, None)):
                        derived.add(triple)
            derived.add((vn, S.createdBy, node))
            add(
                derived,
                vn,
                S.ruleKey,
                canonical(v.rule.model_dump(mode="json")) if v.rule else "null",
            )
            add(derived, vn, S.hasSites, v.sentence_ids is not None)
            add(derived, vn, S.approvalPresent, change.approval is not None)
            if change.approval:
                for voter in change.approval.triad:
                    derived.add((vn, S.authorizedVoter, key("agent", voter)))
                if change.commitment.authority == "principal":
                    for voter in change.approval.approvers:
                        derived.add((vn, S.authorizedVoter, key("agent", voter)))
            identity = key("commitment", v.commitment_id)
            add(derived, identity, S.commitmentId, v.commitment_id)
            if v.commitment_id in versions:
                old = versions[v.commitment_id]
                add(derived, old, S.validUntil, event.seq)
                derived.add((old, S.successor, vn))
            versions[v.commitment_id] = vn
        elif event.type == "ChunkBuilt":
            inputs.add((node, RDF.type, S.ChunkBuild))
            for prop, val in (
                (S.buildNumber, data["build_number"]),
                (S.ledgerSnapshot, data["ledger_version"]),
                (S.outputRef, data.get("output_ref")),
            ):
                add(inputs, node, prop, val)
            for ref in data["uses"]:
                inputs.add(
                    (
                        node,
                        PROV.used,
                        URIRef(version_iri(ref["commitment_id"], ref["version"])),
                    )
                )
            for index, site in enumerate(data.get("use_sites", [])):
                use = key("use", event.event_id, index)
                inputs.add((node, S.use, use))
                inputs.add((use, RDF.type, S.UseSite))
                inputs.add(
                    (
                        use,
                        PROV.used,
                        URIRef(
                            version_iri(
                                site["ref"]["commitment_id"], site["ref"]["version"]
                            )
                        ),
                    )
                )
                add(inputs, use, S.sentenceId, site["sentence_id"])
            for cid, rendering in data["decisions"].items():
                decision = key("decision", event.event_id, cid)
                inputs.add((node, S.decision, decision))
                add(inputs, decision, S.rendering, rendering)
                add(inputs, decision, S.commitmentId, cid)
            if event.chunk_id in builds:
                add(inputs, builds[event.chunk_id], S.validUntil, event.seq)
            builds[event.chunk_id] = node
        elif event.type == "GateDecision":
            # No acceptance or structural finding in the input graphs.
            inputs.add((node, RDF.type, S.GateContext))
            build = builds.get(event.chunk_id)
            if build is None:
                raise ValueError("gate has no recorded build")
            inputs.add((node, S.build, build))
            targets.add((node, RDF.type, S.GateDecision))
            add(targets, node, S.accepted, data["accepted"])
            for index, finding in enumerate(data.get("findings", [])):
                fn = key("finding", event.event_id, index)
                structural = is_structural(finding)
                target = targets if structural else text
                target.add((node, S.finding, fn))
                target.add((fn, RDF.type, S.GateFinding))
                for name, val in finding.items():
                    if isinstance(val, (str, bool, int, float)):
                        add(target, fn, S[name], val)
        elif event.type == "VoteCast":
            inputs.add((node, RDF.type, S.Ballot))
            inputs.add((node, S.forVersion, URIRef(data["decision_id"])))
            inputs.add((node, S.voter, key("agent", data["voter"])))
            add(inputs, node, S.choice, data["choice"])
            add(inputs, node, S.abstained, data["choice"] is None)
        elif (models := executor_models(event)) is not None:
            for model, start, end in (
                (
                    models[0],
                    epochs.get(event.actor.agent, (0, None))[0],
                    event.seq,
                ),
                (models[1], event.seq, None),
            ):
                epoch = key("epoch", archive.run_id, event.actor.agent, start)
                derived.add((epoch, RDF.type, S.ExecutorEpoch))
                derived.add(
                    (
                        epoch,
                        S.executor,
                        key("instance", archive.run_id, event.actor.agent, model),
                    )
                )
                derived.add((epoch, S.delegator, actor))
                add(derived, epoch, S.validFrom, start)
                add(derived, epoch, S.validUntil, end)
                meta.add(
                    (
                        key("instance", archive.run_id, event.actor.agent, model),
                        RDF.type,
                        PROV.SoftwareAgent,
                    )
                )
                meta.add(
                    (
                        key("instance", archive.run_id, event.actor.agent, model),
                        PROV.actedOnBehalfOf,
                        actor,
                    )
                )
                if archive.authority:
                    meta.add(
                        (
                            actor,
                            PROV.actedOnBehalfOf,
                            key("agent", archive.authority["principal"]),
                        )
                    )
            epochs[event.actor.agent] = (event.seq, models[1])
        elif event.type in {
            "StaleMarked",
            "StaleDetected",
            "Tombstoned",
            "HeldResolved",
        }:
            inputs_for_recorded(recorded, node, event)
        if event.type == "BriefChanged":
            for cid, wording in data["clauses"].items():
                clause = key("clause", cid, event.seq)
                meta.add((clause, RDF.type, S.BriefCitation))
                for prop, val in (
                    (S.clauseId, cid),
                    (S.clauseText, wording),
                    (S.validFrom, event.seq),
                ):
                    add(meta, clause, prop, val)
        # Lifted event assertions are recorded facts too; retain them in their event graph.
        for source_graph in (inputs, text, targets):
            for triple in source_graph.triples((node, None, None)):
                recorded.add(triple)
            for property_ in (S.use, S.decision, S.finding):
                for child in source_graph.objects(node, property_):
                    for triple in source_graph.triples((child, None, None)):
                        recorded.add(triple)
    derived.add((DERIVED, PROV.wasDerivedFrom, run))
    export_optional(ds, archive)
    dataset_node = key("dataset", archive.run_id)
    meta.add((dataset_node, RDF.type, VOID.Dataset))
    for vocab in (S, PROV, FOAF, VOID):
        meta.add((dataset_node, VOID.vocabulary, URIRef(str(vocab))))
    add(meta, dataset_node, S.eventCount, len(archive.events))
    add(meta, dataset_node, VOID.triples, sum(len(g) for g in ds.graphs()) + 1)
    return ds


def inputs_for_recorded(graph, node, event):
    data = event.payload["data"]
    graph.add((node, RDF.type, S[event.type]))
    for name in (
        "path",
        "build_number",
        "rendering",
        "commitment_id",
        "version",
        "check_id",
        "verdict",
    ):
        add(
            graph,
            node,
            S[
                {
                    "build_number": "buildNumber",
                    "commitment_id": "commitmentId",
                    "check_id": "checkId",
                }.get(name, name)
            ],
            data.get(name),
        )
    for chunk in data.get("chunk_ids", []):
        add(graph, node, S.markedChunk, chunk)
    for name in ("overturned", "replaced_by"):
        if data.get(name):
            ref = data[name]
            graph.add(
                (
                    node,
                    S[name],
                    URIRef(version_iri(ref["commitment_id"], ref["version"])),
                )
            )
    for scope in data.get("scope", []):
        add(graph, node, S.scope, scope)
    for sid in data.get("sentence_ids") or []:
        add(graph, node, S.useSite, sid)


def export_optional(ds, archive):
    meta = ds.graph(META)
    for seq, _, records in archive.optional.get("cooperation", {}).get("records", []):
        event = archive.events[seq - 1]
        for index, record in enumerate(json.loads(records)):
            if record["kind"] not in {"StandingUpdated", "SuccessorStanding"}:
                continue
            node = key("standing", archive.run_id, seq, index)
            meta.add((node, RDF.type, S.StandingSnapshot))
            meta.add((node, PROV.wasDerivedFrom, key("event", event.event_id)))
            meta.add(
                (node, PROV.generatedAtTime, Literal(event.time, datatype=XSD.dateTime))
            )
            state = record["state"]
            add(meta, node, S.score, state["score"])
            add(
                meta,
                node,
                S.window,
                archive.optional["cooperation"]["binding"][1]["policy"]["window"],
            )
            identity = record.get("check", {}).get("agent", record.get("successor"))
            agent, model = json.loads(identity)
            meta.add((node, S.actor, key("instance", archive.run_id, agent, model)))
            add(
                meta,
                node,
                S.dimension,
                record.get("check", {}).get("kind", "inherited"),
            )
    for index, row in enumerate(archive.optional.get("final_findings.jsonl", [])):
        for item_index, finding in enumerate(row.get("findings", [])):
            if finding.get("outcome", finding.get("status")) not in {
                "held",
                "unverified",
            }:
                continue
            node = key("unverified", archive.run_id, index, item_index)
            meta.add((node, RDF.type, S.UnverifiedUse))
            for prop, val in (
                (S.chunkId, row.get("chunk_id", row.get("chunk"))),
                (S.sentenceId, finding.get("sentence_id")),
                (S.checkId, finding.get("check_id")),
                (S.outcome, finding.get("outcome", finding.get("status"))),
            ):
                add(meta, node, prop, val)
    if "unknowns.json" in archive.optional:
        add(
            meta,
            key("run", archive.run_id),
            S.unknownReport,
            canonical(archive.optional["unknowns.json"]),
        )


def serialize(ds):
    lines = []
    for graph in sorted(ds.graphs(), key=lambda g: str(g.identifier)):
        if not len(graph):
            continue
        lines.append(f"{graph.identifier.n3()} {{")
        lines.extend(
            "  " + " ".join(n.n3() for n in triple) + " ."
            for triple in sorted(graph, key=lambda t: tuple(n.n3() for n in t))
        )
        lines.append("}")
    return "\n".join(lines) + "\n"


def shadow_dataset(ds):
    clean = Dataset(default_union=True)
    for name in (META, DERIVED, INPUTS, TEXT):
        for triple in ds.graph(name):
            clean.graph(name).add(triple)
    return clean


def reconciliation(archive, ds):
    issues = []
    versions = [
        (e, VersionChange.model_validate(e.payload["data"]).version)
        for e in archive.events
        if e.new_version is not None
    ]
    graph = ds.graph(DERIVED)
    for event, version in versions:
        node = key("version", version.commitment_id, version.version)
        following = next(
            (
                (e, v)
                for e, v in versions
                if v.commitment_id == version.commitment_id
                and v.version == version.version + 1
            ),
            None,
        )
        expected_end = [] if following is None else [Literal(following[1].valid_from)]
        creation = ds.graph(key("event", event.event_id))
        valid = (
            list(graph.objects(node, S.validFrom)) == [Literal(event.seq)]
            and list(graph.objects(node, S.validUntil)) == expected_end
        )
        valid = (
            valid
            and creation.value(node, S.validFrom) == Literal(event.seq)
            and not list(creation.objects(node, S.validUntil))
        )
        if following is not None:
            closing = ds.graph(key("event", following[0].event_id))
            valid = valid and closing.value(node, S.validUntil) == expected_end[0]
        if not valid:
            issues.append(str(node))
    return issues


def is_structural(finding):
    """Identify store-owned findings by its fixed templates, not just rule names.

    evaluate() may also emit an administrative 'impact' finding. Such an input is
    not a ledger structural decision. Legacy records lack an origin field.
    """
    if finding["rule"] == "impact":
        return (
            finding["detail"] == "chunk uses a superseded ruling in the affected scope"
        )
    if finding["rule"] != "provisional":
        return False
    detail = finding["detail"]
    cid = finding.get("commitment_id")
    return detail == "chunk uses an overturned provisional ruling" or (
        cid is not None
        and (
            detail == f"unresolved normative ruling {cid}"
            or (
                detail.startswith(f"provisional ruling {cid} is used in ")
                and detail.endswith(" chunks")
            )
        )
    )
