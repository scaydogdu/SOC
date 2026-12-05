# Design: a semantic layer over the SOC ledger, with a SPARQL shadow gate

**Date:** 4 December 2026 · **Owner:** Can · **Written by:** Claude (reviewer) · **Builder:** Codex
**Status:** draft for Can's approval

## 1. Why

Can presents this project in the Social Semantic Web course. The term proposal (21 October, "Commitment Drift Across Coding Agent Handovers") promised an RDF commitment model with SPARQL competency queries, SHACL lifecycle rules, and two research questions:

- **RQ1.** Can an executable RDF model recover the commitment that governs a piece of work, and its evidence, across executor changes and revisions?
- **RQ2.** Under equal information and rules, where do RDF, SPARQL and SHACL reduce custom audit logic or support cross-artifact queries compared with JSON and code?

The testbed that was built for CMPE 58A reuses that ontology. Every ledger write is JSON-LD with PROV-O and passes 20 SHACL shapes. But nothing reads the RDF: every lookup is SQL and Python, and there is no SPARQL in the repository. An ablation on 4 December showed SHACL is the only guard for one rule (a ratified ruling must carry a source quote). The other 471 tests pass without it.

As things stand, the course presentation could only describe the semantic layer, not show it doing work. This design makes it do work on the testbed's real ledgers and answers RQ1 and RQ2 with evidence. Time is not a constraint; quality is.

## 2. Goals

1. **Export.** Turn any run's ledger, plus its public episode and the ontology, into a standard RDF dataset.
2. **Competency questions (RQ1).** Answer a fixed set of provenance and governance questions with SPARQL, and check every answer against the existing Python and SQL code.
3. **Shadow gate (the centrepiece).** Recompute the gate's ledger-based decision for every recorded build in SPARQL, and show it matches the code gate on every build of every available run.
4. **Lifecycle rules in SHACL-SPARQL.** Express the lifecycle rules that are checked only in Python today as SHACL-SPARQL constraints, and run a fault-injection matrix that shows which layer catches each kind of corrupted history.
5. **RQ2 comparison.** For each question and rule, report agreement, code size, and whether it needed joins across artifacts (ledger, episode, ontology, external vocabularies).
6. **Social layer as linked data.** Publish agents, roles (principal, debtor, creditor, executor, reviewer), delegation and cooperation standing with standard vocabularies.
7. **Something to show.** Produce a self-contained report page per run and a command-line query tool for live demos. The dataset must load into any SPARQL 1.1 store.

## 3. Non-goals

- **No change to how the 58A testbed runs.** The runtime, the gate, the experiment design, the registered measures and the 13 December freeze are untouched. Everything here reads finished ledgers.
- **SPARQL does not replace the runtime's lookups.** The shadow gate is an independent recomputation for audit and evidence, not a new gate.
- **No reimplementation of the text checker in SPARQL.** The Turkish stem matcher and modal-wording checks stay in Python (see section 5.3).
- **No new experiment arm and no new episodes.** The coding-handover domain and the 48 fixtures from the proposal are not revived.

## 4. Anti-goals: failure even if it works

- **A shadow gate that "agrees" because it copies the answer.** If the SPARQL side reads the recorded gate outcome or stale marks as inputs, the agreement is meaningless. Every recomputed fact must come from more primitive facts than the one being checked. Section 5.3 states exactly which inputs are allowed.
- **Writing to a recorded ledger.** The same rule as the timeline exporter applies: open ledgers read-only with `mode=ro`, and check the file's SHA-256 before and after.
- **Disagreements hidden or "fixed" by adjusting a query until it matches.** Every mismatch is a finding. It is either a bug in the query, a bug in the code, or a gap in the RDF. Each one is logged with its cause, and code bugs go to `OPEN_QUESTIONS.md`, not into a silent patch.
- **Overclaiming in the presentation.** The report must say what was recomputed and what was taken as input, and on how many runs and builds.

## 5. The design

### 5.1 Export: ledger to RDF dataset

- **Command:** `uv run python -m analysis.semantic export RUN_DIR EPISODE_DIR --out RUN.trig`
- **Input:** a run's `ledger.sqlite` and the public episode files. Verify the hash chain and the episode binding first, and refuse a broken ledger.
  - **Other run files** may be read where a question needs them: the cooperation sidecar database, `final_findings.jsonl` and `unknowns.json`. Each is listed explicitly in the code, opened read-only, and its SHA-256 is checked before and after.
  - **Never read:** `hidden.yaml`, seeds or affected sets (as in the timeline exporter).
  - *Claude's call after the builder check.*
