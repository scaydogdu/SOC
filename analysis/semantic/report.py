"""Self-contained, escaped HTML evidence reports and ontology documentation."""

import ast
import html
import inspect as python_inspect
import json
from statistics import median
from time import perf_counter

from rdflib import RDF, Graph
from rdflib.namespace import OWL, RDFS

from analysis.semantic import questions, rules, shadow
from analysis.semantic.data import S, export, reconciliation, unchanged
from analysis.semantic.faults import matrix
from analysis.semantic.lifecycle import SHAPES, analysis_graph, failures, inspect
from soc.ledger.schema.validation import ASSETS

STYLE = """body{font:16px/1.5 system-ui,sans-serif;background:#f4f3ef;color:#172b36;margin:0}main{max-width:1250px;margin:auto;padding:36px}h1,h2,h3{color:#163e4b}section,details{background:white;border:1px solid #d1d9d8;border-radius:8px;padding:20px;margin:16px 0}table{border-collapse:collapse;width:100%;font-size:14px}td,th{border-bottom:1px solid #d1d9d8;text-align:left;padding:9px;vertical-align:top}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px;background:#f1f4f4;padding:12px}.pair{display:grid;grid-template-columns:1fr 1fr;gap:16px}.good{color:#176442}.bad{color:#9e2432}small{color:#52616b}@media(max-width:700px){.pair{grid-template-columns:1fr}main{padding:12px}}"""


def esc(value):
    return html.escape(str(value), quote=True)


def pre(value):
    return (
        "<pre>"
        + esc(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2))
        + "</pre>"
    )


def page(title, body):
    # No scripts, external styles, fonts, images, fetches or network navigation.
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'"><title>'
        + esc(title)
        + "</title><style>"
        + STYLE
        + "</style></head><body><main><h1>"
        + esc(title)
        + "</h1>"
        + body
        + "</main></body></html>"
    )


def loc(source):
    return sum(
        bool(line.strip()) and not line.lstrip().startswith("#")
        for line in source.splitlines()
    )


def pair_sizes():
    source = python_inspect.getsource(questions.python_answers)
    tree = ast.parse(source)
    branch = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.If) and ast.unparse(node.test) == "number == 1"
    )
    result = {}
    while isinstance(branch, ast.If):
        number = int(ast.unparse(branch.test).rsplit(" ", 1)[1])
        result[f"CQ{number}"] = loc(
            "\n".join(
                source.splitlines()[
                    branch.body[0].lineno - 1 : branch.body[-1].end_lineno
                ]
            )
        )
        branch = branch.orelse[0] if branch.orelse else None
    return result


