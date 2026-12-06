# Offline semantic-layer demonstration

Run these commands from the repository root. They use the committed scripted
TriG dataset and the locked environment. No model, API key, private answer key,
external SPARQL store or paid call is needed.

## 1. Show the artifact boundary

Open `docs/examples/semantic-audit.html` locally. The report identifies seven
scripted runs, 26 builds and 32 recorded gate checks. The separate existing-suite
evidence covers 99 captured ledgers, 230 builds and 572 gate checks. These are
audit counts, not experimental units or live model results.

The dataset preserves each event in its own named graph. A separate derived
graph reconciles final version and executor validity intervals. The metadata
holds the public source, scopes and brief. Recorded decisions remain distinct
from recomputed shadow-gate facts.

## 2. Recover the version a build actually read

```sh
uv run --locked --offline python -m analysis.semantic query docs/examples/semantic-history.trig CQ1
```

Point out the build's recorded ledger snapshot. A later gate can see a newer
version without changing which version the earlier build read. The query is
paired with an answer from the original Python event/model records.

## 3. Follow revision impact and provenance

```sh
uv run --locked --offline python -m analysis.semantic query docs/examples/semantic-history.trig CQ3
uv run --locked --offline python -m analysis.semantic query docs/examples/semantic-history.trig CQ9
```

CQ3 finds historical builds affected by later revisions. CQ9 follows the revision
ancestry and exposes reconciled validity intervals. The report shows the SPARQL
and Python answers side by side, including the actual query text.

## 4. Explain why graph selection matters

These two commands must return identical results:

```sh
uv run --locked --offline python -m analysis.semantic query docs/examples/semantic-history.trig CQ5
uv run --locked --offline python -m analysis.semantic query docs/examples/semantic-history.trig analysis/semantic/queries/CQ5.rq
```

Both use the reconciled competency view and return three version/executor rows
for this committed example. To inspect the complete recorded dataset explicitly:

```sh
uv run --locked --offline python -m analysis.semantic query docs/examples/semantic-history.trig analysis/semantic/queries/CQ5.rq --raw
```

The raw query returns ten rows: recorded executor epochs coexist with derived
epochs, and a union query can combine facts from both representations. Those ten
rows are a graph-selection diagnostic, not the answer to the audited competency
question. Use explicit `GRAPH` clauses when querying recorded snapshots.

`--raw` requires a query file. Both modes refuse `SERVICE` and `FROM`, preserving
the local demo's offline boundary. Custom SELECT results preserve multiplicity;
missing bindings are represented by empty strings, matching the CQ-name output.

## 5. Show the independent shadow gate

In the HTML report, compare history-based staleness with current-only staleness.
The scripted history restores an earlier rendering before rebuilding. The
current-only comparison can clear while a persistent stale mark still requires
repair. A later rebuild clears that historical obligation.

The SPARQL side derives this from version changes, event order, scopes and use
sites. Recorded stale marks, structural findings and acceptance flags are
comparison targets only. Text/evaluator findings after held mapping are inputs;
Turkish text matching, held mapping, standing and post-run unverified assignment
are not claimed as independently recomputed.

## 6. Show what each validation layer adds

Use the generated eighteen-fault matrix in the report. Removing a ratified quote
passes the isolated store checks but fails runtime SHACL. Corrupted evidence
text is checked against the public source by the analysis evidence constraint.
Graph-only faults receive no hash-chain credit. Every credited layer must first
pass its own unmodified baseline; failed or unassessed baselines receive N/A.
Shadow-gate credit additionally requires original gate observations. The expanded
evidence includes these baseline results, so a pre-existing source failure cannot
be attributed to the injected fault. Anonymous shape references use canonical
blank-node labels, allowing the same validation failure to be identified across
repeated parses. These labels do not change the SHACL rules or property paths.

Finish with the RQ2 table: agreement, incremental code/query sizes, shared-code
notes, cross-artifact joins and measured median runtimes. The table makes no
preselected claim that one representation always wins.

## Verification limits

The report is self-contained and contains no scripts or external resource loads.
Automated static checks passed, but the builder's browser tool blocked local-file
preview. Actual visual inspection remains a human review step. No independent
Claude review or live-campaign validation is claimed.

## Boolean and RDF graph answers

The committed ASK example returns JSON `true` for the history dataset:

```sh
uv run --locked --offline python -m analysis.semantic query docs/examples/semantic-history.trig docs/examples/semantic-has-revisions.rq
```

The CONSTRUCT example prints the two revision edges as deterministic Turtle:

```sh
uv run --locked --offline python -m analysis.semantic query docs/examples/semantic-history.trig docs/examples/semantic-revision-graph.rq
```

The Turtle can be loaded as a standalone graph. Blank nodes, language tags,
datatypes and multiline literals are retained in graph results. DESCRIBE files
also produce Turtle, using RDFLib's local resource-description behavior. Empty
graphs produce empty Turtle; SELECT output remains JSON rows and ASK output is a
JSON boolean. `--raw` works with each custom query form, and the same offline
network restrictions apply.

The pinned engine mishandles bare literal filters and entirely unbound SELECT
solutions. Literal-only filters are explicitly rejected by the CLI; use a
comparison such as `FILTER(1=0)` for a false filter. If a non-aggregate example
needs unbound variables, project a bound marker, for example:

```sparql
SELECT ?missing (true AS ?present) WHERE {}
```

That returns one row with `missing` empty and `present` equal to `"true"`.
Underlying engine limitations and the rejected raw-binding workaround are
recorded in `OPEN_QUESTIONS.md`; these examples do not claim full SPARQL edge-case
conformance or change the registered audit queries.
