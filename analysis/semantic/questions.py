"""Fixed competency queries and independent Python pairs over original events."""

import itertools
from time import perf_counter

from analysis.semantic.data import INPUTS, S, executor_models, key, shadow_dataset
from analysis.semantic.shadow import QUERIES
from soc.ledger.models import ChunkBuilt, Tombstone, VersionChange
from soc.ledger.store import _needs_refresh

IDS = tuple(f"CQ{i}" for i in range(1, 13))
COLUMNS = (
    ("build", "version", "snapshot"),
    ("version", "proposer", "approver", "evidence", "sentence", "quote"),
    ("build", "used", "new"),
    ("build", "revision", "path"),
    ("version", "executor", "previousExecutor", "crossed"),
    ("version", "voter", "choice", "abstained"),
    ("version", "chunks"),
    ("clause", "version", "build"),
    ("version", "ancestor", "start", "end"),
    ("epoch", "executor", "delegatedTo"),
    ("chunk", "sentence", "check", "outcome"),
    ("build", "tombstone", "rendering", "scopeStatus"),
)


def normalized(rows, columns):
    return [
        dict(zip(columns, row, strict=True))
        for row in sorted(
            {
                tuple(
                    ""
                    if v is None
                    else str(v).lower()
                    if isinstance(v, bool)
                    else str(v)
                    for v in row
                )
                for row in rows
            }
        )
    ]


def view(ds):
    result = shadow_dataset(ds)
    # Lifted recorded-only facts are allowed in competency questions, never shadow inputs.
    for graph in ds.graphs():
        if str(graph.identifier).startswith("urn:soc:event:"):
            for triple in graph:
                if triple[1] in {
                    S.scope,
                    S.useSite,
                    S.markedChunk,
                    S.overturned,
                    S.replaced_by,
                    S.path,
                    S.buildNumber,
                    S.rendering,
                    S.commitmentId,
                    S.checkId,
                    S.verdict,
                    S.chunkId,
                    S.sequence,
                } or (
                    triple[1] == __import__("rdflib").RDF.type
                    and triple[2]
                    in {S.StaleMarked, S.StaleDetected, S.Tombstoned, S.HeldResolved}
                ):
                    result.graph(INPUTS).add(triple)
    return result


def sparql_answers(ds, question):
    index = IDS.index(question)
    result = view(ds).query((QUERIES / f"{question}.rq").read_text())
    return normalized(
        [tuple(row[name] for name in COLUMNS[index]) for row in result], COLUMNS[index]
    )