def audit(archive, *, repeats=3):
    if repeats < 1:
        raise ValueError("benchmark repeats must be positive")
    with unchanged(archive.hashes):
        dataset = export(archive)
        cqs = questions.compare(archive, dataset)
        sizes = pair_sizes()
        for row in cqs:
            q = row["question"]
            sp = []
            py = []
            for _ in range(repeats):
                started = perf_counter()
                questions.sparql_answers(dataset, q)
                sp.append(perf_counter() - started)
                started = perf_counter()
                questions.python_answers(archive, q)
                py.append(perf_counter() - started)
            row.update(
                {
                    "query_lines": loc((questions.QUERIES / (q + ".rq")).read_text()),
                    "python_branch_lines": sizes[q],
                    "shared_python_lines": loc(
                        python_inspect.getsource(questions.python_answers)
                    )
                    - sum(sizes.values()),
                    "existing_code": "New pairing wrapper over original event models; CQ3 reuses store._needs_refresh; other joins written for this audit.",
                    "cross_artifact": q in {"CQ2", "CQ3", "CQ5", "CQ8", "CQ10", "CQ11"},
                    "sparql_median_seconds": median(sp),
                    "python_median_seconds": median(py),
                }
            )
        gates = shadow.compare(archive, dataset)
        validation = inspect(dataset)
        validation["reconciliation_issues"] = reconciliation(archive, dataset)
        validation["conforms"] = (
            validation["conforms"] and not validation["reconciliation_issues"]
        )
        lifecycle_pairs = []
        all_shapes = Graph().parse(SHAPES, format="turtle")
        for name, pair in rules.PAIRS.items():
            shape = S["Analysis" + name + "Shape"]
            graph = all_shapes.cbd(shape)
            sp = []
            py = []
            for _ in range(repeats):
                started = perf_counter()
                semantic_issues = failures(analysis_graph(dataset), graph)
                sp.append(perf_counter() - started)
                started = perf_counter()
                code_issues = pair(archive)
                py.append(perf_counter() - started)
            lifecycle_pairs.append(
                {
                    "rule": name,
                    "agreement": bool(semantic_issues) == bool(code_issues),
                    "shacl_issues": semantic_issues,
                    "python_issues": code_issues,
                    "shape_lines": loc(graph.serialize(format="turtle")),
                    "python_lines": loc(python_inspect.getsource(pair)),
                    "existing_code": "New audit pair over original events; store enforcement is measured separately in the fault matrix.",
                    "cross_artifact": name == "Evidence",
                    "sparql_median_seconds": median(sp),
                    "python_median_seconds": median(py),
                }
            )
        builds = {e.event_id for e in archive.events if e.type == "ChunkBuilt"}
        gated = {(r["code"]["chunk"], r["code"]["build"]) for r in gates}
        ungated = [
            {"chunk": e.chunk_id, "build": e.payload["data"]["build_number"]}
            for e in archive.events
            if e.type == "ChunkBuilt"
            and (e.chunk_id, e.payload["data"]["build_number"]) not in gated
        ]
        return {
            "run_id": archive.run_id,
            "authority_set": archive.authority is not None,
            "head_hash": archive.events[-1].hash if archive.events else "",
            "input_hashes": archive.hashes,
            "source": "scripted"
            if (archive.run_dir / "semantic_source.json").exists()
            and json.loads((archive.run_dir / "semantic_source.json").read_text()).get(
                "source"
            )
            == "scripted"
            else "available recorded run; origin not certified",
            "builds": len(builds),
            "gate_checks": len(gates),
            "ungated_builds": ungated,
            "questions": cqs,
            "shadow_gate": gates,
            "lifecycle": validation,
            "lifecycle_pairs": lifecycle_pairs,
            "agreement": all(r["agreement"] for r in cqs + gates)
            and validation["conforms"]
            and all(r["agreement"] for r in lifecycle_pairs),
            "input_split": {
                "recomputed": [
                    "revision-history staleness",
                    "provisional overturns",
                    "normative and provisional-use structural blocks",
                    "acceptance",
                ],
                "taken_as_input": [
                    "recorded text findings AFTER held mapping",
                    "public episode scopes",
                    "recorded versions, usages and use sites",
                ],
                "not_recomputed": [
                    "Turkish text matching",
                    "held mapping",
                    "post-run unverified assignment",
                    "cooperation standing",
                ],
            },
        }


def run_html(result):
    body = (
        "<section><p>Read-only semantic audit. Authority "
        + ("set" if result["authority_set"] else "not set")
        + ". Source: "
        + esc(result["source"])
        + ".</p>"
    )
    body += (
        "<p>"
        + str(result["builds"])
        + " builds; "
        + str(result["gate_checks"])
        + " recorded gate checks. Ungated builds are not counted as agreements.</p>"
        + pre(result["input_split"])
        + "</section>"
    )
    body += "<h2>Competency questions: SPARQL and Python</h2>"
    for row in result["questions"]:
        question = row["question"]
        query = (questions.QUERIES / (question + ".rq")).read_text()
        body += (
            "<details><summary>"
            + esc(question)
            + " — "
            + ("agree" if row["agreement"] else "MISMATCH")
            + "</summary><pre>"
            + esc(query)
            + '</pre><div class="pair"><div><h3>SPARQL</h3>'
            + pre(row["sparql"])
            + "</div><div><h3>Python</h3>"
            + pre(row["python"])
            + "</div></div></details>"
        )
    body += "<h2>Shadow gate</h2><p>History-based recomputation is the comparison target. Current-only staleness is a separate semantic analysis; differences can be expected when unrepaired marks persist through a restored wording.</p>"
    body += "<table><tr><th>Chunk / build / gate sequence</th><th>Code</th><th>SPARQL</th><th>Agreement</th></tr>"
    for row in result["shadow_gate"]:
        code = row["code"]
        body += (
            "<tr><td>"
            + esc(f"{code['chunk']} / {code['build']} / {code['sequence']}")
            + "</td><td>"
            + pre(code)
            + "</td><td>"
            + pre(row["sparql"])
            + "</td><td>"
            + esc(row["agreement"])
            + "</td></tr>"
        )
    body += "</table><h2>Lifecycle constraints</h2>" + pre(result["lifecycle"])
    body += "<h2>RQ2: descriptive comparison</h2><p>Sizes count nonblank, noncomment lines. Python branch sizes exclude shared setup, reported separately. Times are empirical medians; they are not a performance claim. No built-in verdict favors either representation.</p>"
    body += "<table><tr><th>Question</th><th>Agreement</th><th>Query / Python branch + shared lines</th><th>Cross-artifact</th><th>Median SPARQL / Python seconds</th><th>Existing code</th></tr>"
    for row in result["questions"]:
        body += (
            "<tr>"
            + "".join(
                "<td>" + esc(x) + "</td>"
                for x in (
                    row["question"],
                    row["agreement"],
                    f"{row['query_lines']} / {row['python_branch_lines']} + {row['shared_python_lines']}",
                    row["cross_artifact"],
                    f"{row['sparql_median_seconds']:.6f} / {row['python_median_seconds']:.6f}",
                    row["existing_code"],
                )
            )
            + "</tr>"
        )
    body += (
        "</table><h2>RQ2: lifecycle pairs</h2>"
        + pre(result["lifecycle_pairs"])
        + "<h2>Source hashes and audit scope</h2>"
        + pre({k: result[k] for k in ("head_hash", "input_hashes", "ungated_builds")})
    )
    return body


