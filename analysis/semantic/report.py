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
from analysis.semantic.faults import matrix, summary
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
            **shadow.occupancy([r["code"] for r in gates]),
            "ungated_builds": ungated,
            "questions": cqs,
            "shadow_gate": gates,
            "shadow_example": shadow_example(archive, gates),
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


def shadow_example(archive, gates):
    for row in gates:
        if not row["code"]["stale"]:
            continue
        target = row["code"]
        build = next(
            e
            for e in archive.events
            if e.type == "ChunkBuilt"
            and e.chunk_id == target["chunk"]
            and e.payload["data"]["build_number"] == target["build"]
        )
        identities = {ref["commitment_id"] for ref in build.payload["data"]["uses"]}
        revisions = [
            e
            for e in archive.events
            if e.new_version is not None
            and e.base_version
            and e.commitment_id in identities
            and build.seq < e.seq < target["sequence"]
        ]
        return {
            "build": {
                "chunk": build.chunk_id,
                "number": target["build"],
                "sequence": build.seq,
                "uses": build.payload["data"]["uses"],
            },
            "revisions": [
                {
                    "sequence": e.seq,
                    "commitment": e.commitment_id,
                    "version": e.new_version,
                    "ruling": e.payload["data"]["version"],
                }
                for e in revisions
            ],
            "sparql": row["sparql"],
            "code": target,
        }
    return None


def occupancy_line(counts):
    return (
        f"{counts['gate_checks']} gate checks; "
        f"{counts['stale_gate_checks']} involve a stale build; "
        f"{counts['structurally_blocked_gate_checks']} involve a structural block; "
        f"{counts['text_input_refusals']} refusals are driven by text findings taken as input. "
        "These populations can overlap."
    )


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
        + "<p>"
        + esc(occupancy_line(result))
        + "</p>"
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
        "<h2>Generated fault-injection matrix</h2><p>Each applicable cell records an executed check. Detection credit requires a clean original baseline for the same layer, and shadow-gate credit requires baseline gate observations. Failed or unassessed baselines are retained in the evidence and receive N/A. N/A also covers checks that cannot be exercised for that representation. Store checks are isolated with runtime SHACL disabled in an ephemeral replay. Anonymous SHACL shapes use canonical blank-node identifiers, and runtime findings are sorted by event and shape. No recorded ledger is edited. For RDF-export-only faults, the ledger cannot record them; SHACL-SPARQL names the broken rule if the exported RDF is edited. For faults made by editing a recorded ledger, the hash chain detects every such edit; other layers add which rule broke. Graph-only faults do not receive hash-chain or model credit.</p><table><tr><th>Corruption</th><th>Representation</th>"
        + "".join("<th>" + esc(x) + "</th>" for x in layers)
        + "</tr>"
    )
    for row in rows:
        body += (
            "<tr><td>"
            + esc(row["fault"].replace("-", " ").capitalize())
            + "</td><td>"
            + esc(row["representation"])
            + "</td>"
        )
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
        + "</table>"
        + pre(summary(rows))
        + "<details><summary>Executed evidence and reasons</summary>"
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
                **shadow.occupancy([g["code"] for g in gates]),
                "gate_agreements": sum(g["agreement"] for g in gates),
            }
        )
    return {
        "runs": results,
        "totals": totals,
        "source_groups": [
            {
                "source": source,
                "runs": sum(r["source"] == source for r in results),
                "gate_agreements": sum(
                    g["agreement"]
                    for r in results
                    if r["source"] == source
                    for g in r["shadow_gate"]
                ),
                **shadow.occupancy(
                    [
                        g["code"]
                        for r in results
                        if r["source"] == source
                        for g in r["shadow_gate"]
                    ]
                ),
            }
            for source in sorted({r["source"] for r in results})
        ],
        "fault_summary": summary(fault_rows),
        "faults": fault_rows,
        "all_agree": all(r["agreement"] for r in results),
    }