- **Output:** a TriG dataset:
  - one named graph per ledger event, named by the event's IRI, holding that event's provenance nodes;
  - a default graph (or a named `urn:soc:graph:meta` graph) holding the ontology, the episode (chunks, sentences, scope keys, brief clauses) and run metadata;
  - a VoID description of the dataset (counts, vocabularies used).
- **Lifting the events that carry no RDF today.** `ChunkBuilt`, ratifications, revisions, brief changes and executor epochs already write provenance nodes. `StaleMarked`, `StaleDetected`, `GateDecision`, `VoteCast`, usage and use-site records are stored as JSON payloads only. The exporter maps these payloads to RDF using new ontology terms (for example `soc:GateDecision`, `soc:GateFinding`, `soc:StaleMark`, `soc:UseSite`, `soc:Ballot`). The runtime keeps writing exactly what it writes today.
- **Ontology additions** go in `soc/ledger/schema/ontology.ttl` with labels and comments, so the existing vocabulary test covers them. Shapes for the lifted terms go in a separate shapes file used only by the analysis side, so runtime validation is unchanged.
- **Recorded and derived graphs are kept apart.** The per-event graphs hold exactly what each event recorded. So a revised version appears open (`validFrom` only) in the event that created it, and closed (with `validUntil`) in the event that revised it.
  - The exporter also writes one derived graph, `urn:soc:graph:derived`, with one reconciled node per version: its final validity interval, its predecessor and its successor. It is labelled as derived from the recorded graphs.
  - Interval and overlap shapes, and every "as of sequence N" query, use the derived graph.
  - A separate test checks that the derived graph agrees with the recorded graphs.
  - *Claude's call after the builder check.*
- **Deterministic output:** the same ledger gives byte-identical TriG (sorted, canonical serialisation).

### 5.2 Competency questions (RQ1)

A fixed set of 10–15 questions, each stored as a `.rq` file under `analysis/semantic/queries/`, with a short header stating the question in plain English. The minimum set:

1. Which commitment version governed decision X when chunk C's build B was made?
2. Who proposed and who approved that version, and which source sentence or brief clause does its evidence quote?
3. Which builds used a version that was later revised in a way that affects them?
4. Which builds were marked stale, by which revision, and how was each detected (review, gate or final sweep)?
5. Who was the executor when each version was ratified or revised? Did any revision happen across an executor change?
6. Which approvers dissented or abstained on each ruling?
7. Which rulings are still provisional, and how many chunks use each?
8. For a brief clause, which rulings cite it, and which builds depend on those rulings?
9. What is the full revision ancestry of a commitment (`prov:wasRevisionOf*`), with validity intervals?
10. Which agents acted for which principal (delegation chain), per executor epoch?
11. Which use sites ended the run unverified (held and never resolved)?
12. Which retired wordings (tombstones) were reused in a later build?

For every question there is also a Python answer computed from the existing ledger API, the projection, or SQL. Where no such code exists yet, write the smallest honest Python equivalent and record that it had to be written. The two answers must agree on every available run. This pairing is the evidence for both RQ1 and RQ2.

### 5.3 SPARQL shadow gate

**What the code gate does** (`Ledger._inspect_builds` in `soc/ledger/store.py`):

1. A build is **stale** if its chunk is in `state.stale_chunks`, or, when an authority is set, if `_revision_hints` finds that a used version needs refreshing.
2. `_dependency_findings` adds structural blocks:
   - stale, with an overturned provisional ruling used → block (`provisional`);
   - stale otherwise → block (`impact`);
   - a used provisional version whose current version is also provisional, on a normative subject → block;
   - a provisional version used in more than `PROVISIONAL_CHUNK_LIMIT` (3) chunks → block.
3. The text checker (`evaluate`) adds findings from the Turkish matcher and modal checks.
4. An `unknown` finding on a non-`should`/`may` strength becomes `held`.
5. The build is accepted when no finding is `block`, `held` or `unverified`.

**Target: match the code exactly, history included.** In the code, staleness depends on history:
- at each revision, `_change` / `_affected_builds` mark affected builds, comparing against *that revision's* predecessor. This happens only when an authority is set; overturned provisional rulings are marked either way;
- marks persist until the chunk is rebuilt;
- at gate time, `_revision_hints` also compares the used version with the current one.

