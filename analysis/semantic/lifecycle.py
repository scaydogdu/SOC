"""Analysis-only SHACL validation; the runtime shapes are never modified."""

from pathlib import Path

from pyshacl import validate
from rdflib import BNode, Graph
from rdflib.compare import to_canonical_graph
from rdflib.namespace import SH

from analysis.semantic.data import DERIVED, INPUTS, META
from soc.ledger.schema.validation import ASSETS

SHAPES = Path(__file__).with_name("shapes.ttl")


def analysis_graph(ds):
    graph = Graph()
    for name in (META, DERIVED, INPUTS):
        graph += ds.graph(name)
    return graph


def _canonical_shapes(shapes):
    # pySHACL adds bookkeeping triples, so provide a mutable canonical copy.
    result = Graph()
    result += to_canonical_graph(shapes)
    for prefix, namespace in shapes.namespaces():
        result.bind(prefix, namespace)
    return result


def failures(graph, shapes):
    return _failures(graph, _canonical_shapes(shapes))


def _failures(graph, shapes):
    # Canonical labels stabilize diagnostics; keeping BNode terms preserves
    # SHACL sequence paths and RDF lists. Skolem IRIs would change path meaning.
    conforms, report, _ = validate(
        graph, shacl_graph=shapes, inference="none", advanced=True
    )
    if conforms:
        return []
    return sorted(
        {
            shape.n3() if isinstance(shape, BNode) else str(shape)
            for shape in report.objects(None, SH.sourceShape)
        }
    )


def inspect(ds, *, runtime=True):
    analysis = failures(analysis_graph(ds), Graph().parse(SHAPES, format="turtle"))
    core = []
    if runtime:
        shapes = _canonical_shapes(
            Graph().parse(ASSETS / "shapes.ttl", format="turtle")
        )
        for graph in sorted(ds.graphs(), key=lambda item: str(item.identifier)):
            if str(graph.identifier).startswith("urn:soc:event:"):
                issues = _failures(graph, shapes)
                core.extend(
                    {"event": str(graph.identifier), "shape": shape} for shape in issues
                )
    return {
        "runtime_core": core,
        "analysis_sparql": analysis,
        "conforms": not (core or analysis),
    }