def render(result):
    body = (
        "<p>Finished-ledger audit only. Runtime behaviour, experiment arms and registered measures are unchanged. Scripted evidence is labelled scripted.</p>"
        + pre(result["totals"])
        + pre(result["source_groups"])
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


PRESENTATION_STYLE = """
.headline{font-size:1.3rem}.scroll{overflow-x:auto;max-width:100%}.scroll table{min-width:650px}
.flow{display:grid;grid-template-columns:1fr auto 1fr auto 1fr;gap:12px;align-items:center}
.fact{background:#edf4f4;border:1px solid #96b4b8;border-radius:8px;padding:14px;min-width:0}
.arrow{font-size:2rem;color:#335966}.flow pre{font-size:13px}
@media(max-width:760px){.flow{grid-template-columns:1fr}.arrow{transform:rotate(90deg);text-align:center}}
"""


def presentation(result):
    """Pure deterministic rendering of a measured JSON report; no new timings."""
    runs = result["runs"]
    builds = sum(r["builds"] for r in runs)
    gates = [g for r in runs for g in r["shadow_gate"]]
    counts = shadow.occupancy([g["code"] for g in gates])
    agreements = sum(g["agreement"] for g in gates)
    body = '<section id="headline"><h2>Recorded evidence and agreement</h2><p class="headline">'
    body += (
        esc(
            f"{len(runs)} sources · {builds} builds · {counts['gate_checks']} gate checks · {agreements} agree"
        )
        + "</p>"
    )
    body += "<p>" + esc(occupancy_line(counts)) + "</p>"
    for group in result["source_groups"]:
        body += (
            "<p>Source group: "
            + esc(group["source"])
            + ". "
            + esc(f"{group['gate_agreements']} agree; ")
            + esc(occupancy_line(group))
            + "</p>"
        )
    body += "</section>"
    worked = next((r for r in runs if r["questions"]), None)
    body += '<section id="worked-question"><h2>Who approved the governing version, and what evidence supports it?</h2>'
    body += "<p>CQ2 joins versions, approval participants and quoted evidence from recorded public artifacts.</p>"
    body += (
        "<h3>SPARQL question</h3><pre>"
        + esc((questions.QUERIES / "CQ2.rq").read_text())
        + "</pre>"
    )
    if worked:
        question = next(q for q in worked["questions"] if q["question"] == "CQ2")
        body += (
            "<p>Source: "
            + esc(worked["run_id"])
            + '</p><div class="pair"><div><h3>SPARQL answer</h3>'
            + pre(question["sparql"])
            + "</div><div><h3>Python answer</h3>"
            + pre(question["python"])
            + "</div></div>"
        )
    body += (
        '</section><section id="shadow-picture"><h2>The shadow gate in one picture</h2>'
    )
    worked = next((r for r in runs if r["shadow_example"]), None)
    if worked:
        example = worked["shadow_example"]
        body += (
            "<p>Source: "
            + esc(worked["run_id"])
            + ". Build and revision facts are recorded inputs; staleness and structural blocks are recomputed by SPARQL. Code is the original Python oracle.</p>"
        )
        body += (
            '<div class="flow" role="group" aria-label="Build followed by revision and gate verdicts"><div class="fact"><h3>Build — input</h3>'
            + pre(example["build"])
            + '</div><div class="arrow" aria-hidden="true">→</div><div class="fact"><h3>Revision — input</h3>'
        )
        body += pre(
            [
                {k: v for k, v in rev.items() if k != "ruling"}
                | {
                    "rendering": rev["ruling"]["rendering"],
                    "state": rev["ruling"]["state"],
                    "strength": rev["ruling"]["strength"],
                }
                for rev in example["revisions"]
            ]
        )
        body += (
            '</div><div class="arrow" aria-hidden="true">→</div><div class="fact"><h3>Gate verdicts</h3><p>SPARQL — recomputed</p>'
            + pre(example["sparql"])
            + "<p>Python — comparison target</p>"
            + pre(example["code"])
            + "</div></div>"
        )
    else:
        body += "<p>No stale build exists in these sources; no positive example is fabricated.</p>"
    body += (
        '</section><section id="fault-matrix"><div class="scroll">'
        + fault_html(result["faults"])
        + "</div></section>"
    )
    body += '<section id="rq2"><h2>RQ2: descriptive comparison, with no winner implied</h2><p>Sizes exclude blank/comment lines. Python branches share setup, shown separately. Runtime values are measured medians in this report, not general performance claims.</p><div class="scroll"><table><tr><th>Question / source</th><th>Agreement</th><th>SPARQL / Python branch + shared lines</th><th>Existing code</th><th>Cross-artifact</th><th>SPARQL / Python runtime (seconds)</th></tr>'
    if runs:
        for row in runs[0]["questions"]:
            body += (
                "<tr>"
                + "".join(
                    "<td>" + esc(value) + "</td>"
                    for value in (
                        row["question"] + " / " + runs[0]["run_id"],
                        row["agreement"],
                        f"{row['query_lines']} / {row['python_branch_lines']} + {row['shared_python_lines']}",
                        row["existing_code"],
                        row["cross_artifact"],
                        f"{row['sparql_median_seconds']:.6f} / {row['python_median_seconds']:.6f}",
                    )
                )
                + "</tr>"
            )
    body += '</table></div></section><section id="limits"><h2>Limits of this evidence</h2><p>Text checks are taken as input after held mapping. The held mapping itself is input, not independently recomputed. Scripted sources are not pilot observations; other recorded origins are not certified by this audit. Source groups above retain their actual labels.</p><p>The pinned RDFLib engine has edge cases: bare literal FILTER expressions can produce incorrect results, so the query CLI refuses them; use an explicit comparison. Named competency questions use the reconciled graph view, while raw union queries can multiply answers. Empty SELECT aggregate bindings also require care. These limits do not change runtime rules.</p><p>RDF-export-only faults cannot be recorded through the ledger API. Their SHACL diagnosis concerns an edited RDF export. Every tested edit of a recorded ledger is detected by its hash chain; other layers explain the broken rule.</p></section>'
    return page("SOC semantic evidence — presentation", body).replace(
        "</style>", PRESENTATION_STYLE + "</style>", 1
    )