The SPARQL side replays this from the revision events, rather than doing a single check against the current version. The simpler "current version only" check is reported separately as a semantic analysis, with its differences from the code explained. Those differences are expected, not bugs. *Claude's call after the builder check.*

**What SPARQL recomputes from primitive facts:**

- **Staleness from the revision history.** Reimplement `_needs_refresh` as SPARQL over versions, scopes, sentence IDs, recorded use sites and episode scope keys:
  - a newer version changed the rendering, rule or strength, or was revoked; or
  - the newer version dropped a sentence ID or scope key that the build recorded using.

  Overturned provisional rulings are derived from the version history, not from the stale marks.
- **The structural blocks** in step 2, from version states, subject kinds and usage counts.
- **The acceptance rule** in step 5, applied to its own recomputed structural findings plus the text findings taken as input.

**What it takes as input, labelled as such:** the text checker's findings (rule, outcome, strength, sentence, cause) as recorded in each `GateDecision`. The ledger records them *after* the held mapping (step 4), so the held mapping is part of the input and is **not** claimed as recomputed. `unverified` is assigned after the run (`final_findings.jsonl`), so it is outside the gate comparison and is covered by competency question 11. The report states this split. *Claude's call after the builder check.*

**What it compares:**

- per build: recomputed stale (yes/no) against the code's stale status;
- the set of structural findings, by rule, commitment and outcome;
- the final accepted/refused decision.

The recorded `StaleMarked` events, the recorded `accepted` flag and the recorded structural findings are **never** inputs to the SPARQL side. They are only the comparison target.

**Snapshot semantics.** Each build records `ledgerSnapshot`, the ledger version it read. The gate check happens at a later sequence number. The shadow gate must evaluate "current version" as of the gate decision's own sequence number, using validity intervals. Getting this right is part of the test.

### 5.4 Lifecycle rules in SHACL-SPARQL, and the fault-injection matrix