def python_answers(archive, question):
    """Small event/model equivalents; never consume the exported RDF answers."""
    number = IDS.index(question) + 1
    versions = [
        (e, VersionChange.model_validate(e.payload["data"]))
        for e in archive.events
        if e.new_version is not None
    ]
    builds = [
        (e, ChunkBuilt.model_validate(e.payload["data"]))
        for e in archive.events
        if e.type == "ChunkBuilt"
    ]
    by_ref = {(c.version.commitment_id, c.version.version): (e, c) for e, c in versions}
    scopes = {s.id: s.scope_keys for s in archive.episode.source}
    rows = []

    def vn(v):
        return key("version", v.commitment_id, v.version)

    def en(e):
        return key("event", e.event_id)

    def ends(v):
        following = by_ref.get((v.commitment_id, v.version + 1))
        return following[1].version.valid_from if following else None

    epochs = []
    last = {}
    for event in archive.events:
        if (models := executor_models(event)) is not None:
            start = last.get(event.actor.agent, 0)
            epochs = [
                row
                for row in epochs
                if not (row[0] == event.actor.agent and row[1] == start)
            ]
            epochs += [
                (event.actor.agent, start, event.seq, models[0]),
                (event.actor.agent, event.seq, None, models[1]),
            ]
            last[event.actor.agent] = event.seq

    def executor_at(time):
        return [
            key("instance", archive.run_id, agent, model)
            for agent, start, end, model in epochs
            if start <= time and (end is None or time < end)
        ] or [None]

    if number == 1:
        for event, build in builds:
            for ref in build.uses:
                item = by_ref.get((ref.commitment_id, ref.version))
                if item is None:
                    continue
                version = item[1].version
                if version.valid_from <= build.ledger_version and (
                    ends(version) is None or build.ledger_version < ends(version)
                ):
                    rows.append((en(event), vn(version), build.ledger_version))
    elif number == 2:
        for _, change in versions:
            v = change.version
            quote = v.source_quote
            valid_quote = quote and any(
                s.id == quote.sentence_id and quote.text in s.text
                for s in archive.episode.source
            )
            for approver, evidence in itertools.product(
                change.approval.approvers if change.approval else [None],
                v.evidence or [None],
            ):
                rows.append(
                    (
                        vn(v),
                        key("agent", v.proposer),
                        key("agent", approver) if approver else None,
                        evidence,
                        quote.sentence_id if valid_quote else None,
                        quote.text if valid_quote else None,
                    )
                )
    elif number == 3:
        history = {ref: change.version for ref, (_, change) in by_ref.items()}
        for event, build in builds:
            for ref in build.uses:
                item = by_ref.get((ref.commitment_id, ref.version))
                if item is None:
                    continue
                used = item[1].version
                for later, change in versions:
                    if (
                        later.seq > event.seq
                        and change.commitment.id == ref.commitment_id
                        and _needs_refresh(
                            used,
                            change.version,
                            build.use_sites,
                            scopes,
                            versions=history,
                        )
                    ):
                        rows.append((en(event), vn(used), vn(change.version)))
    elif number == 4:
        for mark in archive.events:
            if mark.type != "StaleMarked":
                continue
            data = mark.payload["data"]
            ref = data.get("replaced_by")
            if ref is None and data.get("overturned"):
                ref = dict(data["overturned"])
                ref["version"] += 1
            revision = (
                key("version", ref["commitment_id"], ref["version"]) if ref else None
            )
            for chunk in data["chunk_ids"]:
                prior = [
                    (e, b)
                    for e, b in builds
                    if e.chunk_id == chunk and e.seq < mark.seq
                ]
                if not prior:
                    continue
                event, build = prior[-1]
                paths = [
                    e.payload["data"]["path"]
                    for e in archive.events
                    if e.type == "StaleDetected"
                    and e.chunk_id == chunk
                    and e.seq > mark.seq
                    and e.payload["data"]["build_number"] == build.build_number
                ] or [None]
                rows += [(en(event), revision, path) for path in paths]
    elif number == 5:
        for event, change in versions:
            v = change.version
            prior = by_ref.get((v.commitment_id, v.version - 1))
            before = executor_at(prior[0].seq) if prior else [None]
            for executor, previous in itertools.product(executor_at(event.seq), before):
                rows.append(
                    (
                        vn(v),
                        executor,
                        previous,
                        bool(executor and previous and executor != previous),
                    )
                )
    elif number == 6:
        for event in archive.events:
            if event.type == "VoteCast":
                d = event.payload["data"]
                v = next(
                    (
                        c.version
                        for _, c in versions
                        if str(vn(c.version)) == d["decision_id"]
                    ),
                    None,
                )
                if v is None:
                    continue
                if d["choice"] is None or d["choice"] != v.rendering:
                    rows.append(
                        (
                            d["decision_id"],
                            key("agent", d["voter"]),
                            d["choice"],
                            d["choice"] is None,
                        )
                    )
    elif number == 7:
        latest = {e.chunk_id: b for e, b in builds}
        for _, change in versions:
            v = change.version
            if v.state == "provisional" and ends(v) is None:
                count = sum(
                    any(
                        r.commitment_id == v.commitment_id and r.version == v.version
                        for r in b.uses
                    )
                    for b in latest.values()
                )
                rows.append((vn(v), count))
    elif number == 8:
        clauses = {c.id for c in archive.episode.brief.clauses}
        clauses.update(
            cid
            for e in archive.events
            if e.type == "BriefChanged"
            for cid in e.payload["data"]["clauses"]
        )
        for _, c in versions:
            for evidence in c.version.evidence:
                if evidence.startswith("brief:") and evidence[6:] in clauses:
                    matching = [
                        en(e)
                        for e, b in builds
                        if any(
                            r.commitment_id == c.commitment.id
                            and r.version == c.version.version
                            for r in b.uses
                        )
                    ] or [None]
                    rows += [(evidence[6:], vn(c.version), b) for b in matching]
    elif number == 9:
        for _, c in versions:
            for position in range(1, c.version.version + 1):
                old = by_ref[c.commitment.id, position][1].version
                rows.append((vn(c.version), vn(old), old.valid_from, ends(old)))
    elif number == 10:
        for agent, start, _, model in epochs:
            targets = {agent}
            if archive.authority:
                targets.add(archive.authority["principal"])
            for target in targets:
                rows.append(
                    (
                        key("epoch", archive.run_id, agent, start),
                        key("instance", archive.run_id, agent, model),
                        key("agent", target),
                    )
                )
    elif number == 11:
        resolved = {
            e.payload["data"]["check_id"]
            for e in archive.events
            if e.type == "HeldResolved"
            and e.payload["data"]["verdict"] in {"compliant", "violation"}
        }
        for row in archive.optional.get("final_findings.jsonl", []):
            for finding in row.get("findings", []):
                outcome = finding.get("outcome", finding.get("status"))
                if outcome in {"held", "unverified"} and (
                    not finding.get("check_id") or finding["check_id"] not in resolved
                ):
                    rows.append(
                        (
                            row.get("chunk_id", row.get("chunk")),
                            finding.get("sentence_id"),
                            finding.get("check_id"),
                            outcome,
                        )
                    )
    elif number == 12:
        for event in archive.events:
            if event.type == "Tombstoned":
                tomb = Tombstone.model_validate(event.payload["data"])
                for b, build in builds:
                    if (
                        b.seq > event.seq
                        and build.decisions.get(tomb.commitment_id) == tomb.rendering
                    ):
                        sites = {
                            u.sentence_id
                            for u in build.use_sites
                            if u.ref.commitment_id == tomb.commitment_id
                        }
                        overlap = (
                            bool(sites.intersection(tomb.sentence_ids))
                            if tomb.sentence_ids is not None
                            else any(
                                set(tomb.scope).intersection(scopes.get(site, ()))
                                for site in sites
                            )
                        )
                        if not sites or overlap:
                            rows.append(
                                (
                                    en(b),
                                    en(event),
                                    tomb.rendering,
                                    "confirmed-site" if sites else "unknown",
                                )
                            )
    return normalized(rows, COLUMNS[number - 1])


def compare(archive, ds):
    rows = []
    for question in IDS:
        start = perf_counter()
        sparql = sparql_answers(ds, question)
        sparql_time = perf_counter() - start
        start = perf_counter()
        python = python_answers(archive, question)
        python_time = perf_counter() - start
        rows.append(
            {
                "question": question,
                "agreement": sparql == python,
                "sparql": sparql,
                "python": python,
                "sparql_seconds": sparql_time,
                "python_seconds": python_time,
                "cause": None
                if sparql == python
                else "Unresolved query/code/RDF mismatch; retained for review.",
            }
        )
    return rows
