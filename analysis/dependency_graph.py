"""RDF/SPARQL planner for the exploratory document dependency probe."""

from urllib.parse import quote

from rdflib import RDF, RDFS, Graph, Literal, Namespace

PROBE = Namespace("urn:soc:dependency-probe:")

REQUIREMENTS_QUERY = """
PREFIX dep: <urn:soc:dependency-probe:>

SELECT ?id ?rendering WHERE {
    ?snapshot a dep:DocumentSnapshot ; dep:policy ?policy .
    ?policy a dep:RenderingPolicy ;
        dep:concept ?concept ; dep:mode ?mode ;
        dep:fullRendering ?full ; dep:shortRendering ?short .
    ?sentence a dep:Sentence ; dep:inSnapshot ?snapshot ;
        dep:mentions ?concept ; dep:role dep:role-body ;
        dep:sentenceId ?id ; dep:position ?position .

    BIND(IF(?mode = dep:mode-literal || NOT EXISTS {
        ?earlier dep:inSnapshot ?snapshot ; dep:role dep:role-body ;
            dep:mentions ?concept ; dep:position ?earlierPosition .
        FILTER(?earlierPosition < ?position)
    }, ?full, ?short) AS ?rendering)
}
"""


def graph_requirements(case: dict, phase: str) -> dict[str, str]:
    """Select each applicable rendering from the snapshot's typed facts."""
    if phase not in {"before", "after"}:
        raise ValueError("phase must be before or after")
    if case["mode"] not in {"first_use", "literal"}:
        raise ValueError("unrecognized probe policy mode")

    snapshot = PROBE[f"snapshot:{phase}"]
    policy = PROBE.policy
    concept = PROBE.concept
    forms = case[f"forms_{phase}"]
    graph = Graph()
    graph.add((snapshot, RDF.type, PROBE.DocumentSnapshot))
    graph.add((snapshot, PROBE.policy, policy))
    graph.add((policy, RDF.type, PROBE.RenderingPolicy))
    graph.add((policy, PROBE.concept, concept))
    graph.add((policy, PROBE.mode, PROBE[f"mode-{case['mode']}"]))
    graph.add((policy, PROBE.fullRendering, Literal(forms["full"])))
    graph.add((policy, PROBE.shortRendering, Literal(forms["short"])))
    graph.add((concept, RDF.type, PROBE.Concept))
    graph.add((concept, RDFS.label, Literal(case["concept"])))

    for position, row in enumerate(case[phase]):
        sentence = PROBE[f"sentence:{quote(row['id'], safe='')}"]
        graph.add((sentence, RDF.type, PROBE.Sentence))
        graph.add((sentence, PROBE.inSnapshot, snapshot))
        graph.add((sentence, PROBE.sentenceId, Literal(row["id"])))
        graph.add((sentence, PROBE.position, Literal(position)))
        graph.add((sentence, PROBE.role, PROBE[f"role-{row['role']}"]))
        if row["mentions"]:
            graph.add((sentence, PROBE.mentions, concept))

    return {
        str(sentence_id): str(rendering)
        for sentence_id, rendering in graph.query(REQUIREMENTS_QUERY)
    }