**Rules to express as SHACL-SPARQL constraints** (the proposal's lifecycle rules; most are only in Python today):

- **Authority:** only the owner (or the authority class the commitment declares) may ratify or revise.
- **Validity intervals:** a commitment's version intervals don't overlap and don't leave gaps after the first ratification.
- **Revision chains:** `prov:wasRevisionOf` forms a single chain with no cycles and no two successors of one version.
- **Executor epochs:** epochs don't overlap, and a handover leaves version intervals unchanged.
- **Ballots:** only approvers listed on a ruling can cast its ballots.
- **Evidence:** a ratified version's quote matches a real source sentence's text in the episode. This is a cross-artifact join.

**Fault injection:** take valid exported runs and apply a fixed catalogue of corruptions (at least 15). Examples:
- swap a ratifier to a non-owner;
- make two intervals overlap;
- create a revision cycle;
- add a ballot by a non-approver;
- alter a quote by one character;
- remove a stale mark;
- move a build before the version it used.

Apply each corruption in two places: in the exported graph, and, where it makes sense, in a copied event list replayed through the ledger code. Record which layer catches it:
- Pydantic models;
- store checks;
- the hash chain;
- runtime SHACL Core;
- analysis SHACL-SPARQL;
- the shadow gate;
- nothing.

The result is a matrix: corruptions as rows, layers as columns. It is the honest answer to "what does the semantic layer add": it shows what only SHACL or SPARQL catches, what is redundant, and what nothing catches.

### 5.5 RQ2 comparison

For each competency question and each lifecycle rule, record:

| Field | Meaning |
|---|---|
| Agreement | SPARQL or SHACL result equals the code result on all runs (yes, or the list of mismatches with causes) |
| Size | non-blank, non-comment lines: the query or shape vs the Python or SQL |
| Existing code | did Python already answer it, or did it have to be written? |
| Cross-artifact | did the answer need the episode, the ontology or an external vocabulary as well as the ledger? |
| Runtime | median time per run, both sides (reported, not optimised) |

The report presents this table without a verdict built in. A tie, or Python winning on some rows, is a valid result.

### 5.6 Social layer as linked data

In the export:
- **Agents:** model each model instance as `prov:SoftwareAgent`, and the principal and the human author as `prov:Person` / `foaf:Person`.
- **Roles:** model debtor, creditor, executor, reviewer and principal with `prov:hadRole` on qualified associations, or with `soc:` role properties already in the ontology. Prefer the existing terms.
- **Delegation:** use `prov:actedOnBehalfOf` per executor epoch.
- **Cooperation standing:** where a run has cooperation records, export standing snapshots (agent, dimension, score, window, timestamp) as RDF linked to the agent and to the evidence events that produced them. These are records of what the runtime computed; nothing here recomputes standing.

### 5.7 What gets shown

- **Report page:** `analysis.semantic report RUN_DIR EPISODE_DIR --out PAGE.html` writes one self-contained offline page, styled like the timeline page. It shows:
  - each competency question with its query text and its SPARQL and Python results side by side;
  - the shadow-gate agreement table per build;
  - the fault-injection matrix;
  - the RQ2 table.
- **Corpus report:** `analysis.semantic corpus RUNS... --out PAGE.html` gives the same over many runs, with totals ("N builds across M runs, K agreements").
- **Live demo:** `analysis.semantic query RUN.trig CQ3` (or a `.rq` file) prints results for live demos.
- **Any SPARQL store:** the README shows how to load the TriG into an external SPARQL store, so the demo can run in a store's web UI. No store becomes a dependency.
- **Ontology documentation:** generate an HTML documentation page from `ontology.ttl` (classes, properties, shapes, examples), offline and self-contained.

### 5.8 Data to run on

**Authority-bound ledgers count separately.** Revision-driven staleness only applies when an authority is set. So:
- exit tests 4 and 5 must pass on the authority-bound scenario ledgers (for example those in `test_impact_repair.py`, `test_ruling_authority.py` and `test_provisional_rulings.py`);
- agreement totals are reported split by "authority set" and "no authority".

*Claude's call after the builder check.*


In order of availability:
1. every scripted scenario ledger the test suite produces, written to a fixture directory by a helper;
2. the timeline toy run;
3. Pilot A, Pilot B and main-run ledgers as they appear.

The agreement claims are stated per data source. Scripted runs alone are labelled scripted.

## 6. Constraints

- Python with `rdflib` and `pyshacl`, which are already dependencies. No new runtime dependency. Analysis-only dependencies need Can's approval.
- **Import boundary:** code lives in `analysis/semantic/`. `analysis` may import `soc`; `soc` must never import `analysis`, which the existing import contract enforces.
- **Repository standards:** `./scripts/check` passes. The new modules get branch-coverage floors like the timeline module, and outputs are deterministic.
- **Freeze safety:** no change to anything under `soc/` except ontology additions (new terms only) and, if needed, a read-only helper. If a needed change would touch runtime behaviour, stop and log it.

## 7. Approaches considered

| | Approach | Trade-off | Decision |
|---|---|---|---|
| A | Read-only semantic layer: export, competency questions, SHACL-SPARQL, RQ2 table | Safe for the freeze; audits the system but doesn't reproduce any of its decisions | Folded into B |
| B | A plus a SPARQL shadow gate that recomputes the gate's ledger-based decision for every build | Strongest evidence that the semantics do real work; more effort and exact snapshot semantics | **Chosen by Can, 4 December** |
| C | Revive the coding-handover study with 48 fixtures | Most faithful to the proposal; a new domain that splits effort from the built system | Dropped |

## 8. Decided

- Approach B (Can, 4 December).
- Time is not a constraint; quality comes first (Can).
- Codex builds, Claude reviews and tests (standing project rule).

## 9. Left to the builder

- Exact IRIs for the new terms, and the named-graph naming scheme.
- The serialisation library details and how canonical ordering is achieved.
- The exact fault catalogue beyond the listed examples.
- Report page layout, within the timeline page's style.
- Which ontology-documentation generator to use, if it runs offline with no new runtime dependency. Otherwise write a small one.

## 10. Exit tests

1. The export of a scripted scenario ledger matches a committed golden TriG; a second export is byte-identical; the ledger's SHA-256 is unchanged.
2. The exported dataset parses in `rdflib` and conforms to the runtime shapes plus the analysis shapes.
3. Every competency question returns the same answer as its Python pair on every scripted scenario ledger and the toy run.
4. The shadow gate agrees with the code gate on every build of every scripted scenario ledger, for staleness, structural findings and acceptance. A test proves the SPARQL side never reads `StaleMarked`, the recorded `accepted` flag or the recorded structural findings, for example by deleting them from the graph before recomputing.
5. Mutation check of the shadow gate itself: deliberately break one rule in the SPARQL (for example ignore removed sentence IDs), and at least one authority-bound scenario must then disagree. This shows the agreement isn't vacuous.
6. Each fault in the catalogue is caught by the layer the matrix claims, and the matrix is generated, not hand-written.
7. The report pages contain no network references and render with no script errors.
8. `./scripts/check` passes with coverage floors for the new modules.