def fault_html(rows):
    layers = (
        "pydantic",
        "store",
        "hash_chain",
        "runtime_shacl_core",
        "analysis_shacl_sparql",
        "shadow_gate",
    )
    body = (
        "<h2>Generated fault-injection matrix</h2><p>Each applicable cell records an executed check. Detection credit requires a clean original baseline for the same layer, and shadow-gate credit requires baseline gate observations. Failed or unassessed baselines are retained in the evidence and receive N/A. N/A also covers checks that cannot be exercised for that representation. Store checks are isolated with runtime SHACL disabled in an ephemeral replay. Anonymous SHACL shapes use canonical blank-node identifiers, and runtime findings are sorted by event and shape. No recorded ledger is edited. Graph-only faults do not receive hash-chain or model credit.</p><table><tr><th>Corruption</th>"
        + "".join("<th>" + esc(x) + "</th>" for x in layers)
        + "</tr>"
    )
    for row in rows:
        body += "<tr><td>" + esc(row["fault"]) + "</td>"
        for layer in layers:
            cell = row.get("layers", {}).get(layer, {"caught": None})
            body += (
                "<td>"
                + (
                    "caught"
                    if cell["caught"] is True
                    else "not caught"
                    if cell["caught"] is False
                    else "N/A"
                )
                + "</td>"
            )
        body += "</tr>"
    return (
        body
        + "</table><details><summary>Executed evidence and reasons</summary>"
        + pre(rows)
        + "</details>"
    )


def corpus(archives, *, repeats=3, faults=True):
    results = [audit(a, repeats=repeats) for a in archives]
    fault_rows = matrix(archives) if faults else []
    totals = []
    for authority in (False, True):
        selected = [r for r in results if r["authority_set"] == authority]
        gates = [g for r in selected for g in r["shadow_gate"]]
        totals.append(
            {
                "authority_set": authority,
                "runs": len(selected),
                "builds": sum(r["builds"] for r in selected),
                "gate_checks": len(gates),
                "gate_agreements": sum(g["agreement"] for g in gates),
            }
        )
    return {
        "runs": results,
        "totals": totals,
        "faults": fault_rows,
        "all_agree": all(r["agreement"] for r in results),
    }


def render(result):
    body = (
        "<p>Finished-ledger audit only. Runtime behaviour, experiment arms and registered measures are unchanged. Scripted evidence is labelled scripted.</p>"
        + pre(result["totals"])
    )
    body += fault_html(result["faults"])
    for run in result["runs"]:
        body += "<h2>Run " + esc(run["run_id"]) + "</h2>" + run_html(run)
    return page("SOC semantic audit", body)


def ontology_html():
    ontology = Graph().parse(ASSETS / "ontology.ttl", format="turtle")
    body = "<p>Provisional SOC vocabulary. Existing terms serve the runtime; additions expose recorded or derived audit facts. Shape constraints below are analysis-only.</p>"
    for kind in (OWL.Class, OWL.ObjectProperty, OWL.DatatypeProperty):
        body += "<h2>" + esc(str(kind).split("#")[-1]) + "</h2><table>"
        for term in sorted(ontology.subjects(RDF.type, kind), key=str):
            body += (
                "<tr><td>"
                + esc(term)
                + "</td><td>"
                + esc(ontology.value(term, RDFS.label))
                + "</td><td>"
                + esc(ontology.value(term, RDFS.comment))
                + "</td></tr>"
            )
        body += "</table>"
    body += (
        "<h2>Analysis shapes</h2><pre>"
        + esc(SHAPES.read_text())
        + "</pre><h2>Example: recorded use and derived ancestry</h2><pre>"
        + esc(
            "SELECT ?build ?version WHERE { ?build a soc:ChunkBuild ; prov:used ?version . }"
        )
        + "</pre>"
    )
    return page("SOC ontology reference", body)
