# Semantic audit implementation — 5 December 2026

Can requested implementation of the 4 December semantic-layer design on
5 December. That request authorizes approach B despite the source document's
retained "draft" header. The design document is preserved unchanged.

## Namespace registration verified — 11 December 2026

The approved [w3id request #7459](https://github.com/perma-id/w3id.org/pull/7459)
merged on 9 December. Verified live HTTP responses on 11 December:

- `Accept: text/turtle`: namespace root → 301 slash redirect → 303 vocabulary
  redirect → HTTP 200, `text/turtle; charset=utf-8`.
- `Accept: text/html`: same root/slash chain → 303 HTML redirect → HTTP 200,
  `text/html; charset=utf-8`.
- The fetched Turtle graph has 475 triples and is isomorphic to the current
  repository vocabulary.

The current namespace is `https://w3id.org/soc-testbed#`; its registration is no
longer provisional/pending. The dated source evidence is
`docs/reference/namespace-verification-2026-12-11.json`. Earlier dated sections
retain their then-pending status. No ontology terms, runtime code, redirect
configuration or registered measure changed in this verification. Maintaining the
public redirect targets remains necessary; this does not certify study acceptance.


## Review F1/F2/F4/F5 hand-back — 9 December 2026

Applied approved `CODEX_BRIEF_REVIEW_FIXES.md` sections 2–4 before freeze. No
runtime rule, experiment arm, registered measure, spend setting, ontology term or
provider call changed. Claude's 9 December review records a successful visual
review of the original audit page on 5 December, closing that prior dependency.
The new presentation has automated checks; no additional manual visual review is
claimed. Can will set the revised freeze date; no freeze acceptance is implied.

### Positive histories and mutation sensitivity

Added four store-API histories, preserving the original seven:

- `revocation`: rendering/rule/strength unchanged, current ruling revoked, then
  the original build is gated stale and blocked.
- `strength`: rendering/rule unchanged and strength changes from must to should;
  the original build is gated stale and blocked.
- `overturn-sites`: provisional ruling narrows sites while keeping its rendering;
  the build used a retained site. `_needs_refresh` is false for that build, but
  the provisional version is globally overturned, making the code gate stale.
- `overturn-adjacent`: checks the gate before and closest reachable gate after
  overturn, plus a late old-version build. Both later gates are stale/blocked.

Equal overturn/gate sequence numbers are unreachable: the revision and gate are
separate, strictly ordered events, with an atomic overturn mark appended between
transition and gate. The three analysis query comparisons now use strict `<`.
The old `<=` versus `<` mutation was redundant on every valid ledger; the standing
catalogue tests the meaningful before/after relation by reversing `<` to `>`.
No synthetic same-sequence ledger or runtime exception was introduced.

`tests/fixtures/shadow-mutations.json` is the one catalogue for ten mutations:
revocation, strength, overturn branch, overturn ordering, removed sentences,
removed scope keys, authority, provisional limit, normative provisional ruling
and held blocking. Each mutation must have exactly one replacement site and
produce a disagreement on the scripted histories, or its named test fails. New
rules must add their own catalogue entry and positive history. Targeted results:
11 passed (ten mutation cases plus the positive-history/boundary test).

### Occupancy and representation

| Source group | Runs | Builds | Gates agreeing | Stale gates | Structural blocks | Text-input refusals |
|---|---:|---:|---:|---:|---:|---:|
| New + original scripted histories | 11 | 31 | 41/41 | 14 | 20 | 1 |
| Retained existing-suite scripted captures | 99 | 230 | 572/572 | 8 | 13 | 347 |

Counts come directly from `code_answers`, with per-run, authority-group and
source-group occupancy in the JSON and HTML reports. Populations overlap. The
suite has 357 total refusals: 347 text-input refusals, 10 structural-only refusals,
and 3 with both causes. The review's 357 wording counted total refusals; it is not
the number driven by text input. All 99 retained sources were loaded read-only
and their current shadow comparisons rechecked without disagreement.

`docs/reference/semantic-corpus-evidence.json` now includes per-source occupancy,
source groups and separate fault representation counts. The local retained
corpus HTML/JSON were refreshed too; prior measured CQ/lifecycle timings were
retained. Scripted reports were regenerated with fresh measured timings.

The regenerated matrix explicitly labels 12 `ledger and RDF` faults and six
`RDF export only` faults, with separate summary counts. The latter six cannot be
recorded through the ledger API; SHACL-SPARQL diagnoses their edited RDF export.
For edits to recorded ledgers, the hash chain detects every such edit and the
other layers identify broken rules. No graph-only row is credited as a system
fault caught only by semantics without its representation label.

### Presentation and new tests

`analysis.semantic report` and `corpus` accept `--view presentation`; the default
remains `audit`. The separate self-contained output is
`docs/examples/semantic-presentation.html`. It opens with labelled counts and
occupancy, then CQ2 with SPARQL/Python answers, an input-versus-recomputed stale
build diagram, the labelled fault matrix, an RQ2 table with no winner implied,
and text/held/scripted/RDFLib limits. Responsive boxes contain scrolling tables;
no scripts or resource loads are used. Rendering the same measured JSON twice is
byte-identical; collecting new benchmarks naturally produces new timings.

New tests include:

- `test_shadow_rule_mutation_catalogue_has_no_survivors` (10 cases)
- `test_shadow_new_histories_are_positive_cases_and_gate_boundary_is_strict`
- `test_semantic_report_occupancy_matches_code_oracle_by_source`
- `test_fault_matrix_labels_and_summarizes_representations_separately`
- `test_semantic_presentation_is_offline_escaped_ordered_and_repeatable`
- `test_semantic_presentation_handles_sources_without_stale_builds_or_questions`
- `test_semantic_cli_presentation_view_preserves_json_and_is_repeatable` (2 cases)

The paired competency/lifecycle/replay/hash test now covers all eleven histories.
All work remains pre-freeze in hashed paths. After freeze, semantic changes must
be logged for Can rather than silently applied.

`UV_CACHE_DIR=/private/tmp/soc-uv-cache ./scripts/check` exited 0:

```text
Private-content leak check passed.
All checks passed!
186 files already formatted
Success: no issues found in 74 source files
Contracts: 1 kept, 0 broken.
666 passed, 3 deselected in 273.53s (0:04:33)
TOTAL 6700 statements, 114 missed, 2306 branches, 120 partial, 97% coverage
semantic_analysis: 593/626 branches (94.7%)
episode: 88/94 branches (93.6%)
ledger: 373/406 branches (91.9%)
```

All configured floors and `git diff --check` passed. The three live tests were
not run. No provider call, paid operation, spend mutation or freeze manifest was
made. The untracked cooperation draft and any sign-in image remain excluded.



## Implementation

`analysis/semantic/` provides `export`, `query`, `report`, `corpus`, `fixtures`
and `ontology` commands. Dependencies remain the existing rdflib/pySHACL stack.
No runtime module was changed; only new ontology declarations were added under
`soc/`. The existing import boundary remains enforced.

- Hash-chain/public-episode verification, explicit read-only SQLite connections,
  SHA-256 guards and deterministic sorted/skolemized TriG. Named event graphs
  retain recorded snapshots; reconciled versions/epochs occupy a separate
  derived graph. A separate reconciliation check compares creation and closure
  facts with the derived intervals. VoID counts describe the exported quads.
- Twelve fixed `.rq` competency queries and independent event/model Python pairs.
  The pairs are new audit wrappers; CQ3 reuses the existing `_needs_refresh`.
- The shadow gate recomputes refresh requirements, provisional overturns,
  persistent history-dependent staleness, provisional/normative blocks, current
  usage counts and acceptance using SPARQL. The shadow input view excludes all
  recorded stale marks, structural findings and acceptance flags. It receives
  text findings after held mapping and explicitly does not claim to recompute
  the text checker, held mapping, standing or post-run unverified assignment.
- Analysis-only SHACL-SPARQL lifecycle constraints with Python pairs for the six
  requested rule families, plus snapshot/use-site checks. Runtime shapes remain
  untouched. Each report records agreement, code/shape size, new-pair provenance,
  cross-artifact joins and measured median runtimes, without choosing a winner.
- Eighteen generated fault injections, applied to RDF and, where representable,
  copied public event lists. Actual store APIs are replayed in a temporary ledger
  with runtime SHACL isolated out; model, hash-chain, runtime SHACL, analysis
  SHACL and shadow checks are measured separately. N/A means not exercised.
- Recorded agents/model instances, qualified role associations, executor epochs,
  delegation chains and optional verified cooperation snapshots are linked with
  PROV-O/FOAF. Unrecorded author identities are not fabricated.
- Self-contained escaped HTML/JSON reports and ontology documentation, with no
  scripts or external resources. Custom demo queries cannot use SERVICE/FROM.
  A mismatch is retained in the report and gives a nonzero CLI exit.
- Seven new API-generated scripted histories, and an opt-in pytest capture plugin
  for existing scenario ledgers. Capture keeps public files only and lists every
  rejected source in `capture-skipped.json`.

## Design interpretations and findings

These do not alter runtime behaviour or experiment policy:

1. The ballot constraint is restricted to triad approval semantics. Authorized
   dissent/abstention is valid, and SERIAL principal rulings may include advisory
   triad ballots. An initial over-broad analysis constraint incorrectly rejected
   `test_only_the_registered_principal_can_issue_serial_rulings_and_change_brief`;
   inspecting the API and recorded payload established the distinction. The
   conflict in the design wording is recorded in `OPEN_QUESTIONS.md`.
2. The initial SPARQL UNION layout placed filters inside groups whose time/build
   variables were bound outside the group. Authority-bound scenarios exposed
   unbound-filter failures. The corrected queries bind their own variables or
   use correlated EXISTS. No code answer was fed into those queries.
3. Initial capture ran before monkeypatch teardown, which the timeline read-only
   test exposed. Capture now wraps teardown and copies after fixture cleanup.
4. The timeline's intentionally malformed histories include unknown references
   and unsupported event types. These are explicitly refused, with reasons,
   rather than being counted as valid agreements or silently dropped.
5. CQ12 covers declared build-decision wording. It cannot establish arbitrary
   textual reuse without reading additional output artifacts, which is outside
   the allowed input list.
6. Fixed RDF/results are deterministic; empirical timing observations and new
   fixture UUIDs/timestamps naturally vary. No timing is used to alter a query.

No runtime defect has been silently patched. No provider request, spend change,
calibration decision, primary-metric change, registration or freeze was made.
A8's separate recovery-permission decision remains open.

## Verification

Results, corpus totals and report inspection are recorded below after execution.

Additional broad-corpus finding: two cooperation-observer scenarios inject an
administrative `impact` finding through `evaluate()`. A rule-name-only partition
misclassified it as a store structural output. The corrected partition uses the
store's fixed structural message templates and commitment IDs. These evaluator
findings are labelled inputs; true store structural findings remain excluded.
Legacy findings have no origin field, so the report records this convention
rather than claiming an independently stored origin. A regression scenario also
covers resolved held sites. CQ12 additionally distinguishes scope-confirmed
retired-site reuse from candidates with missing use-site evidence, and excludes
known retained-site uses.

### Final check

`ruff format` ran. `UV_CACHE_DIR=/private/tmp/soc-uv-cache ./scripts/check`
exited 0 on the final source:

```text
All checks passed!
162 files already formatted
Success: no issues found in 69 source files
Contracts: 1 kept, 0 broken.
519 passed, 3 deselected in 140.13s (0:02:20)
semantic_analysis: 536/568 branches (94.4%)
```

All other branch floors passed. The new semantic group enforces a 90% floor.
The sixteen named tests in `tests/scenario/test_semantic_layer.py` expand to
22 scenario cases (seven histories in the parameterized comparison test):

- `test_semantic_export_is_golden_deterministic_parseable_and_read_only`
- `test_semantic_competency_pairs_and_shadow_gate_match_scripted_histories`
- `test_shadow_does_not_read_targets_and_mutation_is_detected`
- `test_optional_public_artifacts_and_cooperation_are_lifted_without_private_reads`
- `test_semantic_input_changes_and_broken_ledgers_fail_closed`
- `test_semantic_fault_matrix_is_executed_and_distinguishes_layers`
- `test_semantic_report_contains_paired_results_and_no_network_dependencies`
- `test_semantic_cli_exports_queries_reports_and_protects_inputs`
- `test_semantic_capture_copies_only_verified_public_runs`
- `test_semantic_reconciliation_rejects_edited_intervals`
- `test_semantic_principal_ballots_are_advisory_and_valid`
- `test_semantic_python_lifecycle_pairs_report_corrupt_primitive_records`
- `test_semantic_source_validation_rejects_unknown_references_and_orphan_gates`
- `test_semantic_evaluate_impact_is_input_and_resolved_held_sites_are_excluded`
- `test_semantic_tombstone_query_requires_retired_scope_evidence`
- `test_semantic_fault_matrix_never_credits_an_unsupported_baseline`

Store fault-detection credit additionally requires a successful unmodified
baseline replay. Unsupported baseline replays produce N/A, never a claimed catch.

### Corpus evidence and demonstration artifacts

The opt-in capture ran the full repository suite with
`PYTEST_ADDOPTS='-p analysis.semantic.capture --semantic-corpus /private/tmp/soc-semantic-final-captured'`.
The retained source inventory and per-test hashes are committed in
`docs/reference/semantic-corpus-evidence.json`.

| Source | Authority | Runs | Builds | Gate checks | Gate agreements |
|---|---|---:|---:|---:|---:|
| Existing scenario captures, including the timeline toy run | set | 95 | 230 | 572 | 572 |
| Existing scenario captures | not set | 4 | 0 | 0 | 0 |
| New API-generated semantic scenarios | set | 6 | 24 | 29 | 29 |
| New API-generated semantic scenarios | not set | 1 | 2 | 3 | 3 |

Every captured source's twelve competency pairs and six lifecycle pairs agreed:
1,188 competency comparisons and 594 lifecycle comparisons in the existing
99-source corpus, plus 84 and 42 in the seven new scripted runs. Empty answers
are not disguised as nonempty evidence; per-question occupancy is retained in
the corpus evidence. Every recorded gate check is compared separately, including
rechecks; ungated builds receive no acceptance-agreement credit. These are audit
counts, not independent experimental units.

Capture explicitly rejected 351 candidate files: 344 lacked an episode binding
(most are caches rather than ledgers), two came from the deliberately tampered
cooperation-projection test, two had deliberately broken hash chains, two had
unsupported/malformed recorded references, and one was a deliberately unsafe
private-journal path. The exact test IDs and rejection reasons are retained.
No rejected source is counted as an agreement.

The generated eighteen-fault matrix is included in both the example report and
the corpus evidence. Its actual detections, non-detections and N/A cells remain
visible; store credit requires a successful baseline replay. The reports make
no claim about Pilot A/B or main-model campaigns: no such ledgers were present
in the workspace search.

Delivered examples:

- `docs/examples/semantic-audit.html` and `.json`: seven scripted sources, all
  twelve questions, history/current-only gate comparison, lifecycle/RQ2 tables,
  actual median timings and the generated eighteen-fault matrix.
- `docs/examples/semantic-history.trig`: standard RDF dataset for a live query demo.
- `docs/reference/soc-ontology.html`: offline vocabulary, shapes and example query.
- `docs/reference/semantic-corpus-evidence.json`: existing-suite source inventory,
  hashes, counts, rejections and generated fault evidence.

Full existing-corpus HTML/JSON reports are also retained locally under
`/private/tmp/soc-semantic-corpus/`; the committed evidence avoids duplicating
that large page. Regeneration commands are in the README.

### Report inspection limit

Static parsing found zero script tags, resource-loading attributes, event-handler
attributes, CSS imports or CSS URL loads in the example, ontology and full-corpus
pages (2,032, 505 and 27,340 elements respectively). The pages contain no scripts
that could produce JavaScript errors.

Actual visual rendering remains **unverified**: the browser tool rejected the
local `file://` URL under its protocol policy. No alternate browser surface,
server workaround or policy bypass was attempted. Therefore design exit test 7
is only statically checked, not claimed visually complete. The artifacts are
ready for Can/Claude to open locally and review. No independent Claude review
has been claimed.

## Query-file view consistency — 5 December 2026

Review reproduced a CLI discrepancy on the committed history dataset: `query
DATASET CQ5` returned three reconciled version/executor rows, while passing
`queries/CQ5.rq` returned ten rows from the complete union of recorded and derived
graphs. CQ10 similarly returned four versus eight rows. The fixed CQ/report
pipeline was already using the correct view; its corpus evidence is unchanged.

Custom SELECT query files now use the same reconciled competency view as CQ
names. `--raw` explicitly selects the full dataset for custom files. Named CQs
reject that flag so the fixed audit question cannot silently change meaning.
Results have stable ordering and complete variable keys, including empty strings
for missing bindings; SPARQL multiplicity is preserved. Both modes retain the
SERVICE/FROM network restriction and source-file immutability checks.

`test_semantic_query_files_match_named_questions_and_raw_is_explicit` compares all
twelve query files with their named forms, reproduces the CQ5/CQ10 raw differences,
checks duplicate/unbound SELECT results, rejects raw named queries and remote
SERVICE access, and verifies the dataset hash is unchanged. The focused CLI
scenarios passed (2 passed, 21 deselected). `docs/semantic-demo.md` supplies an
offline walkthrough over committed artifacts, including the graph-selection
example and the limits of the shadow-gate claim. No runtime, ontology, experiment,
provider, spending or existing corpus-answer change is involved.

Final verification for this increment: `ruff format` ran and `./scripts/check`
exited 0:

```text
All checks passed!
163 files already formatted
Success: no issues found in 69 source files
Contracts: 1 kept, 0 broken.
520 passed, 3 deselected in 139.14s (0:02:19)
semantic_analysis: 538/570 branches (94.4%)
```

All other branch floors passed. A subprocess smoke check against the committed
demo dataset confirmed CQ5 named/file/raw row counts of 3/3/10 and CQ10 counts
of 4/4/8. Existing corpus reports need no regeneration: their query path and
answers were already using the reconciled view. The browser inspection limit
recorded above remains unchanged.

## Fault attribution requires a clean baseline in every layer — 5 December 2026

Review extended the existing store baseline safeguard to all six matrix layers.
Before the fix, a source that already failed runtime SHACL, analysis SHACL or the
shadow gate could make an unrelated mutation appear to be detected by that layer.
Three regression cases reproduced this with copied SQLite histories whose hashes
were recomputed correctly: a missing source quote already failed the two SHACL
layers, and a deliberately incorrect recorded acceptance flag already failed the
shadow comparison. All three tests failed against the old implementation.

`baseline_checks` now records the original model, hash-chain, isolated-store,
runtime-SHACL, analysis-SHACL and shadow-gate results. Results are cached per
source and retained in each fault's JSON evidence. A detection gets credit only
when its own layer passed the unmodified source. Failed or unassessed baselines
produce N/A, with the original reason. Shadow attribution additionally requires
at least one original gate observation; an empty comparison cannot serve as
validation. Baseline comparison exceptions also remain unassessed.

New scenario cases:

- `test_semantic_fault_matrix_does_not_credit_preexisting_failures` (runtime SHACL,
  analysis SHACL and shadow gate; three cases with hash-valid forged sources).
- `test_semantic_fault_matrix_requires_baseline_gate_opportunities`.
- `test_semantic_fault_matrix_keeps_baseline_comparison_errors_unassessed`.

The existing full catalogue scenario now also asserts that every credited cell
has an explicitly passing baseline. The focused baseline scenarios passed:
`6 passed, 22 deselected in 5.36s`.

Regenerated the eighteen-fault matrices in the seven-run example, the 99-source
corpus evidence, and the local full-corpus report. No existing detection cell
changed for these clean source corpora; they now include the baseline proof.
Query/lifecycle answers, run/build/gate totals, and the original benchmark
observations were preserved. Report wording, the README and the offline demo
explain the stricter N/A semantics. No runtime, ontology, dataset, experiment,
provider, spending or registered-measure change is involved. Browser rendering
remains outside the verified checks under the previously recorded restriction.

`ruff format` ran. The final `./scripts/check` exited 0:

```text
All checks passed!
163 files already formatted
Success: no issues found in 69 source files
Contracts: 1 kept, 0 broken.
525 passed, 3 deselected in 148.79s (0:02:28)
semantic_analysis: 544/576 branches (94.4%)
```

All other branch floors passed. Static parsing of the regenerated example and
full-corpus HTML also passed the no-script/resource-load checks. Source and
corpus hashes were guarded during regeneration. The unrelated cooperation-plan
draft was not modified or included.

## Reproducible SHACL diagnostics — 6 December 2026

Review reproduced different `sh:sourceShape` strings when validating the same
faulty dataset twice: anonymous property shapes received fresh Turtle-parser
blank-node identifiers. Runtime-core findings also followed dataset graph
iteration order. Neither variation changed validity, but both made repeated
fault evidence differ on unchanged inputs.

Analysis validation now works on a separate mutable canonical copy of the shapes
with namespace bindings preserved. Blank nodes remain blank nodes: changing a
SHACL sequence-path list into a skolem IRI would change path semantics. pySHACL's
bookkeeping triples are confined to the copy, and the runtime shape files are
unchanged. Anonymous shape references use canonical `_:cb...` labels; named
shape IRIs retain their existing form. Event graphs and shape findings are
reported in stable order. Runtime-core shapes are prepared once per inspection.

New scenarios:

- `test_semantic_diagnostics_are_stable_across_shape_parses`: repeat validation,
  stable sorted findings, equivalent shapes with different parser labels,
  unchanged caller triples and preserved blank nodes.
- `test_semantic_fault_evidence_is_repeatable`: complete fault-evidence equality
  on repeated runs, with unchanged source database SHA-256.

Both tests failed against the previous implementation. The fix passed those
scenarios plus the golden export and seven existing scripted histories:
`10 passed, 20 deselected in 11.92s`. Fresh-process checks also produced identical
validation JSON under `PYTHONHASHSEED=1,17,91` (five runtime-core findings).

Regenerated each eighteen-fault matrix twice for both the seven-run example and
99-source corpus. Each full matrix repeated identically; detection cells and
source hashes were unchanged. The example and corpus evidence now carry stable
shape references and finding order. The original query results and query timing
observations were retained because that query path is unchanged.

Refreshed all 42 example and 594 corpus lifecycle-pair timings with three
repetitions per side, including canonicalization through the same helper used by
the audit command. Rule answers were asserted unchanged. These are measured
observations, not a controlled performance comparison or evidence of a winner.

`ruff format` ran. The final `./scripts/check` exited 0:

```text
All checks passed!
163 files already formatted
Success: no issues found in 69 source files
Contracts: 1 kept, 0 broken.
527 passed, 3 deselected in 176.01s (0:02:56)
semantic_analysis: 546/578 branches (94.5%)
```

All other branch floors passed. No runtime, ontology, experiment, provider,
spending or registered-measure change was made. The previously recorded browser
inspection restriction remains; no visual-rendering claim is added.

## SPARQL query result forms — 6 December 2026

Review reproduced `TypeError: 'NoneType' object is not iterable` for ASK and
CONSTRUCT files: the CLI treated every result as SELECT and iterated `vars`.
Custom queries now dispatch by result form. SELECT keeps its JSON row contract,
ASK returns a JSON boolean, and CONSTRUCT/DESCRIBE return deterministic Turtle.
Graph output canonicalizes blank-node labels while retaining RDF terms and
literal language/datatype/multiline content; empty graphs remain valid empty
Turtle. The reconciled/default versus explicit `--raw` views are unchanged.
The SERVICE/FROM network restrictions apply to all
forms; DESCRIBE uses local RDFLib descriptions and does not dereference absent
resource IRIs. Named CQ output and the report/query pipeline remain unchanged.

The review also exposed pinned-engine limitations. Raw bindings preserve wholly
unbound SELECT rows but also expose empty aggregate placeholders, creating a
false CQ7 row. The public iterator is retained to protect the verified questions.
Bare literal filters can be optimized incorrectly (`ASK { FILTER(false) }`
returned true); the CLI now rejects literal-only filters and suggests an explicit
comparison. `FILTER(1=0)` returns false. The limitations and a bound-marker demo
workaround are recorded in `OPEN_QUESTIONS.md`; no runtime dependency upgrade or
engine patch was made. This is not a claim of complete SPARQL edge-case conformance.

`test_semantic_cli_supports_query_forms_and_preserves_select_contract` exercises
all four forms in both views: true/false ASK, empty results, stable graph output,
blank nodes and literal round-tripping, local/absent DESCRIBE, duplicate SELECT
rows with unbound fields, blocked network clauses and literal filters, and an
unchanged dataset SHA-256. The named/file equivalence and existing CLI scenarios
also passed (`4 passed, 28 deselected in 5.34s`). The reusable ASK and CONSTRUCT
queries are committed beside the demo dataset and documented in the demo guide.

Final verification: `ruff format` ran and `./scripts/check` exited 0:

```text
All checks passed!
163 files already formatted
Success: no issues found in 69 source files
Contracts: 1 kept, 0 broken.
529 passed, 3 deselected in 176.43s (0:02:56)
semantic_analysis: 560/596 branches (94.0%)
```

All other branch floors passed. Subprocess checks over the committed history
confirmed the ASK demo returns true and the CONSTRUCT demo returns two identical
Turtle triples on repeat execution. Existing corpus and report data require no
regeneration: the named-query path, recorded RDF and audit rule evaluation did
not change. No runtime, ontology, experiment, dependency, provider, spending or
registered-measure change was made. The unrelated cooperation-plan draft remains
untouched; the previously recorded visual-inspection limit still applies.
