# When an agent changes, what happens to its commitments?

Start with a choice the client has already approved. A successor produces fluent
work, then the client changes that choice. Can we point to the version the
earlier work used, the evidence behind it and the exact reason a rebuild is due?

Open [the presentation report](examples/semantic-presentation.html) and
[the ontology reference](reference/soc-ontology.html). Keep the report open as
the evidence and fallback. Use the Fuseki tab for the live queries.

## Six-minute walkthrough

| Time | Show | What to say |
| --- | --- | --- |
| 0:00–0:45 | Problem and study boundary | SOC studies whether accepted decisions survive an executor handover and a later brief change. This demo uses a scripted Turkish translation history to show the ontology and audit. |
| 0:45–1:45 | Ontology and graph layout | A commitment has versions. Each version carries agreed wording, scope, strength, approvers and evidence. A build records its ledger snapshot and the exact version it used. PROV-O connects historical activities, entities and agents. |
| 1:45–3:30 | Fuseki queries | Use CQ2 to find the client approval and source quote, CQ5 to locate the handover, and CQ3 to identify the affected build. Run the version timeline to show the named graph and the restored wording. |
| 3:30–4:45 | Shadow gate and SHACL | At gate sequence 12, the wording is back to its original form. The earlier invalidation still requires repair. The SPARQL shadow gate agrees with the Python gate. Show the missing-quote fault as an example of a SHACL diagnosis. |
| 4:45–6:00 | Evidence and limits | The 11 curated histories had 41 gate agreements with 14 stale checks and 20 structural blocks. The 99 retained suite captures had 572 agreements with 8 stale checks and 13 structural blocks. These counts are from scripted tests. The live study and instrument validation are pending. |

```mermaid
flowchart LR
    A["Client and source evidence"] -->|"approve and support"| V1["D1 version 1"]
    B["Chunk build and ledger snapshot"] -->|"prov:used"| V1
    V2["D1 version 2 after handover"] -->|"prov:wasRevisionOf"| V1
    B --> G["Gate decision"]
    V2 --> G
    G --> R["Repair and rebuild"]
```

### Four queries to keep ready

- [CQ2 — approval and evidence](../analysis/semantic/queries/CQ2.rq). Point to
  `D1/1`, the proposer `worker`, the approver `client`, and the quote
  “access token” in sentence `9999-1-s01`. The query returns six rows because
  versions have separate evidence references.
- [CQ5 — executor handover](../analysis/semantic/queries/CQ5.rq). For version 2,
  `previousExecutor` is `model-a`, the executor is `model-small`, and
  `crossed` is true. The three rows represent the three commitment versions.
- [CQ3 — revision impact](../analysis/semantic/queries/CQ3.rq). One row links
  the historical build's use of `D1/1` to the affecting revision `D1/2`.
- [Version timeline — explicit named graph](examples/semantic-version-timeline.rq).
  Show how `GRAPH <urn:soc:graph:derived>` selects the reconciled intervals.
  Version 1 has *erişim jetonu* at [1, 5), version 2 has *erişim belirteci*
  at [5, 10), and version 3 restores *erişim jetonu* at sequence 10. The end
  of version 3 is still open.

If time is short, use the timeline and CQ3 live, then explain the shadow gate
with the report. For RQ2, the current evidence supports a comparison of explicit
joins, line counts and observed timings. It does not establish a general speed
or maintainability advantage.

## Launch Fuseki

Use Java 21 and the standalone Apache Jena Fuseki distribution. This demo was
verified with Fuseki 6.3.0 on macOS. Obtain the archive and verify its published
checksum before unpacking it. [Apache Jena downloads](https://jena.apache.org/download/)

From the repository root, with the locked Python environment already installed:

```sh
sh scripts/fuseki-demo /path/to/apache-jena-fuseki-6.3.0/fuseki-server
```

Open the [local query tab](http://localhost:3030/#/dataset/soc/query) and paste
one of the queries. Press **Run query**. If port 3030 is occupied, set
`SOC_FUSEKI_PORT=3031` before the command and use that port in the browser.
Stop with Ctrl-C. The launcher removes the temporary copy when it exits.

The service loads the committed public scripted history in memory. Its default
graph is the reconciled query view used by the Python audit. The dataset retains
all 21 original named graphs for explicit `GRAPH` queries. In the raw TriG,
the default graph is empty, while taking a union of raw and derived graphs
makes CQ5 return ten rows. Separating those views is part of the demonstration.
The server binds to loopback and exposes query endpoints. Query updates and
federated `SERVICE` requests are disabled.

For a terminal check:

```sh
curl --fail --silent --show-error \
  -H 'Accept: application/sparql-results+json' \
  --data-urlencode 'query@docs/examples/semantic-version-timeline.rq' \
  http://localhost:3030/soc/sparql
```

The [offline report](examples/semantic-presentation.html) and locked RDFLib query
CLI are the backup if Java or the browser is unavailable.

```sh
uv run --locked --offline python -m analysis.semantic query \
  docs/examples/semantic-history.trig \
  docs/examples/semantic-version-timeline.rq
```

## Questions you can expect

**What does Fuseki contribute?** It runs standard SPARQL against the exported
RDF in a second engine and makes the named graphs visible during the talk. The
12 competency queries returned the same bindings in Fuseki, RDFLib and the
committed Python comparison for this history. Three had empty answers on this
fixture, so use the populated examples for the demonstration.

**What does the shadow gate know?** It derives staleness, structural blocks and
the resulting acceptance decision from the version/use history and the
recorded text findings. The Turkish checker and its held mapping provide
inputs. The recorded code verdict is the comparison target.

**What does SHACL add?** SHACL Core checks record structure on writes.
The analysis adds SHACL-SPARQL checks for lifecycle relationships. In the fault
matrix, 12 perturbations represent recorded ledger edits and six represent only
RDF export edits. Hash-chain checks detect the recorded edits, and the SHACL
results help diagnose the rules involved. Use the matrix to show which layer
detected each fault.

**Is this OWL reasoning?** The demo uses explicit RDF and SPARQL with inference
disabled. The current vocabulary declares narrow domains on some predicates
used across record types. Applying RDFS inference to `soc:chunkId` on this
fixture classifies some source chunks and gates as builds. That is a vocabulary
modelling issue to fix before an inference-based demo.

**Did the study run?** M0 is accepted, and M1 has a historical live RAG toy and
its cached replay. The live SOC conditions, instrument validation, study
freeze and main runs are still pending. [Project audit](../PROJECT_AUDIT_2026-12-12.md)
