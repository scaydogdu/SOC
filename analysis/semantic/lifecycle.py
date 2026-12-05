"""Analysis-only SHACL validation; the runtime shapes are never modified."""

from pathlib import Path

from pyshacl import validate
from rdflib import Graph
from rdflib.namespace import SH

from analysis.semantic.data import DERIVED, INPUTS, META
from soc.ledger.schema.validation import ASSETS

SHAPES = Path(__file__).with_name("shapes.ttl")


def analysis_graph(ds):
    graph = Graph()
    for name in (META, DERIVED, INPUTS):
        graph += ds.graph(name)
    return graph


def failures(graph, shapes):
    conforms, report, _ = validate(
        graph, shacl_graph=shapes, inference="none", advanced=True
    )
    if conforms:
        return []
    return sorted({str(shape) for shape in report.objects(None, SH.sourceShape)})


def inspect(ds, *, runtime=True):
    analysis = failures(analysis_graph(ds), Graph().parse(SHAPES, format="turtle"))
    core = []
    if runtime:
        shapes = Graph().parse(ASSETS / "shapes.ttl", format="turtle")
        for graph in ds.graphs():
            if str(graph.identifier).startswith("urn:soc:event:"):
                issues = failures(graph, shapes)
                core.extend(
                    {"event": str(graph.identifier), "shape": shape} for shape in issues
                )
    return {
        "runtime_core": core,
        "analysis_sparql": analysis,
        "conforms": not (core or analysis),
    }
