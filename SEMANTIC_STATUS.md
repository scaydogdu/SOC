# Semantic audit implementation — 5 December 2026

Can requested implementation of the 4 December semantic-layer design on
5 December. That request authorizes approach B despite the source document's
retained "draft" header. The design document is preserved unchanged.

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
