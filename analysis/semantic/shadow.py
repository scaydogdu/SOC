"""SPARQL recomputation from primitive facts, with code used only as an oracle."""

from pathlib import Path

from rdflib import Literal, URIRef
from rdflib.namespace import PROV

from analysis.semantic.data import S, export, is_structural, key, shadow_dataset
from soc.ledger.models import GateDecision
from soc.ledger.store import Projection, _dependency_findings, _revision_hints

QUERIES = Path(__file__).parent / "queries"
SHADOW = URIRef("urn:soc:graph:shadow")
PREFIX = f"PREFIX soc: <{S}>\nPREFIX prov: <{PROV}>\n"


def query(ds, name):
    return ds.query((QUERIES / name).read_text())


def recompute(dataset, *, refresh_query=None):
    """The copied input dataset contains no recorded answers or stale marks."""
    ds = shadow_dataset(dataset)
    inferred = ds.graph(SHADOW)
    refresh = (
        ds.query(refresh_query)
        if refresh_query is not None
        else query(ds, "shadow-refresh.rq")
    )
    for row in refresh:
        inferred.add((row.build, S.refreshBy, row.new))
    for row in query(ds, "shadow-overturned.rq"):
        inferred.add((row.old, S.overturnedAt, row.sequence))
    for row in query(ds, "shadow-stale.rq"):
        inferred.add((row.gate, S.shadowStale, Literal(True)))
    for row in query(ds, "shadow-current.rq"):
        inferred.add((row.gate, S.currentOnlyStale, Literal(True)))
    structural = {}
    for row in query(ds, "shadow-blocks.rq"):
        cid = str(row.commitment) if row.commitment is not None else ""
        structural.setdefault(str(row.gate), set()).add((str(row.rule), cid, "block"))
        inferred.add((row.gate, S.shadowBlocked, Literal(True)))
    results = {}
    for row in query(ds, "shadow-acceptance.rq"):
        results[str(row.gate)] = {
            "stale": (row.gate, S.shadowStale, Literal(True)) in inferred,
            "current_only_stale": (row.gate, S.currentOnlyStale, Literal(True))
            in inferred,
            "structural": sorted(structural.get(str(row.gate), set())),
            "accepted": bool(row.accepted.toPython()),
        }
    return results


def code_answers(archive):
    """Existing projection + store checks; targets alone may read stale marks."""
    state = Projection()
    scopes = {s.id: s.scope_keys for s in archive.episode.source}
    results = {}
    for event in archive.events:
        if event.type == "GateDecision":
            build = state.chunks[event.chunk_id]
            stale = event.chunk_id in state.stale_chunks or bool(
                archive.authority
                and _revision_hints(state, build.uses, build.use_sites, scopes)
            )
            recorded = GateDecision.model_validate(event.payload["data"])
            structural = sorted(
                {
                    (f.rule, f.commitment_id or "", f.outcome)
                    for f in _dependency_findings(state, build, stale=stale)
                }
            )
            recorded_structural = sorted(
                {
                    (f.rule, f.commitment_id or "", f.outcome)
                    for f in recorded.findings
                    if is_structural(f.model_dump(mode="json"))
                }
            )
            results[str(key("event", event.event_id))] = {
                "stale": stale,
                "structural": structural,
                "recorded_structural": recorded_structural,
                "accepted": recorded.accepted,
                "chunk": event.chunk_id,
                "build": build.build_number,
                "sequence": event.seq,
            }
        state._apply(event)
    return results


def compare(archive, dataset=None, *, refresh_query=None):
    dataset = export(archive) if dataset is None else dataset
    sparql = recompute(dataset, refresh_query=refresh_query)
    code = code_answers(archive)
    rows = []
    for event, target in code.items():
        result = sparql.get(event)
        agreement = bool(
            result is not None
            and all(result[k] == target[k] for k in ("stale", "structural", "accepted"))
            and target["structural"] == target["recorded_structural"]
        )
        rows.append(
            {
                "event": event,
                "code": target,
                "sparql": result,
                "agreement": agreement,
                "cause": None
                if agreement
                else "Unresolved mismatch: inspect primitive RDF, query, and code history; no runtime patch applied.",
            }
        )
    return rows
