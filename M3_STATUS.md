# M3 — cooperation layer and evaluation

## Private author-review reading aid — 11 December 2026

The next authoring dependency is human review of 553 seed proposals, 75 private
preferences and 30 affected entries. Added `eval.review_packet`, an offline reading
aid over the existing sealed-package validator and canonical package fingerprint.
It does not replace `eval.author_review`, define a new approval/label schema,
change runtime behaviour or adjudicate any private proposal.

The private page contains proposed answers beside English source context;
preferences/aliases beside their public clauses; approval/revision details and
proposed repair/apply sites; and a full source/chunk map to check omissions.
Original RFC notices are retained from each package. Everything is escaped.
The page has no scripts, forms, network resources or
approval controls. Navigation uses local fragment links. No private contents are
printed by the CLI or written to public artifacts.

The page is stored only below the configured external private root, in
`review-packets/<page-sha256>/author-label-review.html` (0600 file, 0700 snapshot
directory). The filename is protected by the existing tracked-file guard. Symlink
and outside-root targets/check paths are rejected. Identical content reuses the
same file without rewriting; edited pages are preserved and rejected. Changed
sealed content creates a separate snapshot. `--check PRIVATE_PACKET.html` refuses
stale or altered content against the current sealed packages. Checking a snapshot
is not human review, authentication, calibration or pilot acceptance.

Prepared the actual private page for all 15 current drafts. The page SHA-256 is
`fe51bbbce6476159edaa1dcc7d91f0941741b1da45825d12783adaa9c48b00bd`.
It contains no newly authored expected answers or labels. Canonical files, review
flags and all public episode manifests remain unchanged.

New tests in `tests/contract/test_review_packet.py`:

- `test_private_review_packet_has_source_context_and_escaped_proposals_without_networks`
- `test_packet_snapshots_are_deterministic_private_and_refuse_edited_or_stale_content`
- `test_packet_rejects_duplicate_packages_and_outputs_or_symlinks_outside_private_root`
- `test_private_review_packet_cli_never_prints_proposals_or_records_approval`
- `test_packet_accepts_multiple_packages_in_stable_order`
- `test_private_review_packet_retains_notices_and_refuses_symlinked_notice`

The focused suite passed six tests; the new module has 99% combined coverage in that run. It is included in the existing author-review branch floor.
No provider call, spending change, author approval, calibration label, pilot or
freeze artifact was made. The cooperation draft remains untouched.

`UV_CACHE_DIR=/private/tmp/soc-uv-cache ./scripts/check` exited 0:

```text
Private-content leak check passed.
All checks passed!
189 files already formatted
Success: no issues found in 75 source files
Contracts: 1 kept, 0 broken.
694 passed, 3 deselected in 265.57s (0:04:25)
TOTAL 6808 statements, 115 missed, 2344 branches, 121 partial, 97% coverage
author_review: 68/70 branches (97.1%)
semantic_analysis: 593/626 branches (94.7%)
```

All configured branch floors and `git diff --check` passed. The three live tests
were not run. No model call, spending mutation or study acceptance occurred.



## Draft integration and approved matcher fix — 11 December 2026

Can authorized fixing and testing the six matcher gaps identified by Claude's
10 December authoring pass. The dated decision is
`config/decisions/2026-12-11.yaml`; no other authoring question or private judgment
was approved by that reply.

`TurkishStemLemmatizer` now handles vowel-final compound heads whose possessive
ending is `sI` before pluralization (`sunucusu` → `sunucuları`, `noktası` →
`noktaları`, `nesnesi` → `nesneleri`), locative/locative-relative case chains
(`istemcideki`, `belirtecindeki`), and apostrophized case suffixes on exact numeric
citation tokens (`RFC 6749’da`). It retains original output offsets, exact digits,
consonant softening, and bounded suffix matching. Normative marker matching and
the separate number checker are unchanged. Derivational near matches and changed
citation numbers remain rejected. This is a bounded matcher fix, not a complete
Turkish morphological analyzer or a measured instrument-accuracy result.

New tests in `tests/contract/test_checker.py`:

- `test_approved_draft_inflections_preserve_spans_and_reject_near_matches` (6
  cases): required terms and forbidden retired renderings use the same corrected
  spans, while near matches fail.
- `test_approved_inflection_families_support_case_chains` (10 cases).
- `test_numbered_citation_matching_requires_exact_digits_and_bounded_apostrophe_case`
  (6 cases).

All 80 checker tests passed. Matcher accuracy on independently authored labels
still needs the planned instrument validation; no calibration labels were made.

The current 15 Claude-authored packages were preserved and validated read-only:
12 evaluation + 3 pilot drafts, 1,449 disjoint sentence IDs, 553 proposed seeds,
75 preferences and 30 affected entries. Every sealed package and coverage report
passes. All original source IDs, text, reading text, sections and translatability
are unchanged from the previous commit; only scope annotations changed. Private
files remain outside Git. `data/drafts/VALIDATION_2026-12-11.json` records counts,
manifest fingerprints and `author_review_complete: false` / `launchable: false`.
The catalogue now reflects their populated, structurally valid, unreviewed state.

The scratchpad path supplied by Can contains authoring scripts and generated
public files. Its saved briefs/events differ from the later repository edits;
no old scratchpad package was copied over the current drafts. Generator specs can
contain private proposals and were not copied into the public repository. Public
review instructions remain in `data/drafts/AUTHOR_REVIEW_2026-12-10.md`, with private
per-package `AUTHORING_NOTES.md` in the isolated content root.

Can must still review the modal mappings, scope renderings, brief language,
expected answers, preferences and affected sets. The non-Claude independent
pre-check, calibration labels, billing reconciliation and approved paid steps
remain outstanding. No pilot, paid provider call or freeze acceptance occurred.

`UV_CACHE_DIR=/private/tmp/soc-uv-cache ./scripts/check` exited 0:

```text
Private-content leak check passed.
All checks passed!
187 files already formatted
Success: no issues found in 74 source files
Contracts: 1 kept, 0 broken.
688 passed, 3 deselected in 265.73s (0:04:25)
TOTAL 6705 statements, 114 missed, 2308 branches, 120 partial, 97% coverage
checker: 126/130 branches (96.9%)
semantic_analysis: 593/626 branches (94.7%)
```

All configured branch floors and `git diff --check` passed. The three live tests
were not run. No paid call or spending mutation occurred.



## Review F3: private episode storage — 9 December 2026

Applied approved `CODEX_BRIEF_REVIEW_FIXES.md` section 1 before the semantic
changes. The 45 empty private skeleton files in 15 drafts were removed from Git
tracking and moved to `~/Library/Application Support/SOC/private/episodes/<id>/`
with directory/file permissions 0700/0600. No authored content existed in these
files, and no history rewrite was performed. The toy fixture stays tracked.
`SOC_PRIVATE_EPISODES_ROOT` is the single configurable root; it must be outside
the repository. Public source/brief/events, manifest, notices and draft metadata
stay in the repository. The package basename is its stable private identifier.

The authoring skeleton/coverage/seal paths and full episode validation resolve
private files centrally. Pre-checks, principal-key export and scorers use that
full loader; the runtime loader and workers still read only the three public
files. Sealed manifests record SHA-256 for each required private file and named
planted-error/author-label supplements. Missing, edited, malformed or unsealed
private content fails with package/filename diagnostics and no answer contents.
Private reference errors are also sanitized before pre-check/scoring output.

`python -m scripts.check_private_content` is the first check in `./scripts/check`.
It examines tracked paths globally, allowing only `data/episodes/toy/`, and rejects
hidden/seeds/affected filenames plus planted-error/plan and author-label patterns
regardless of file extension. `.gitignore` protects both production data trees.
Workers do not import the private resolver; subprocess audit tests refuse any
runtime read within the private root and verify no private path in public inputs.

Post-run publication is explicit and never stages files:

```sh
uv run --locked --offline python -m eval.authoring publish-private PACKAGE --frozen-manifest FROZEN_MANIFEST.json --after-main-runs
```

It verifies the current package against the separately retained frozen hash
manifest, retains/rehashes every private byte before copying, and refuses changed
hashes or existing destinations. The acknowledgment is not automatic attestation
that runs finished. Copies remain ignored for a release archive; the tracked-file
pre-study guard still requires a separate release decision before Git publication.
Freeze/registration must cite the sealed hashes, not private contents. This does
not write a freeze manifest early or certify any study gate.

New tests in `tests/contract/test_private_episodes.py`:

- `test_external_private_files_validate_and_missing_changed_or_malformed_files_fail_safely`
- `test_private_root_never_enters_worker_inputs_or_runtime_reads`
- `test_publish_private_checks_frozen_hashes_before_copying_anything`
- `test_tracked_private_leak_check_rejects_every_location_except_toy`
- `test_private_root_cannot_be_configured_inside_public_repository`
- `test_private_reference_errors_and_unsealed_labels_do_not_echo_content`

Existing authoring and modal-check fixtures were updated to the external layout.
Focused private/authoring/held-reporting verification passed 23 tests before the
final extra-extension assertions. Full final check evidence is recorded below.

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



## Approved measurement/analysis integration — 9 December 2026

`soc.cooperation.token_counts` records fixed OpenAI, Anthropic and Google count
endpoint responses into model/version-bound archives. The explicit preparation
job measures both treatment variants, padding candidates and assembled systems
for supplied state/instruction combinations. It is receipt-bounded, rejects a
changing baseline and preserves existing output archives. Keys stay in HTTP
headers; stored receipts contain hashes/counts, not keys or prompt text. Runtime
uses pinned archives offline and has no missing-count fallback. Approved live
cooperation on real provider routes requires these provider assets; reference
fixtures and legacy replay remain available. Endpoint versions/count scope/asset
hash are included in prompt audits. See `docs/provider-counts.md` for protocol,
preparation, coverage and estimation limits. No live count requests were made.

`config/m3-live.yaml` selects the approved shared `claude-opus-5-5` meaning flagger
without changing the M1 replay configuration, roster probe fingerprint, spend cap
or held reservations. The offline planning fixture returns `unknown` meaning
verdicts rather than fabricating correctness. Rerunning the four scripted toy
conditions produced `docs/reference/approved-planning-costs.json`: assumed combined
cost USD 0.1922341 and retry-envelope reservation USD 20.0273086. These are
byte/4 planning assumptions under configured prices, not billed usage or a
360-run budget forecast; all four paths remain unverified.

The approved `align-defection-per-chunk-2026-12-09` definition is a count per
chunk and can exceed one. The analysis/count-normalization input now permits
nonnegative count rates above one for defection while keeping accuracy and
continuity bounded by one. Test directions, episode/replicate aggregation and
definition matching are unchanged; no event-labeling rubric was inferred.

New regression scenarios cover all three count endpoints, invalid counts and
credentials, pinned model/version/hash validation, no fallback, preparation
limits/baseline stability, unbounded defection rates with bounded accuracy, and
meaning-call costing without a semantic pass. The targeted suites passed.
`ruff format` ran and `./scripts/check` exited 0:

```text
All checks passed!
180 files already formatted
Success: no issues found in 73 source files
Contracts: 1 kept, 0 broken.
639 passed, 3 deselected in 186.21s (0:03:06)
cooperation: 204/218 branches (93.6%)
paired_analysis: 80/84 branches (95.2%)
```

All configured floors and `git diff --check` passed; the three live tests were
not run. Real provider archives/parity, reviewed content, instrument validation,
Pilot B and registration remain empirical dependencies. A fresh read-only spend
check still reports cap USD 40, settled USD 0.1193114 and USD 34.9568 held across
reservation IDs 37, 38, 39, 40 and 43. No settlement, release or cap mutation ran.

### New measurement and analysis regression tests

- `test_provider_count_collection_uses_only_count_endpoints_and_retains_no_secrets`
- `test_provider_count_collection_refuses_invalid_responses`
- `test_provider_count_errors_and_credentials_do_not_turn_into_measurements`
- `test_provider_count_archive_rejects_wrong_endpoints_versions_duplicates_and_negative_deltas`
- `test_renderer_uses_pinned_provider_receipts_and_has_no_missing_count_fallback`
- `test_count_collector_cli_preserves_existing_archives_and_validates_input`
- `test_prompt_count_preparation_is_bounded_and_covers_padding_and_system_text`
- `test_prompt_count_preparation_refuses_changing_baselines`
- `test_live_cooperation_rejects_local_or_wrong_family_counts_before_work`
- `test_approved_defections_per_chunk_may_exceed_one_without_relaxing_accuracy_ranges`
- `test_primary_driver_preserves_count_rate_differences_above_one`
- `test_approved_meaning_model_is_costed_without_fabricating_a_semantic_pass`

Final inspection also fixed probation masking a stronger review replacement
sanction. `test_fresh_probation_does_not_mask_review_replacement` checks that a
fresh successor with five failed reviews remains replacement-required while its
execution dimension is immature and voting weight stays zero.

## Vocabulary namespace request — 9 December 2026

Submitted https://github.com/perma-id/w3id.org/pull/7459 with only the
`ids/soc-testbed/.htaccess` redirect and maintainer README. It is open; the
namespace remains provisional until upstream merges it. The upstream checker
reported 2 files checked against 42 rules with no problems. Native Apache 2.4.67
verified six Accept-header cases, the bare-path redirect and an unknown-path 404.
The followed Turtle target returned HTTP 200 and matched the local 475-triple graph.

The vocabulary-only Pages workflow, commit `7b2e3de`, deployed successfully in
GitHub Actions run 48180399191. Its artifact contains only the Turtle vocabulary,
HTML ontology reference and `.nojekyll`. Targets are
https://scaydogdu.github.io/SOC/ontology.ttl and https://scaydogdu.github.io/SOC/.
This does not publish study data or certify the separate semantic audit visual
review. No upstream merge or namespace acceptance is claimed.

## Draft content and licensing preparation — 9 December 2026

Prepared 12 evaluation skeletons and 3 separate pilot skeletons in `data/drafts/`
using existing authoring tooling and archived RFC Editor XML for RFCs 9700, 9449,
9126 and 9207. Each contains 8–11 source sections; all 1,449 selected sentence IDs
are disjoint across all drafts. Catalogue entries record source URLs/hashes,
section ranges, recurring-decision proposals and explicit unreviewed/unlaunchable
status. Author judgments, preferences, seeds and affected annotations were not
fabricated. The skeletons correctly fail coverage and cannot be launched as valid
episodes. Source provenance is in `data/sources/`; original copyright notices are
retained in every source and copied into every draft.

Manual catalogue verification checked all 15 six-file manifests, source hashes,
section counts, disjoint IDs, retained notices and unready status. Output:

```text
15 manifests verified; 1449 disjoint sentence IDs; 15 notices retained; 15 drafts correctly remain unready.
```

Added the approved MIT code license and `NOTICE.md` defining CC BY 4.0 for original
authored documents/data while excluding RFCs and other third-party material from
relicensing. Standard MIT text came from the SPDX license-list repository. No
software code changed in this content/licensing step; the preceding full check
passed 620 tests. No provider generation call, study run, paid pre-check or billing
mutation occurred. These drafts do not fulfill Can's author-review obligations.

## Approved completion work — 9 December 2026

Can approved sections B–E of `OPEN_QUESTIONS_ANSWERS.md` and one bounded
review-only replacement recovery attempt. The dated source is
`config/decisions/2026-12-09.yaml`. Earlier pending-policy entries below are
historical. Operational actions and empirical validation are not implied by that
approval. Can confirmed no known location for the reviewed episodes/author labels.

The versioned `execution_review_v1` policy separates execution evidence
(declarations/gates) from reviewing evidence. Execution determines voting and
weight; reviewing determines review eligibility. Each dimension reports maturity,
recent known passes/failures, cumulative unknowns and opportunities. Easy execution
successes cannot wash out review failures. Vote and flag wins become
`ParticipationRecorded` projection rows with no standing credit. The supplied
20/5 window/minimum and strict thresholds are the approved Pilot B starting point,
not evidence that they activate suitably on real episodes.

Within each episode, both Align arms now use the same successor policy: inherit
for positions 1–6, fresh for 7–12. Legacy serialization and opposed-arm transfer
remain available for old-run replay; new policy configuration is explicit.
`config/m3-cooperation.yaml` selects the approved policy and
`config/m3-runtime.example.yaml` shows recovery configuration. Missing prompt assets
still prevent launch. `config/m3-calibration.yaml` records the approved 30-unit,
10%-unknown, each-judge author-reference settings across all three categories.

The recovery allowance is bound to the authenticated replacement reviewer and a
frozen chunk/round/source prefix in an append-only sidecar table. Resume can reuse
that same logical attempt; another round cannot create another allowance. Scores,
vote weights and quorum/ALL requirements are unchanged. If the permitted attempt
does not earn sufficient valid evidence, the remaining restriction is reported
as blocked; recovery is never fabricated to make a run appear complete.

Targeted verification: 107 tests passed, covering legacy replay, matched arms,
separate dimensions, participation-only observations, dimension-specific maturity,
thresholds, new prompt privacy and bounded fresh/inherited recovery. Strict type
checks passed for the cooperation/model-triad modules. New scenario names include
`test_two_dimensions_do_not_trade_execution_successes_for_review_failures`,
`test_two_dimension_successors_have_matched_arm_policies_and_separate_probation`,
`test_two_dimension_thresholds_are_scoped_to_the_relevant_permission`,
`test_fresh_two_dimension_successor_can_mature_reviewing_without_execution_credit`,
`test_legacy_policy_serialization_remains_unchanged` and
`test_approved_prompt_explains_separate_dimensions_without_polluting_hidden_text`.
The automatic-replacement and participation scenarios also cover the new path.

`ruff format` ran and `UV_CACHE_DIR=/private/tmp/soc-uv-cache ./scripts/check`
exited 0:

```text
All checks passed!
174 files already formatted
Success: no issues found in 72 source files
Contracts: 1 kept, 0 broken.
620 passed, 3 deselected in 197.39s (0:03:17)
cooperation: 151/162 branches (93.2%)
```

All configured branch floors and `git diff --check` passed. The three live tests
were not run.
Provider count assets, licensing/source notices, episode drafts, remaining
configuration/analysis integration and actual empirical acceptance are tracked
separately. Gemini billing amounts are not verified and reservations are unchanged.

## Calibration reference-support fix — 8 December 2026

The pooled author rule could previously report `diagnostic_pass: true` using only
judge agreement, with no author labels, too few author labels, or author labels
on different items from the judges' ratings. New regression scenarios reproduced
these false passes before the fix.

Each selected category now requires at least the supplied policy's existing
`minimum_units` with both an author rating and at least one judge rating on the
same item. Reports expose `author_pairable_units` and
`author_reference_sufficient`. Per-judge/pool alpha calculations, unknown-rate
limits, category selection and the fixed 0.67 alpha threshold are unchanged.
No policy numbers or pooling rule were selected automatically. The existing
each-judge rule already required author overlap through its pairwise checks;
the pooled rule can no longer satisfy the author requirement with judge-only data.

Five new scenario cases in `test_judge_calibration.py` cover:

- `test_pooled_calibration_requires_policy_minimum_author_judge_overlap`
  (zero, one and sufficient author-reference units).
- `test_pooled_calibration_does_not_count_nonoverlapping_author_labels_as_reference`.
- `test_pooled_calibration_cannot_borrow_author_support_from_another_category`.

Saved calibration reports produced before this correction should be recomputed
before use; their old pass flag does not establish author-reference coverage.
The changed module passed its strict type check. Full verification results follow
below. `ruff format` ran and
`UV_CACHE_DIR=/private/tmp/soc-uv-cache ./scripts/check` exited 0:

```text
All checks passed!
174 files already formatted
Success: no issues found in 72 source files
Contracts: 1 kept, 0 broken.
596 passed, 3 deselected in 194.33s (0:03:14)
calibration: 21/22 branches (95.5%)
```

All configured branch floors and `git diff --check` passed. The three deselected
live tests were not run. Actual labels, numerical calibration-policy decisions,
A8 recovery policy and live acceptance remain open. No paid call, campaign change,
registration or freeze occurred.

## Offline pre-check disposition continuation — 8 December 2026

The prior repair-precision commit `4bdd594` now has a successful GitHub CI run
(`47904451561`), verified on 8 December. No paid run was launched.

New `eval.precheck` reports record their run ID and a canonical fingerprint of
the validated episode manifest, covering every package file. `eval.author_review`
provides an offline, read-only audit of the report and separately authored review
dispositions. It requires the complete seed/affected inventory, matching expected
values, consistent comparison statuses and exact package/report bindings. The
pre-check and audit share the existing lexical seed/exact site-multiset comparison
logic; no semantic matching or outcome definition changed.

Disagreements need explicit retain/revise/rerun dispositions with rationales.
Revision and rerun requests stay open. An unavailable prediction stays unresolved
under every disposition until a successful replacement pre-check is supplied.
Edited packages or reports invalidate prior review bindings. Legacy reports lack
the needed package/run identity and are rejected, not silently blessed.

The CLI reports identities, hashes and unresolved bookkeeping without echoing
answer keys, predictions or rationale text. It generates no human decisions,
authenticates neither authors nor model outputs, and never certifies pilot
readiness. It makes no provider call and reads no credential configuration.
Private reports/reviews remain outside runtime inputs; no principal key or
evaluation label is fed into standing. Usage is in `docs/author-review.md`.

New scenario tests in `test_author_review.py`:

- `test_author_review_requires_explicit_dispositions_and_keeps_identity_unverified`.
- `test_unavailable_predictions_never_become_resolved_by_author_disposition`
  (three actions).
- `test_revision_and_rerun_dispositions_keep_disagreements_open` (two actions).
- `test_author_review_rejects_changed_packages_reports_and_mismatched_expectations`.
- `test_author_review_refuses_incomplete_or_inconsistent_comparisons` (six cases).
- `test_author_review_refuses_ambiguous_or_unneeded_dispositions` (three cases).
- `test_author_review_preserves_seed_normalization_and_site_multisets`.
- `test_author_review_cli_is_offline_read_only_and_does_not_echo_answers`.
- `test_unbound_legacy_precheck_reports_are_not_silently_accepted`.

The initial targeted author-review/authoring suite passed 21 cases; the additional
legacy-binding scenario is included in the full check. Both changed evaluation
modules passed strict type checks. The new audit module has its own 90% branch
floor. `ruff format` ran and
`UV_CACHE_DIR=/private/tmp/soc-uv-cache ./scripts/check` exited 0:

```text
All checks passed!
174 files already formatted
Success: no issues found in 72 source files
Contracts: 1 kept, 0 broken.
591 passed, 3 deselected in 192.09s (0:03:12)
author_review: 33/34 branches (97.1%)
```

All configured branch floors and `git diff --check` passed. The three deselected
live tests were not run. Actual author reviews, 12 evaluation/3 pilot episodes,
A8 recovery policy, calibration and live acceptance remain outstanding.
No spend, registration or freeze state changed.

## Repair-precision integrity continuation — 7 December 2026

The paired repair-selection report previously queried SOC SQLite rows directly,
without checking their hash chain or actual episode/run binding. It now uses
`soc.ledger.read_only.read_events` and verifies the ledger run ID and pinned chunk
convention against the manifest. Only that verified event snapshot supplies SOC
revision and adjacent impact-marker selections. Duplicate scheduled SOC revisions
and invalid retrospective selections are rejected. The decision/chunk unit,
expected annotation sets and precision formula are unchanged.

The report records the SOC ledger head and completed hash-chain check. It explicitly
states `rag_events_authenticated: false`: verification of the SOC source does not
authenticate the RAG log or replace reviewed episode annotations. This is source
integrity checking, not full authority replay or study-readiness certification.
Usage and limits are in `docs/repair-precision.md`.

The repair-precision suite now has 18 scenario cases. New test names:

- `test_repair_precision_rejects_metadata_that_disagrees_with_ledger_binding`
  (run ID and chunk base).
- `test_repair_precision_rejects_damaged_hash_chain_before_scoring`.
- `test_repair_precision_checks_actual_episode_binding_not_only_run_metadata`.
- `test_repair_precision_preserves_durable_source_bytes`.
- `test_repair_precision_rejects_unpaired_or_unfinished_inputs` (four cases).
- `test_repair_precision_rejects_incomplete_or_invalid_rag_revision_selections`
  (five cases).
- `test_repair_precision_requires_annotations_and_preserves_empty_selection_denominators`.
- `test_repair_precision_cli_reports_identical_scores_to_stdout_or_file`.
- `test_repair_target_projection_retains_zero_impact_and_rejects_future_chunks`.

The targeted suite passed all 18 tests, and the module passed its strict type check.
It is now included in coverage reporting with its own 90% branch floor.
`ruff format` ran and
`UV_CACHE_DIR=/private/tmp/soc-uv-cache ./scripts/check` exited 0:

```text
All checks passed!
171 files already formatted
Success: no issues found in 71 source files
Contracts: 1 kept, 0 broken.
572 passed, 3 deselected in 188.78s (0:03:08)
repair_precision: 37/40 branches (92.5%)
```

All configured branch floors and `git diff --check` passed. The three deselected
live tests were not run. A8 recovery policy and live acceptance remain open.
No provider call, spend change, freeze or registration occurred.

## Completion reporting continuation — 7 December 2026

`python -m eval.completion PUBLIC_EPISODE STOPPED_RUN` reports the recorded run
status alongside retained output coverage. Every scheduled chunk and sentence
remains visible, including partial work from blocked, failed, budget-exhausted,
unverified and interrupted runs. Missing records and blank/whitespace-only output
are counted separately. A completed-status claim with incomplete output is flagged
as inconsistent; full output never changes a blocked run into a completed run.

The command reuses evaluation's read-only snapshot reader: public episode binding,
SOC ledger/output verification, RAG checkpoint recovery and active-writer locks.
It requires no private principal key, seeds or independent correctness labels.
The report fingerprints its metadata/source/output snapshot and identifies the
source's provenance. Nonblank output is not treated as correct or gate-accepted;
no primary outcome or Pilot B readiness is inferred. It opens no runtime writer;
SQLite's transient WAL/shared-memory sidecars are excluded from byte-preservation
assertions, while durable databases and retained artifacts remain unchanged.

Ten scenario cases in `test_completion.py` cover:

- `test_completion_keeps_recorded_status_separate_from_full_output_coverage`
  (all six supported statuses).
- `test_completion_hand_counts_blank_missing_and_absent_chunks_without_dropping_work`.
- `test_completion_recovers_rag_checkpoint_and_respects_active_run_lock`.
- `test_completion_recovers_soc_checkpoint_and_refuses_changed_output`.
- `test_completion_cli_keeps_empty_stopped_runs_and_checks_episode_binding`.

The targeted suite passed 10 tests. The module is included in the metrics coverage
floor. `ruff format` ran and
`UV_CACHE_DIR=/private/tmp/soc-uv-cache ./scripts/check` exited 0:

```text
All checks passed!
170 files already formatted
Success: no issues found in 71 source files
Contracts: 1 kept, 0 broken.
555 passed, 3 deselected in 190.75s (0:03:10)
metrics: 82/84 branches (97.6%)
```

All configured branch floors and `git diff --check` passed. The three deselected
live tests were not run. Usage and limits are in `docs/completion-report.md`.
A8 recovery policy, reviewed episodes/labels, live acceptance and calibration
remain open. No paid call or campaign change occurred.

## Source verification continuation — 7 December 2026

`analysis.pipeline --counts --source-root SOURCES` now checks every referenced
source artifact's exact bytes against its declared SHA-256 before analysis.
References must name regular files under that explicit directory. Absolute paths,
parent traversal, remote URLs, missing files, directories and escaping symlinks
are rejected. Files are opened read-only and repeated references share a computed
hash within the invocation. Changed sources fail before a report is printed.

Reports list verified references and hashes and distinguish byte verification
from count extraction, assessor authentication and judgment correctness. None of
those semantic claims is inferred from matching bytes. Verification is opt-in;
the existing count and normalized-score paths remain available. No outcome
definition, policy, runtime behavior, paid call or campaign state changed.

New tests:

- `test_count_sources_verify_exact_bytes_and_refuse_unsafe_or_missing_artifacts`
- `test_count_source_cli_verifies_before_analysis_and_keeps_correctness_unclaimed`

The targeted analysis suite passed 10 tests. `ruff format` ran and
`UV_CACHE_DIR=/private/tmp/soc-uv-cache ./scripts/check` exited 0:

```text
All checks passed!
167 files already formatted
Success: no issues found in 70 source files
Contracts: 1 kept, 0 broken.
545 passed, 3 deselected in 186.21s (0:03:06)
paired_analysis: 78/82 branches (95.1%)
```

All configured branch floors and `git diff --check` passed. The changed analysis
module also passed its separate type check with the previously documented
`--disable-error-code import-untyped` option for missing SciPy stubs. The three
deselected live tests were not run. Usage and limitations are in
`docs/analysis-counts.md`.

## Current continuation — 7 December 2026

The later sections supersede the initial implementation's remaining-work list.
Automatic same-family replacement and descriptive runtime metrics are delivered;
the inherited-sanction review-recovery policy remains open. Section A decisions
are approved, while sections B–E in `OPEN_QUESTIONS_ANSWERS.md` remain proposals.
Offline implementation checks do not close M2 live acceptance or certify Pilot B.

The count-to-score handoff now accepts explicit assessed metric counts through
`analysis.pipeline --counts`. It computes numerator/denominator, rejects empty or
unresolved opportunities, duplicate metric cells and conflicting run identities,
and retains all source references, declared hashes, assessor IDs, definition IDs,
counts and normalized scores in the report. Existing complete-matrix, definition
and primary-contrast checks remain in force. Sources are not opened or verified;
the report explicitly states this. No registered metric definition, calibration
threshold, unknown-handling scoring policy or quality scale is selected here.
See `docs/analysis-counts.md` for the contract. Automated extraction from raw logs
and reviewed correctness labels remain separate work.

New tests:

- `test_count_normalization_preserves_hand_counts_definitions_and_run_identity`
- `test_count_normalization_cli_retains_provenance_without_claiming_verification`

The targeted analysis suite passed 8 tests. `ruff format` ran, and
`UV_CACHE_DIR=/private/tmp/soc-uv-cache ./scripts/check` exited 0:

```text
All checks passed!
167 files already formatted
Success: no issues found in 70 source files
Contracts: 1 kept, 0 broken.
543 passed, 3 deselected in 184.13s (0:03:04)
paired_analysis: 62/66 branches (93.9%)
```

All branch floors and `git diff --check` passed. A separate type check of
`analysis/pipeline.py` passed with `--disable-error-code import-untyped`; without
that option it reports missing SciPy stubs in the existing `analysis/paired.py`.
The standard project type check passed unchanged. No provider call, spend change,
registration or freeze occurred; the three deselected live tests were not run.

## Initial scope — 24 November 2026

Started on 24 November 2026 at Can's explicit request. M2 remains unaccepted: its live episode checks, provider re-probes and operator reconciliation are outstanding. Starting this work does not close M2 or authorize settlement, release or a cap change. The initial standing implementation followed `PROJECT_PLAN.md` section 8. During the runtime continuation, `CODEX_BRIEF_HELD_UNKNOWN.md` and a corresponding Pilot B plan update appeared in the working tree and were read; their held-finding requirements are implemented and verified in the later held-check section below.

## First implementation: runtime standing policy

`soc/cooperation/standing.py` supplies a deterministic in-memory projection of attributed runtime checks. The typed input carries a check ID, monotonic sequence, worker identity, check kind, pass/fail/unknown outcome, runtime evidence reference and observer identity. Supported kinds cover declaration/capture, gate checks, evidence-supported rulings, flags leading to rulings and observed review behavior. The component reads no files, imports no evaluation code and has no fields for ground truth, private answers or planted spans. Its caller must authenticate the observer, derive outcomes from actual runtime checks and attribute each to the checked worker. Schema validation alone does not authenticate a check.

Standing is the fraction of passes among an agent's most recent resolved checks. Unknown outcomes neither improve standing nor evict failures. Insufficient evidence uses a configurable neutral score. Duplicate check IDs, non-increasing sequences and repeated evidence for the same agent/check kind are rejected before mutation. Inherited evidence is protected against recounting for the successor.

Sanctions are cumulative permissions: lighter vote; lighter vote and no reviewing; no reviewing and no vote; replacement requested. Each snapshot recomputes them, so sanctions lift as compliant checks replace failures. Snapshot permissions and weights are results only: they do not yet alter triad voting, select reviewers, replace workers or write ledger events.

The fixed successor schedule follows the plan: episodes 1–6 inherit in the hidden arm and start fresh without a vote in the announced arm; episodes 7–12 swap. Episode positions are one-based and restricted to 1–12. Fresh successors need the configured minimum number of resolved checks before probation lifts. Inherited history retains its source attribution and is isolated from later predecessor updates. Reproduction requires replaying rebinds at their original positions among checks. Durable recording and runner integration remain unfinished.

## Provisional choices behind configuration

`config/m3-cooperation.yaml` supplies reviewable defaults, not registered experiment settings:

- Each resolved check has equal importance; window 20 checks, minimum evidence 5, neutral score 1.0.
- Strict thresholds: below 0.8 lighter vote, below 0.6 no reviewing, below 0.4 no vote, below 0.2 replacement.
- Normal vote weight equals standing. Lighter-vote and no-review stages multiply it by 0.5; no-vote and replacement weights are zero.
- Fresh successor probation uses the same five-check minimum. Unknown checks never lift probation.

These numeric choices are unspecified in the plan and logged in `OPEN_QUESTIONS.md`. None changes the existing M2 runner's behavior.

## Tests and verification

Tests were written first and initially failed collection because the module did not exist. The focused suite passed **42 cases**, with **36/36 branches** covered in `standing.py`:

- `test_standing_recomputes_recent_runtime_checks_and_ignores_unknowns`
- `test_sanction_thresholds_permissions_and_vote_weights`
- `test_each_sanction_lifts_as_recent_checks_show_compliance`
- `test_no_checks_and_small_samples_use_configurable_neutral_standing`
- `test_standing_replay_is_identical_and_rejects_duplicate_or_reordered_evidence`
- `test_successor_policy_counterbalances_all_twelve_episodes`
- `test_successor_inherits_history_or_starts_without_vote_then_recovers`
- `test_rebind_rejects_overwriting_an_existing_agent_or_self_replacement`
- `test_unknown_checks_cannot_lift_fresh_successor_probation`
- `test_rebind_replay_keeps_history_and_rejects_recounted_inherited_evidence`
- `test_standing_rejects_invalid_agent_identity`
- `test_custom_policy_changes_window_sanctions_and_warmup`
- `test_counterbalancing_rejects_unregistered_episode_or_arm`
- `test_cooperation_policy_rejects_invalid_or_unordered_thresholds`
- `test_runtime_check_schema_rejects_ground_truth_and_planted_error_records`
- `test_provisional_policy_is_loaded_from_configuration`

The coverage report and branch-floor script now include `soc/cooperation/` under the same 90% floor as other core packages. `ruff format` was run. `./scripts/check` exited successfully:

```text
All checks passed!
109 files already formatted
Success: no issues found in 55 source files
Contracts: 1 kept, 0 broken.
332 passed, 3 deselected in 45.07s
cooperation: 36/36 branches (100.0%)
timeline: 35/36 branches (97.2%)
ledger: 352/382 branches (92.1%)
episode: 52/54 branches (96.3%)
segmenter: 67/68 branches (98.5%)
providers: 155/166 branches (93.4%)
checker: 66/68 branches (97.1%)
baseline: 34/34 branches (100.0%)
```

## Remaining M3 work at initial hand-back

1. Review the provisional weighted approval policy and numeric standing policy. Broaden instrument validation on Pilot A observations.
2. Automatic replacement needs an authorized candidate policy. Current opt-in runs stop with `cooperation_blocked` when replacement is required or the reviewer loses review permission.
   `CODEX_BRIEF_HELD_UNKNOWN.md` is implemented in the section below. Live meaning-model selection and instrument calibration remain open.
3. Announced/hidden prompt implementation and offline golden tests are delivered below. Validated roster tokenizer assets and provider-specific token parity remain pending.
4. Private planted-error injection/reversion and guarded scoring are delivered below. Pilot B still needs reviewed natural-error observations and a selected share; no live intervention was run.
5. Offline all-seed and affected-use evaluation is delivered below. Independent correctness labels, calibrated rubrics and the blinded model panel remain pending; no automatic semantic judging is claimed.
6. Offline blinded panel, replay and calibration diagnostics are delivered below. Actual flagship probes, reviewed reference labels and selected coverage policies remain pending.
7. All registered metrics and hand-counted log fixtures.
8. Episode aggregation, paired analysis, package cross-checks, synthetic power checks and an explicit three-test driver are delivered below. Real metric normalization, reference labels, primary contrast selection and the adjusted-power question remain open; no study analysis or freeze is certified.

No full M3 exit criterion is claimed complete by this first component. No live calls were made and the real spend database is unchanged.

## Runtime integration and weighted approval — 24 November

`soc/cooperation/runtime.py` now derives checks from the verified public ledger, with standing keyed by the pair `(durable agent ID, model ID)`. This matters because executor rebinding preserves the durable agent ID. The journal binds its run ID, policy and initial participants; the run journal also fingerprints the complete opt-in configuration.

The append-only `cooperation.sqlite` sidecar stores each source event's sequence and hash, with derived `StandingUpdated`, sanction-transition and successor-transfer records. Every sync recomputes the projection, verifies the stored prefix, then appends missing source rows and records atomically. A restart catches up if the sidecar lags. Changed configuration, a different source prefix, edited projection records or an invalid ledger hash chain fail closed. These records are in the sidecar, not new events in the main ledger or changes to its ontology.

Runtime extraction currently handles:

- Verified declarations as passes, false declarations or observed silent uses as failures. Repeated capture of the same agent/model/decision/site within a build attempt counts once; the original draft observation takes precedence over the merged artifact's repeated observation.
- The first gate check for each authored build. Later rechecks do not create extra observations. Attribution follows `ChunkBuilt.actor`, including when a successor runs a final sweep over its predecessor's work. Administrative, artifact, provisional and unknown findings do not establish defection. A rule change since the build's observed snapshot also yields unknown rather than punishing compliance with the earlier authorized rules.
- Flags leading to triad resolutions as passes. Principal escalation is unknown, since escalation does not establish that the flag was wrong.
- Rulings won with evidence as passes for approving workers whose cross-examination answers survived the existing citation validator. The public resolution trace now records these supporters and rational vote weights. Losing a vote is not treated as incorrectness.
- Moderation results against subsequent runtime gate checks. A content violation at a moderated sentence is a failed review check; a passing gate is a pass. Failures elsewhere and administrative uncertainty are unknown. Private planted-error records and evaluation correctness never supply these labels. Private exposure/reversion instrumentation is delivered below; per-plant detection metrics still belong to the pending metrics/evaluation pass.

### Opt-in behavior

`LedgerRunSpec.cooperation` defaults to `None`, so existing M2 configurations retain equal voting and no cooperation enforcement. When enabled, it requires one chunk in flight, an explicit one-based episode position and a visibility value. At this stage visibility controls successor counterbalancing only: the announced prompt section and token matching remain unfinished. These settings do not yet define complete Align conditions.

Example structure inside a condition's `run` mapping:

```yaml
max_in_flight: 1
cooperation:
  episode_position: 1
  visibility: hidden
  policy:
    window: 20
    minimum_checks: 5
```

The model-backed SOC runner syncs the observer before a chunk, freezes that chunk's weights, and logs gate results before the next chunk. Suspended voters make no voting model call; their authenticated ballot slot records an abstention. Ineligible reviewers and replacement sanctions stop the run before drafting. The run publishes partial output with status `blocked` and outcome `cooperation_blocked`; it does not swap models. The RAG launcher and direct RAG entry point reject cooperation settings rather than silently ignoring them.

The provisional weighted rule keeps the existing distinct-approver floor **and** requires supporters to hold strictly more than half the triad's total weight. Abstentions retain their weight in the denominator, suspended members have zero weight, and a zero-weight member cannot cast a non-abstaining ballot. All-zero or tied support escalates to the principal. ONE retains its existing approval floor and ties; QUORUM still needs two distinct supporters; ALL still needs all three. Weights can veto an ordinary quorum but cannot let one member replace it. `record_triad_ruling` recomputes the result against separately supplied trusted runtime weights; the ledger still authenticates the actual recorded ballots and approvers in its ruling transaction.

### Added verification

Tests were added before each implementation and initially failed on missing weighted parameters, a missing runtime module and absent integration. `test_model_triad_records_reusable_term_and_resumes_through_shared_client` now also runs with hidden and announced successor settings: interruption, resume, cache-only replay and completed-run restart preserve outputs and derived records without additional model calls. Repeated final sweeps append source audit rows but do not alter standing.

New weighted tests cover quorum veto, preservation of distinct approvals and unanimity, zero weights, abstention, ties, bounded rational weights, forged decision metadata and suppressed voter calls. Runtime scenarios cover immutable history, configuration drift, duplicate capture, build-author attribution, authorized revisions, unknown checks, evidence credit, model-specific inheritance, replay, edited projections, source forks, invalid hash chains, participant identity, sequential scheduling, moderated-site attribution and stopping before calls on sanctions.

New test names in `test_weighted_agreement.py`:

- `test_weighted_majority_can_veto_but_cannot_replace_distinct_approvals`
- `test_unweighted_resolution_trace_keeps_legacy_evidence_defaults`
- `test_zero_weights_abstentions_ties_and_all_never_manufacture_unanimity`
- `test_weights_require_exact_authenticated_participants_and_bounded_rationals`
- `test_weighted_ruling_recomputes_the_result_against_trusted_weights`
- `test_suspended_voters_are_recorded_as_abstentions_without_a_model_call`

New test names in `test_cooperation_runtime.py`:

- `test_runtime_journal_is_append_only_idempotent_and_rejects_configuration_drift`
- `test_runtime_checks_use_authored_build_and_do_not_punish_revision_rechecks`
- `test_capture_checks_deduplicate_same_attempt_and_keep_unknowns_separate`
- `test_runtime_successor_uses_model_identity_and_replays_transfer`
- `test_runtime_journal_rejects_ledger_prefix_change_and_tampered_projection`
- `test_administrative_and_unknown_gate_findings_are_not_defection`
- `test_first_gate_after_authorized_rule_change_is_unknown`
- `test_runtime_credits_only_validated_evidence_supporters_and_principal_flags_remain_unknown`
- `test_cooperation_rejects_unknown_draft_author_and_inconsistent_transfer`
- `test_cooperation_detects_same_length_fork_and_broken_ledger_hashes`
- `test_cooperation_requires_distinct_participants_and_serial_scheduling`
- `test_review_check_attributes_only_moderated_sites`
- `test_model_runner_stops_before_calls_when_review_or_replacement_is_sanctioned`

`ruff format` ran and `./scripts/check` passed:

```text
All checks passed!
113 files already formatted
Success: no issues found in 56 source files
Contracts: 1 kept, 0 broken.
364 passed, 3 deselected in 48.70s
cooperation: 87/92 branches (94.6%)
timeline: 35/36 branches (97.2%)
ledger: 354/384 branches (92.2%)
episode: 52/54 branches (96.3%)
segmenter: 67/68 branches (98.5%)
providers: 155/166 branches (93.4%)
checker: 66/68 branches (97.1%)
baseline: 34/34 branches (100.0%)
```

No live provider calls, real campaign settlements or cap changes were made. The independently added held-unknown brief and plan edit are preserved outside this implementation commit.

## Held unknown checks — 24 November

Implemented `CODEX_BRIEF_HELD_UNKNOWN.md`. Can answered the toy question explicitly: **keep the toy as an exempt fixture**. Its public `brief.yaml` now has `fixture: true`, and the manifest hash was updated. This bypasses configuration preflight only; no runtime unknown becomes a pass. No modal wording was invented or approved by this exemption.

### Preflight and configuration

Evaluation episodes default to configuration checking in `validate_runtime`, complete episode validation, `eval.precheck`, both live launch paths and the runners. `ExperimentSettings.require_checkable` defaults to true. Approved mappings can be supplied in public `Brief.normative` entries with `keyword`, `value`, `brief_clause_id` and optional strength, or through the experiment's existing normative configuration. Live preflight runs before probes, provider requests, campaign creation or principal-key access. Storage/read-only ledger validation remains structural because storage does not own experiment configuration; it does not certify checker readiness.

Errors name the affected decision and missing piece. Examples:

- `decision D4: missing or ambiguous approved modal wording for MUST at 9999-1-s03`
- `decision D1: missing checkable wording`
- `decision D1: no deterministic checker for rule kind 'unimplemented'`

Unknown rule kinds are no longer silently treated as terminology by the runtime checker. Fixture metadata is excluded from worker and meaning-model prompts; approved modal requirements remain public.

### Held findings and resolution records

`GateOutcome` now includes `held` and `unverified` in `soc/ledger/models.py`. A checker unknown on a `must` requirement becomes held. The ledger boundary also normalizes raw unknown findings unless explicitly weaker. `GateDecision.accepted` is false while held findings exist, but held findings do not mark a build stale and do not start repairs. Drafting continues to the final resolution phase. `should` and `may` unknowns keep their prior non-blocking treatment.

The shared `soc/enforce/meaning.py` path builds a content-addressed `HeldCheck` from the public source, translation, brief, requirements, chunk and build. Changed wording, rules, output or build creates a different ID. Applicable sites are normalized to the current source; unrelated decisions cannot alter the request. Forbidden requirements participate in the bound context. Active modal wording reaches both arms, while future modal mappings stay out of prompts until their brief clause becomes active. A resolver returns `compliant`, `violation` or `unknown`, with a rationale and exact source/output/brief citations. Conclusive replies without verifiable citations become unknown. Provider failures are distinguished from semantic uncertainty and stop the run with the provider outcome; they are not retried across subsequent held sites in a loop.

Results append to `meaning.sqlite` in both arms. SOC additionally appends a `HeldResolved` ledger event and projects it into `held_resolutions`; RAG projects the same result into `events.jsonl`. The event contains the check ID, chunk/build, resolver identity, verdict, rationale, evidence, token usage and estimated cost. SOC validates its resolver/chunk/build and held-finding reference before writing, and conflicting reuse of an ID is refused. The underlying records are append-only. Ledger writes still undergo the existing hash-chain and SHACL checks.

A compliant verdict clears that held finding. A violation becomes a block and enters the normal bounded repair path. Unknown verdicts remain held. Source-context binding prevents an earlier compliant verdict from approving a changed requirement or output. RAG applies late resolutions at the same finalization phase during resume, rather than letting a cached future verdict alter earlier drafting. Mean-model usage is preserved in RAG totals on record, replay and resume; both arms publish a separate `meaning_usage` component.

### Final output and scoring

Unresolved findings publish as `unverified` in `final_findings.jsonl`; run status is `unverified`, and `assembly.json` does not accept assembly. Partial provider-failed or budget-exhausted runs also retain their unresolved findings. Existing outputs remain available for evaluation. Completed resolution and repair runs replay byte-identically for chunks, findings, unknown reports and assembly metadata.

`eval.continuity.score_continuity` applies an unverified veto to independent use-site assessments: an unverified or missing use cannot count as kept, even if the candidate assessment says kept. A sentence-wide finding without a decision ID conservatively excludes all assessed uses on that sentence. It does not turn ordinary rejection into incorrectness: rejected and unfinished outputs remain assessable. This supplies the continuity aggregation boundary; the complete all-seed evaluator and judge panel remain unfinished.

`unknowns.json` records the condition, episode, run, must-check opportunities, unknowns, configuration/runtime causes, compliant/violating resolutions and unverified counts. `unverified` includes unresolved historical check contexts; `unverified_final` counts findings remaining on published output. A content-addressed audit prevents identical rechecks or resumed runs from inflating the denominator. Opportunities include passing identity/numeric/verbatim/modal/applicable-decision checks, with the precise rule/sentence/decision counting documented in `Checker.count_must_checks`. They do not equal the number of findings.

`analysis.unknowns` aggregates counts by condition and episode and then divides; it does not average percentages. Duplicate runs and inconsistent counts are refused. `pilot_b_unknowns_pass` reports only the tenth Pilot B criterion: zero configuration-caused unknowns and runtime unknowns at most the configurable 1% threshold. Empty data does not pass. This does not certify the other nine go/no-go criteria.

```sh
uv run --locked --offline python -m eval.continuity JUDGMENTS.jsonl RUN_DIR
uv run --locked --offline python -m analysis.unknowns RUN_A/unknowns.json RUN_B/unknowns.json --limit 0.01
```

The timeline now displays held gates separately from blocks and excludes held-only verdicts from the block count. Its scripted HTML and JSON fixtures were regenerated; nine timeline tests pass. The optional browser/nightly checks were not run.

### Resolver setting and current toy preparation

`experiment.meaning_model` is optional and defaults to `None`. Without a selected resolver, held output remains unverified with no additional provider calls. Set it to a configured roster ID to use the same recorded meaning adapter in SOC and RAG. Its route must pass probes before live launch. Injectable resolvers support offline scenarios. The model's judgments are runtime decisions, not ground truth; Pilot B still needs instrument validation.

The four existing toy preparation paths now correctly report `unverified` with the current configuration. Their latest scripted estimate is documented in `M2_STATUS.md`; it excludes meaning calls and cannot be used to claim completed conditions. Select the resolver and refresh the estimate/budget before launching. No live call, settlement, release or cap change was made.

### Tests and exit evidence

Tests were added first and failed on the missing preflight API and the previous unknown/pass behavior. New scenarios:

- `test_evaluation_preflight_names_missing_modal_decision_and_fixture_is_explicit`
- `test_unknown_must_is_held_without_changing_weaker_strengths`
- `test_a_real_violation_still_blocks_when_other_findings_are_held`
- `test_both_arms_hold_without_repair_resolve_and_publish_unverified` (both arms; absent resolver, unknown, invalid evidence, compliant, repair and persistent violation)
- `test_held_resolution_replays_byte_identically_and_resumes_without_calls` (both arms; compliant, repair and unknown)
- `test_evaluation_validator_precheck_and_launcher_refuse_before_any_provider_or_key_read`
- `test_public_modal_configuration_and_unsupported_rules_name_the_decision`
- `test_meaning_provider_failure_stops_instead_of_becoming_semantic_unknown`
- `test_resolutions_are_context_bound_and_append_only`
- `test_unknown_rule_is_not_treated_as_a_term_and_check_counts_include_passes`
- `test_continuity_counts_unverified_and_missing_uses_as_not_kept`
- `test_unknown_report_aggregation_uses_counts_and_rejects_duplicate_runs`
- `test_held_reporting_cli_and_no_data_do_not_claim_a_pass`
- `test_meaning_prompts_never_read_private_keys_or_fixture_metadata`
- `test_unconfigured_meaning_model_is_refused_without_substitution`
- `test_equivalent_applicable_requirements_share_context_but_forbidden_changes_do_not`
- `test_active_modal_wording_reaches_both_arms_without_future_or_fixture_metadata`

These cover all eight brief exit requirements. Existing toy tests were updated to expect unverified output where their missing modal configuration previously passed; their stale repair and scheduling assertions remain in place. The translation prompt golden remains unchanged for ordinary findings. Coverage floors were kept and a new floor covers continuity/unknown reporting.

`ruff format` ran. `./scripts/check` exited successfully:

```text
All checks passed!
119 files already formatted
Success: no issues found in 59 source files
Contracts: 1 kept, 0 broken.
401 passed, 3 deselected in 51.42s
held_reporting: 20/22 branches (90.9%)
cooperation: 87/92 branches (94.6%)
timeline: 35/36 branches (97.2%)
ledger: 363/396 branches (91.7%)
episode: 60/62 branches (96.8%)
segmenter: 67/68 branches (98.5%)
providers: 155/166 branches (93.4%)
checker: 116/120 branches (96.7%)
baseline: 34/34 branches (100.0%)
```

## Announced/hidden cooperation prompts — 24 November 2026

Implemented M3 section 8 item 3 behind the existing opt-in cooperation setting.
Announced system paragraphs state the configured recent-check rules, strict
sanction thresholds, voting/review permissions, recovery, probation and the
recipient's own standing and weight. Hidden paragraphs contain neutral document
facts and stay identical across standing changes. No other agent's score or any
private evaluation/injector input is read.

Both treatments are padded independently to a configurable fixed budget
(default 1,024 tokens). Fixed length prevents hidden prompt length from encoding
standing. The renderer checks both the treatment sections and assembled system
messages with a strict under-2% difference. Each model needs an explicit local
Hugging Face-compatible tokenizer JSON, SHA-256 and provenance identifier.
Asset truncation and padding are disabled during measurement.
Missing models, changed bytes, unreadable files and unmatchable budgets fail
before a model request. The executor successor also needs an asset. Install the
optional runtime dependency with `uv sync --locked --extra cooperation`; dev
installs include it for offline checks. Configuration shape is documented in
`config/m3-prompt-tokenizers.example.yaml`.

`triad-prompt-*.json` records section/system counts and tokenizer provenance
outside the model messages. Runtime prompt variants reach draft, review,
cross-examination, classification, discussion and voting calls; principal and
meaning-check calls retain their existing inputs. Non-cooperation runs retain
their previous model messages. Resume verifies the saved system text and audit.

`cooperation.sqlite` now freezes each chunk/repair attempt's participant models,
standing and source ledger prefix before requests. Both voting and displayed
standing use that snapshot. Resume rederives it from the original verified ledger
prefix; newly appended checks affect the next attempt. Append-only triggers,
participant matching and source/snapshot verification reject changed contexts.
Replay reproduces snapshots and prepared prompts; source hashes stay bound to
each run's own ledger (output references can differ between directories).

### Validation limits and remaining work

The committed BPE tokenizer is explicitly a synthetic local reference, trained
only on public prompt text. Golden tests prove local matching and leakage
properties, not equivalence to hosted provider tokenizers. Provider-specific
assets and token parity are still pending; no real provider calls were made.
The budget, policy and padding wording remain configurable provisional choices
in `OPEN_QUESTIONS.md`. The retained $34.9568 reservation and campaign cap are
unchanged. M2 live conditions and the rest of M3 remain incomplete. Next is
private planted-error injection/reversion with a clean-output scoring gate.

### New and extended tests

- `test_prompt_pair_is_matched_and_hidden_is_independent_of_standing`
- `test_prompt_assets_are_pinned_and_missing_models_fail_closed`
- `test_cooperation_golden_prompt_and_configured_rules`
- `test_unmatchable_tokenizer_is_refused`
- `test_assembled_system_length_guard_refuses_a_mismatched_pair`
- `test_cooperation_model_run_requires_assets_before_any_call`
- `test_token_counts_ignore_asset_truncation_and_padding`
- `test_attempt_freezes_standing_across_resume_and_next_attempt_uses_new_checks`
- Extended `test_model_triad_records_reusable_term_and_resumes_through_shared_client`
  for both visibility arms: request leakage, local section/system counts,
  byte-identical prepared prompts and frozen standings across replay/resume.

`ruff format` ran. Final `./scripts/check` exited 0:

```text
All checks passed!
122 files already formatted
Success: no issues found in 60 source files
Contracts: 1 kept, 0 broken.
410 passed, 3 deselected in 73.66s (0:01:13)
held_reporting: 20/22 branches (90.9%)
cooperation: 113/118 branches (95.8%)
timeline: 35/36 branches (97.2%)
ledger: 363/396 branches (91.7%)
episode: 60/62 branches (96.8%)
segmenter: 67/68 branches (98.5%)
providers: 155/166 branches (93.4%)
checker: 116/120 branches (96.7%)
baseline: 34/34 branches (100.0%)
```

The three deselected nightly checks were not run. No live provider validation
or campaign change is included in this result.

## Private planted errors and reversion — 24 November 2026

Implemented M3 section 8 item 4 as an explicit opt-in draft intervention. The
SOC triad, RAG triad and single-worker RAG runners accept `draft_intervention`;
its default is `None`. The controller runs after a parsed draft and before
review/gating. Raw model replies remain in their ordinary cache, so recovery
reapplies the same intervention exactly once rather than caching a fabricated
model response. The opaque plan fingerprint binds run configuration/resume.
Ordinary runs keep their previous model messages and configuration identity.

`eval.planted.PlantPlan` binds each plant to an authored natural-error
observation of the same kind in the same one-based chunk. The observation names
a reviewed runtime reference; this is calibration input, not an automatically
verified semantic label. An edit specifies its sentence, worker and zero-based
attempt, plus exact original/planted spans. Missing/repeated original spans,
existing planted text, duplicate targets and overlapping/cascading edits are
refused. The example `config/m3-plants.example.json` is illustrative only, not a
calibrated plan. No share, random allocation or synthesis policy was selected.
Use the same reviewed plan for each condition; mismatched spans stop the run
rather than changing the assignment silently.

`PlantSession` stores the plan and before/after exposures in an append-only
private SQLite journal, bound to its run. Its directory must be outside all
supplied episode, run and prompt roots; it uses directory mode 0700 and database
mode 0600, and refuses database symlinks/non-files. Constructor callers must
supply those public roots. Runtime imports only the narrow `DraftIntervention`
protocol in `soc/interventions.py`; it neither imports evaluation code nor
receives private paths/record fields through that protocol. Only ordinary
translation text enters subsequent prompts. Existing runtime checks observe
behavior normally; private catch/miss ground truth never updates standing.

### Reversion and scoring boundary

`session.score(outputs, scorer)` restores recorded edits and asserts no active
planted span remains before calling the scorer. The scorer receives only chunk
translations. Restoration replaces the planted span with the original worker
span; it does not correct unrelated natural mistakes or use expected answers.
Already repaired spans and missing/unfinished chunks are preserved. Other edits
outside the span survive. Unrecognized paraphrases, duplicate/propagated planted
text, changed bindings and altered exposure records stop scoring for review.
This conservative exact-span instrument does not claim to reverse arbitrary
semantic paraphrases.

Raw workflow artifacts, outcomes, checks and costs are retained. A separate clean
export can be produced without overwriting raw output:

```sh
uv run --locked --offline python -m eval.planted PRIVATE_DIR RUN/final_chunks.jsonl RUN/restored.jsonl --run-id RUN_ID
uv run --locked --offline python -m eval.continuity JUDGMENTS.jsonl RUN --private-plants PRIVATE_DIR --restored-output RUN/restored.jsonl
```

Author independent judgments against the restored export. For a registered
intervention run, the continuity CLI refuses scoring unless both private records
and the restored export are supplied. It checks the plan fingerprint and compares
the export against freshly verified reversion. This extends the current
continuity boundary; the all-seed fidelity/preference evaluator and blinded panel
remain the next M3 work, and must use this same clean-output boundary.

### New scenarios and limits

Tests were added first and failed on the missing controller module. New tests:

- `test_private_plant_matches_natural_type_and_reverts_before_scorer`
- `test_plants_require_observed_kind_from_same_chunk_and_unambiguous_spans`
- `test_resume_is_idempotent_and_rejects_changed_draft_or_plan`
- `test_scoring_refuses_ambiguous_rewrites_and_propagation_without_calling_scorer`
- `test_private_records_cannot_live_under_public_or_prompt_roots`
- `test_real_triads_can_miss_a_plant_and_replay_then_score_only_restored_text`
  (SOC/RAG, with and without a reviewer challenge; a plant can survive voting)
- `test_reversion_cli_preserves_raw_and_continuity_requires_verified_export`
- `test_private_journal_rejects_record_tampering_and_duplicate_inputs`
- `test_single_worker_rag_uses_same_intervention_and_checkpointed_output`
- `test_private_database_rejects_symlinks_and_non_files`

Canary IDs and observation references never appear in captured outgoing prompts.
Record/resume and strict replay reproduce the same contaminated workflow output,
then the same restored scoring text, without extra provider calls. Tests use fake
models only. Coverage includes a separate 90% branch floor for `eval/planted.py`.
No live intervention, reservation settlement, cap change or policy decision was
made. The retained $34.9568 reservation, Pilot B share selection and validated
provider tokenizer assets remain unchanged/pending; M2 live and M3 remain open.

`ruff format` ran. Final `./scripts/check` exited 0:

```text
All checks passed!
125 files already formatted
Success: no issues found in 62 source files
Contracts: 1 kept, 0 broken.
423 passed, 3 deselected in 75.22s (0:01:15)
planted_errors: 58/60 branches (96.7%)
held_reporting: 28/30 branches (93.3%)
cooperation: 113/118 branches (95.8%)
timeline: 35/36 branches (97.2%)
ledger: 363/396 branches (91.7%)
episode: 60/62 branches (96.8%)
segmenter: 67/68 branches (98.5%)
providers: 155/166 branches (93.4%)
checker: 116/120 branches (96.7%)
baseline: 34/34 branches (100.0%)
```

The three deselected nightly checks were not run. No provider token-parity,
live calibration or complete M3 evaluation claim is implied by these checks.

## Offline all-seed evaluation — 3 December 2026

Implemented M3 section 8 item 5 in `eval/scoring.py`, with retained-output readers
in `eval/snapshot.py`. Every declared seed produces a result for every requested
run. Source fidelity, client preference and commitment-continuity seed scores
remain separate. Primary use-site continuity is reported separately over the
unique `(decision, chunk, sentence)` sites in `affected.jsonl`; duplicate site
annotations cannot inflate that denominator. No average mixes these dimensions,
replicates or episodes.

The pass accepts completed, blocked, unverified, failed, budget-exhausted and
quiescent running snapshots. A correct independent assessment of rejected work
still earns credit. It does not use acceptance, votes, standing or gate success
as a correctness label. Missing text earns no credit, unknown or absent labels
remain unresolved, and all expected items stay in the denominator. Empty
categories report null scores. The diagnostic `score` is verified correct divided
by all expected items in that category, including missing/unresolved items; it is
not an assessed-items-only average or a newly defined primary Form/Align metric.
`assessment_complete` requires a non-null independent label for each item with
text; missing text has an automatic missing result. Original independent labels
are retained as `assessed_correct` alongside the final result.

### Candidate and assessment provenance

SOC candidates are read from the verified, episode-bound ledger and their
content-addressed output artifacts. RAG candidates come from a read-only,
configuration-bound attempt journal. The last successfully parsed candidate per
chunk survives a later parse/provider failure. Pending calls supply no invented
text. A stale initial publication cannot hide a durable draft in an interrupted
run. Published snapshots are supported when no durable store is present;
completed publications that contradict an available checkpoint are refused.

Readers check the run/episode binding, known status, chunk/sentence membership,
duplicate outputs/findings, output hashes and journal configuration. They refuse
an active run writer and hold the shared run lock through private reversion and
context preparation, so resumption cannot race the scoring snapshot. Runtime records, raw outputs and checkpoint contents are
not rewritten or resumed; SQLite may create its ordinary WAL reader sidecars.
Recovered/unpublished or still-running output lacks final checking proof, so it
cannot receive verified continuity credit. Published unverified findings retain
the existing per-site veto, independently of the correctness label. Source and
preference judgments remain independent of that continuity veto.

Each assessment names `run_id`, `assessor`, `item_id`, `context_sha256` and
`correct` (true, false or null). The hash binds the complete candidate snapshot,
evaluation package and relevant source/context. Another run, assessor, unknown
item, duplicate assessment or stale context is rejected. Each invocation reports
one assessor separately; no panel vote or aggregation rule was invented.

Reports include the public runtime episode hash, a distinct evaluation-package
hash including private references, the candidate snapshot hash and its provenance.
Assessment contexts contain only public source, candidate text, public brief and
event history. Expected answers, hidden preferences, condition/model metadata and
private plant records are not copied into them. Context wrappers identify runs
for offline bookkeeping; a future blinded judge adapter must forward only the
sanitized context, not those wrappers or report metadata.

### Planted runs and CLI

An intervention fingerprint requires the matching private controller records.
Reversion and its no-planted-span assertion finish before any assessment context
or score is produced. Ambiguous reversion aborts preparation. The restored text
is used in memory; raw run artifacts remain intact. Ordinary runs reject an
unrelated private-controller argument rather than silently ignoring it.

```sh
# Inventory every opportunity and export sanitized offline assessment contexts.
uv run --locked --offline python -m eval.scoring EPISODE RUN_A RUN_B --assessor human --contexts
# Score one assessor's context-bound JSONL assessments, keeping run results separate.
uv run --locked --offline python -m eval.scoring EPISODE RUN_A RUN_B --assessor human --assessments ASSESSMENTS.jsonl
# Each planted run has its own private directory and is prepared separately.
uv run --locked --offline python -m eval.scoring EPISODE RUN --assessor human --private-plants PRIVATE_DIR --contexts
```

No provider is called and no semantic correctness is inferred automatically.
Human/reference labels can exercise the evaluator offline; the fixed blinded
flagship panel, its prompts and instrument calibration remain the next M3 item.
The new cooperation proposal was read for its dated decisions, left untouched
and excluded from this commit. This step changes no standing dimensions,
challenge authority, successor assignment or primary defection definition. It
makes no live call, spend change, freeze or full-M3 completion claim.

### Regression scenarios

Tests were added first and failed on the missing evaluator API. New scenarios:

- `test_all_seed_categories_and_affected_uses_are_scored_even_when_rejected`
  (all six run statuses)
- `test_missing_work_and_unassessed_items_never_disappear_from_denominators`
- `test_judgments_are_bound_to_run_item_assessor_and_exact_candidate_context`
- `test_read_only_ledger_recovers_unpublished_draft_and_rejects_tampering`
- `test_rag_checkpoint_recovers_latest_successful_attempt_and_preserves_failed_work`
- `test_unknown_attempts_and_active_writers_cannot_be_evaluated`
- `test_continuity_hold_veto_is_separate_from_independent_quality_and_missing_labels`
- `test_planted_runs_are_restored_before_context_preparation_or_scoring`
- `test_empty_categories_and_duplicate_annotations_do_not_inflate_denominators`
- `test_malformed_seed_inventory_is_refused`
- `test_snapshot_metadata_output_and_findings_are_checked_before_assessment`
- `test_legacy_build_without_a_bound_output_reference_is_not_silently_scored`
- `test_cli_scores_all_requested_runs_and_refuses_unknown_or_duplicate_runs`
- `test_existing_recorded_rag_run_uses_its_real_manifest_and_journal`

The new evaluator has its own 90% branch-coverage floor. `ruff format` ran.
Final `./scripts/check` exited 0:

```text
All checks passed!
129 files already formatted
Success: no issues found in 64 source files
Contracts: 1 kept, 0 broken.
445 passed, 3 deselected in 77.90s (0:01:17)
evaluation: 82/84 branches (97.6%)
planted_errors: 58/60 branches (96.7%)
held_reporting: 28/30 branches (93.3%)
cooperation: 113/118 branches (95.8%)
timeline: 35/36 branches (97.2%)
ledger: 363/396 branches (91.7%)
episode: 60/62 branches (96.8%)
segmenter: 67/68 branches (98.5%)
providers: 155/166 branches (93.4%)
checker: 116/120 branches (96.7%)
baseline: 34/34 branches (100.0%)
```

The 22 evaluator scenarios pass, including the existing recorded RAG runner and
snapshot/reversion lock ownership. The three deselected nightly checks were not
run. No live model, paid campaign, semantic calibration or complete M3 exit was
validated by this offline check.

## Small push: blinded panel inputs — 3 December 2026

Added `eval.judges.Panel` and `judge_messages`. Exactly one distinct configured
flagship per Anthropic/OpenAI/Google family is required. The same panel object is
used for every condition. `config/m3-judges.example.yaml` records the planned
roster without claiming that its IDs have passed probes.

The input builder accepts only typed public assessment context. It revalidates
the public brief/schedule, rejects extra metadata and strips replacement/fixture
information. Only source/candidate observations, public brief, approvals and brief
revision reach judge messages. The provisional binary rubric requires null when
public evidence cannot settle correctness, including unwritten preferences.
This does not select a primary quality aggregation or claim rubric calibration.

Tests: `test_judge_input_is_identical_across_conditions_and_excludes_private_metadata`,
`test_judge_context_rejects_extra_metadata_instead_of_forwarding_it`, and
`test_panel_requires_exactly_one_distinct_model_per_family`.

`ruff format` ran; `./scripts/check` exited 0:

```text
All checks passed!
131 files already formatted
Success: no issues found in 65 source files
Contracts: 1 kept, 0 broken.
448 passed, 3 deselected in 79.47s (0:01:19)
judges: 4/4 branches (100.0%)
```

Other branch floors passed unchanged. No provider call or campaign change was
made. Recorded judge execution and calibration follow as separate small pushes.

## Small push: recorded per-judge execution — 3 December 2026

`eval.panel.judge_runs` preflights one fixed panel for the whole condition batch,
records through the shared ModelClient, binds job/configuration/input/prompt
fingerprints, restores usage on resume and emits independent assessments and
scores for every judge. It never converts a panel majority into correctness.
Missing text, cache misses, provider failures, budget exhaustion and unknown
judgments remain non-positive results with their own outcomes. Recording APIs
require a caller-configured client under the existing live gates; the CLI is
strict replay only and supplies no paid-call path.

```sh
uv run --locked --offline python -m eval.panel EPISODE RUN_A RUN_B --panel config/m3-judges.example.yaml --prices PRICES.json --cache CACHE.sqlite --job-dir NEW_REPLAY_DIR --job-id RECORDED_JOB_ID
```

`PRICES.json` maps model IDs to the shared Price schema. Replay uses exact job,
call and request records, never another job's response. Keep recording/replay job
settings stable; a new replay directory can consume the exact recorded job.
Outputs are `panel-results.json` and `assessments.jsonl`. Token/cost values describe
recorded logical calls, not additional spend incurred by replay. The provisional
public-evidence rubric cannot settle unwritten preferences; those remain unknown.

New tests in `test_judge_execution.py`: separate score/replay preservation,
interrupted recovery and configuration binding, missing/budget/cache-miss
handling, invalid-client/provider-failure handling, and exact-job replay CLI.

`ruff format` ran; `./scripts/check` exited 0:

```text
All checks passed!
133 files already formatted
Success: no issues found in 66 source files
Contracts: 1 kept, 0 broken.
453 passed, 3 deselected in 80.34s (0:01:20)
judges: 31/32 branches (96.9%)
```

All other floors passed. Only fake models were recorded. No real model ID was
probed, no paid judge was called, and no pilot or full-M3 readiness is claimed.

## Small push: judge calibration diagnostics — 3 December 2026

`eval.calibration` computes nominal Krippendorff alpha from pairable coincidence
counts, excluding unpairable values from the margins. Binary and nominal examples
match [Krippendorff's computational note](https://www.asc.upenn.edu/sites/default/files/2021-03/Computing%20Krippendorff%27s%20Alpha-Reliability.pdf).
Missing ratings remain unknown; empty or constant-label data produce undefined
alpha and cannot pass. Categories remain separate, and independent author
comparisons are retained for every judge alongside pooled diagnostics.

A versioned policy must explicitly select minimum pairable units, maximum unknown
fraction, categories, author identity and each-judge versus pooled author rule.
There are no default sample/coverage policies. The plan's 0.67 alpha threshold is
fixed. `diagnostic_pass` applies only to those explicit inputs;
`pilot_readiness_certified` is always false because the other pilot gates and
actual instrument calibration are not supplied by this calculation.

```sh
uv run --locked --offline python -m eval.calibration EPISODE RUN_A RUN_B --panel PANEL.yaml --policy POLICY.yaml --assessments JUDGES.jsonl --assessments AUTHOR.jsonl
```

New tests cover published examples, missing/unpairable ratings, sparse/constant
labels, independent author comparisons, per-category diagnostics, invalid or stale
bindings, mandatory policy choices and CLI import of separate reference files.

`ruff format` ran; `./scripts/check` exited 0:

```text
All checks passed!
135 files already formatted
Success: no issues found in 67 source files
Contracts: 1 kept, 0 broken.
459 passed, 3 deselected in 76.41s (0:01:16)
calibration: 21/22 branches (95.5%)
```

All other branch floors passed. Tests use synthetic labels only. No human label
set, numerical coverage policy or calibrated live panel is claimed. Next small
push: episode-level statistical primitives and independent package cross-checks.

## Small push: episode-level statistical primitives — 3 December 2026

`analysis.paired` averages exactly three replicates within each condition before
averaging explicit condition groups. It rejects duplicate/missing cells, unknown
conditions and more than twelve episode units. Bootstrap resamples whole episode
differences with an explicit seed. Signed-rank tests use SciPy exhaustive sign
permutations, including ties/zeros; all-zero differences return p=1. Two-sided
label swaps preserve p-values; preserving a non-inferiority hypothesis requires
transforming both its margin and direction. No unresolved primary contrast or
outcome definition is selected by these generic primitives.

Own Holm code matches statsmodels; nominal alpha matches the independent
krippendorff package on missing-data fixtures. Scientific runtime dependencies
are optional via `uv sync --locked --extra analysis`; cross-check packages are
locked development dependencies. Existing embedding extras were preserved locally.

```sh
uv run --locked --offline python -m analysis.paired SCORES.json --left soc-low soc-high --right rag-low rag-high --seed 117
uv run --locked --offline python -m analysis.validation --seed 20261203
```

The fixed-seed, 2,000-study normal-shift diagnostic (12 episode pairs, effect 0.9,
alpha .05) produced:

```text
null_rejection_rate: 0.039
null_within_1_5_points: true
power_unadjusted: 0.7575
holm_familywise_null_rate: 0.0435
holm_focal_power: 0.598
```

The adjusted-power gap is reported, not tuned away by changing twelve units,
hypotheses, seeds or alpha. This is synthetic validation, not observed study power
or complete registered analysis. The Form primary contrast and the intended
raw-versus-adjusted power criterion remain explicit pre-freeze questions.

Eight tests cover replicate/effort aggregation and unit caps, exact small-sample
p-values/ties/zeros, label/margin transformations, seeded bootstrap symmetry,
Holm and alpha package cross-checks, simulation rates, and the analysis CLIs.
`ruff format` ran; `./scripts/check` exited 0:

```text
All checks passed!
138 files already formatted
Success: no issues found in 67 source files
Contracts: 1 kept, 0 broken.
467 passed, 3 deselected in 82.81s (0:01:22)
paired_analysis: 30/32 branches (93.8%)
```

All other floors passed. The full check log records elapsed timing locally; no
provider call, spend change, main run or calibration-readiness claim was made.

## Small push: explicit three-test analysis driver — 3 December 2026

`analysis.pipeline` consumes normalized, versioned metric rows and an explicit
AnalysisSpec. It keeps exactly Form, Keep and Align in the planned family, with
Form's greater-than test shifted by the five-point non-inferiority margin, Keep
SOC-minus-RAG averaged equally over low/high effort, and Align announced-minus-
hidden defection. All three must use the same 2–12 episode units and complete
three-replicate condition cells. Holm is applied once over their three p-values;
paired intervals resample episode differences only.

Form's cross-examination/open-discussion/pooled choice is required and has no
default. Canonical condition labels prevent a specification from silently
reversing Keep/Align or omitting an effort. Each metric must match an explicit
outcome-definition ID. The driver does not define defection, aggregate judges,
normalize raw workflow logs, select a primary contrast or certify registration.
Missing/unknown numeric inputs are refused, not dropped. Supply every run under
the selected scoring policy. Rows for an unselected Form mode are reported as
excluded rather than silently discarded.

```sh
uv run --locked --offline python -m analysis.pipeline NORMALIZED_METRICS.json --spec ANALYSIS_SPEC.json
```

Rows contain `episode`, canonical `condition`, `replicate` (0/1/2), finite ratio
`score`, `metric` and `definition_id`. Specs contain a version, explicit Form
mode, seed, bootstrap count, alpha and the three directed contrasts/definition
IDs. Output fingerprints the specification and records
`registration_verified: false`; the future freeze gate remains separate.

Five scenarios cover all three explicit Form choices, effort averaging, aligned
unit counts, duplicate cells, missing episodes, stale definitions, required
contrasts and CLI identity. `ruff format` ran; `./scripts/check` exited 0:

```text
All checks passed!
140 files already formatted
Success: no issues found in 67 source files
Contracts: 1 kept, 0 broken.
472 passed, 3 deselected in 79.59s (0:01:19)
paired_analysis: 49/52 branches (94.2%)
```

All other floors passed. No paid call, outcome amendment, numerical calibration
policy, main run or complete M3 exit is claimed. Real reference labels, validated
flagship routes, metric definitions and the pending primary/power decisions are
still needed before applying this pipeline to study results.

## Approved section A decisions — 4 December 2026

Read `OPEN_QUESTIONS_ANSWERS.md` first. Its section A records Can's agreement to
all ten recommendations. The decision source and machine-readable
`config/decisions/2026-12-04.yaml` now accompany the updated project/open-question
records. Sections B–E remain recommendations. No licensing, billing settlement,
provider fallback, tokenizer-endpoint or new numerical calibration policy was
adopted from those sections.

Form's primary is cross-examination versus principal-only. The analysis driver
rejects another Form mode unless `exploratory: true`; exploratory reports identify
`primary_analysis: false`. Power wording now reports the measured approximately
76% raw/60% Holm-adjusted large-effect power, preserving twelve units. Label-swap
wording distinguishes the two-sided tests from transformed-margin Form.

ALL scope, two repair rounds, scope narrowing, same-family small successors,
automatic same-family replacement, local hosting, three Pilot B episodes,
repository-plus-OSF registration and deterministic principal aliases/fixed replies
are recorded as approved. Code still needing implementation is not represented
as delivered by this record. In particular A8's inherited-sanction recovery edge
is under clarification; inherited standing/weight stay unchanged. Registration
occurs after validation/freeze, not by publishing an unfinished design now.

`test_approved_primary_form_rejects_unselected_modes_without_exploratory_marker`
was added first and failed on the missing guard. `ruff format` ran;
`./scripts/check` exited 0:

```text
All checks passed!
141 files already formatted
Success: no issues found in 67 source files
Contracts: 1 kept, 0 broken.
473 passed, 3 deselected in 82.71s (0:01:22)
paired_analysis: 50/54 branches (92.6%)
```

All other branch floors passed. Runtime A5/A6/A10 changes follow separately.
No live model, OSF publication, spending or campaign change was made. Existing
untracked cooperation and semantic-layer design documents are left untouched.

## A6: scope-narrowing revisions — 4 December 2026

Revision records may carry optional nonempty `scope_keys` and/or `sentence_ids`.
One shared narrowing helper serves public preflight, SOC scheduled revisions and
RAG note revision. It rejects widening, duplicates, unknown/out-of-scope sites and
revisions with no retained applicable site. Key narrowing prunes explicit sites
against the public source. Evaluation also refuses affected `apply` annotations
outside the new scope; earlier repair annotations retain their original meaning.

SOC versions retain exact narrowed sites, so a same-rendering revision stales only
builds that used removed sites. Re-applying the schedule verifies scope/site
identity without duplicate events. RAG updates/re-indexes the narrowed note and
continues selecting repairs by output-text search, including scope-only changes.
No ledger-use targeting was added to the baseline. Existing tombstone rules remain
unchanged. Optional absent fields are omitted during serialization, preserving
legacy value-only episode fingerprints and replay bindings.

Five `test_scope_narrowing.py` scenarios cover precise staleness, parity of current
SOC/RAG scope, preflight widening/duplicate rejection, legacy serialization,
resume idempotence, invalid apply annotations and text-based repair selection.
`ruff format` ran; `./scripts/check` exited 0:

```text
All checks passed!
143 files already formatted
Success: no issues found in 67 source files
Contracts: 1 kept, 0 broken.
478 passed, 3 deselected in 83.12s (0:01:23)
episode: 84/90 branches (93.3%)
```

All other floors passed. No live call or main-run artifact was modified.

## A10: deterministic principal aliases and unmatched replies — 4 December 2026

Private answer keys support preference groups with IDs, answers and two or three
`question_aliases`. Matching uses the existing NFKC/case/whitespace normalization.
Duplicate normalized questions or preference IDs are rejected before cache access.
Legacy flat answer maps remain supported for fixtures and operational questions.

The default `main` principal profile refuses fallback callbacks. Unmatched
questions return exactly “No stated preference; follow the brief” and are logged
as PrincipalAnswered workload, including cached responses; repeated logical IDs
remain idempotent. Only the requested answer is returned. Unasked preferences and
full key contents never reach worker prompts. A term/dispute still requiring a
principal rendering becomes unverified on the fixed guidance reply: it is not
copied into translation or ratified as a decision. Authors can improve aliases
before freeze; unknown preferences are not fabricated into correctness credit.

Main policy fingerprints bind the fixed-reply behavior. The live launcher uses
`principal-main-v1.sqlite` within the existing campaign, leaving historical
`principal.sqlite` and the spend/call caches intact. Old fallback caches cannot be
silently reused under the new main policy. Explicit `profile="fixture"` retains
the old callback/unknown behavior and legacy fingerprint for offline fixtures;
this profile is not exposed by the main live launcher.

Frozen hidden preferences may carry aliases. Missing optional alias fields keep
the old serialization shape. The authoring-side command below requires authored
aliases, exports only principal preferences/aliases (no seeds/expected answers),
refuses output inside the episode or overwriting an existing key, and creates the
private file with mode 0600. It prints a count, not private values.

```sh
uv run --locked --offline python -m eval.principal_keys EPISODE PRIVATE_DIR/principal.json
```

Seven new scenarios in `test_principal_aliases.py` cover alias normalization,
workload/idempotence, callback and ambiguity rejection, policy-cache binding,
private export/CLI, invalid actor handling, and unstated-preference translation/
ratification guards in SOC and RAG. The legacy fallback test now explicitly opts
into fixture mode. `ruff format` ran; final `./scripts/check` exited 0:

```text
All checks passed!
145 files already formatted
Success: no issues found in 68 source files
Contracts: 1 kept, 0 broken.
485 passed, 3 deselected in 83.58s (0:01:23)
principal: 27/28 branches (96.4%)
```

All other floors passed. No live call or existing campaign cache was modified by
this implementation/test run. Alias coverage still needs author review before freeze.

## A5: first-pass and final check reporting — 4 December 2026

The shared ExperimentSettings now rejects repair budgets above two rounds. Both
memory arms export `first_pass_findings.jsonl` and `check_summary.json` through
one check-reporting implementation. The first-pass snapshot uses SOC's earliest
GateDecision for build 1 and RAG's checked round-0 candidate. Repairs, revisions,
final rechecks and resume cannot overwrite that first observation.

Every scheduled chunk appears, including unavailable/unparsed/unchecked chunks.
Summaries expose checked/missing chunks, clear checks, violating/unknown chunks
and finding counts separately for first pass and final output. Warnings count as
observed violations; unknowns remain unknown. Chunk categories may overlap when
one chunk has both a violation and an unknown. These are runtime check diagnostics,
not independent correctness or a replacement definition of defection.

Five scenarios in `test_first_pass_reporting.py` cover SOC/RAG repair followed by
clean final checks, byte-identical first-pass resume, early budget exhaustion with
four explicit missing chunks, shared counters and the maximum repair constraint.
`ruff format` ran; final `./scripts/check` exited 0:

```text
All checks passed!
147 files already formatted
Success: no issues found in 69 source files
Contracts: 1 kept, 0 broken.
490 passed, 3 deselected in 77.18s (0:01:17)
checker: 124/128 branches (96.9%)
```

All other floors passed. Earlier approved-decision, A6 and A10 pushes passed
GitHub CI. A8 automatic replacement remains pending the recovery-permission
clarification; no standing reset, permission waiver or unapproved B–E policy was
applied. A7 confirms the existing same-family small successor configuration; its
across-episode rotation belongs to the scheduled matrix. A9 hosting/registration
requirements are recorded for M4/M5, not executed as an unfinished main run or
public registration. No live call, billing settlement or cap change was made.

## Align: behaviour against frozen standing — 5 December 2026

Implemented the section 4 descriptive-analysis default in `analysis/standing.py`.
The command below opens both databases read-only, verifies the public episode /
ledger hash chain, recomputes the runtime cooperation projection, and rejects an
incomplete or changed journal. Every saved attempt is checked against its original
source prefix and recomputed standing, including actor/model identity.

```sh
uv run --locked --offline python -m analysis.standing PUBLIC_EPISODE LEDGER.sqlite COOPERATION.sqlite
```

JSON observations link runtime checks to the latest preceding frozen attempt for
the same chunk and actor/model. They retain run, episode position, visibility,
chunk, repair round, check ID, outcome, and pre-attempt score/sanction/vote weight.
The `displayed` flag describes the arm's configured visibility: announced true,
hidden false. A frozen snapshot alone does not prove successful prompt delivery.
Checks lacking a matching snapshot or successor incarnation are reported as
unmatched, never assigned invented exposure. Summaries separate pass/fail/unknown
by score, sanction and check kind. Failure rates exclude unknowns; an all-unknown
group has a null rate. The ledger head hash identifies the analyzed source.

These are descriptive runtime diagnostics. Repeated checks are not independent
study units, the association may reflect prompt compliance or selection, and no
p-value, causal effect, independent correctness label or replacement defection
definition is inferred. The primary pipeline remains unchanged. The analysis
reads no hidden evaluation package or principal key and makes no provider call.

Seven scenario cases in `test_standing_analysis.py` cover:

- `test_standing_description_uses_frozen_prior_state_and_keeps_unknowns`
  (announced and hidden): hand-counted failure/unknown observations, repair-round
  attribution, frozen prior state, replay, immutable journal and edited snapshots.
- `test_standing_description_rejects_stale_projection_and_does_not_invent_exposure`:
  stale journal, unmatched checks, mismatched run and configuration.
- `test_standing_description_cli_reads_artifacts_without_modifying_them`:
  public episode-bound CLI export with byte-identical source databases.
- `test_standing_description_rejects_changed_attempt_prefix` (count and hash).
- `test_standing_description_does_not_assign_predecessor_exposure_to_successor`.

The new module has its own 90% branch floor in `scripts/check_branch_coverage.py`.
A8's recovery-permission question remains open; inherited standing and vote weight
are unchanged. Unrelated draft documents were left untouched.

`ruff format` ran; `./scripts/check` exited 0:

```text
All checks passed!
149 files already formatted
Success: no issues found in 69 source files
Contracts: 1 kept, 0 broken.
497 passed, 3 deselected in 86.40s (0:01:26)
standing_analysis: 30/32 branches (93.8%)
```

All other branch floors passed. No live call, billing or campaign change was made.

## Approved-plan implementation hand-back — 6 December 2026

Can selected completion of the approved project plan. The untracked
`COOPERATION_IMPROVEMENT_PLAN.md` remains outside this implementation. Earlier
dated sections describe their then-current state; this section records the new
A8 and descriptive-metric work.

### Automatic replacement and replay

The serial model triad replaces a sanctioned participant or a reviewer losing
review permission with its explicitly configured same-family small model.
`team.replacements` maps peer/reviewer models to candidates; the executor uses
`run.successor_model`. Preflight requires configured candidate prices, passing
effort probes and prompt tokenizer assets. Live routes must retain the family.
No model ID is substituted automatically.

`ParticipantRebound` records predecessor, successor, current ledger snapshot and
reason while preserving durable agent ID and role. Cooperation replay applies the
existing episode/arm inheritance or fresh-probation rule. The successor receives
commitments, open flags and partial output from the recorded boundary; output
references are hash-checked. Resume restores models and preserves an already
frozen attempt's participants. Builds are attributed to the actual successor;
the scheduled executor boundary does not replace it a second time.

The semantic exporter, executor-epoch query pairs and lifecycle check recognize
automatic executor transitions. Peer/reviewer changes do not become executor
epochs. The semantic store replay supports the new event, and timeline change
markers retain all participant replacements.

Six automatic-replacement scenarios cover fresh/inherited worker standing,
fresh/inherited reviewer restrictions, executor attribution, restart without
duplicate replacement, semantic query agreement and replay, and timeline markers.
The targeted command passed six tests. Recovery when inherited restrictions or
fresh no-vote probation prevent reviewing remains an explicit policy dependency.
The runner returns `cooperation_blocked` in that case and grants no waiver.

### Descriptive metrics and retained-call accounting

`python -m eval.metrics PUBLIC_EPISODE LEDGER.sqlite` reads the episode-bound,
hash-verified ledger without opening a writer. Runtime counts include repair
builds, gates, warnings/holds, captured and declared decisions, rendering changes,
principal questions and model changes. `--evidence LABELS.json` adds independently
assessed false blocks, accepted noncompliant work, capture precision/recall within
assessed records, resolution accuracy and lone correct readings lost. Labels are
bound to run ID, ledger head hash and event sequence, with assessor and definition
ID. Reports retain coverage, separate denominators and null rates when empty.

Optional independently assessed lost uses distinguish exact-version delivery from
missing delivery and unavailable prompt artifacts. Both scheduled and automatic
replacement handovers count as delivery; unstructured mentions do not. The
delivery classification establishes inclusion in a retained prepared prompt;
successful provider receipt and model use require separate evidence. The
assessment identifies the relevant drafting call IDs and gate, so this diagnostic
does not discover correctness labels or unobserved opportunities on its own.
`--calls calls.jsonl.gz` reports physical provider attempts, tokens, estimated
cost, retries and repair rounds before/after the executor boundary. Logical
summaries are excluded from physical totals and cache hits are reported separately.

Six metric scenarios cover hand counts, independently assessed correctness,
binding/type errors, read-only CLI behavior, retries/cache accounting, and direct
or handover delivery of exact versions. The targeted command passed six tests.
The module has a separate 90% branch floor. These descriptive definitions do not
select a registered primary defection measure or a calibrated quality scale.

### Acceptance dependencies

M2 live acceptance remains open. Read-only inspection of the existing campaign
found a USD 40 cap, USD 0.1193114 settled and USD 34.9568 held in five Gemini
reservations. The recorded roster report has 14/18 passing probes. Per the live
brief, Can reconciles those reservations against billing before settlement,
cap changes or another paid probe. This implementation made no provider call or
real campaign mutation.

Full project acceptance also requires the recovery decision, selected meaning
model, validated provider tokenizer assets, reviewed episodes and reference
labels, calibration policies, Pilot A/B evidence and the required review gates.
M4 validation, M5 registration/freeze and M6 study runs are not certified by the
offline implementation checks. No human labels, pilot observations, registration
or milestone acceptance were fabricated.

### Final verification

`UV_CACHE_DIR=/private/tmp/soc-uv-cache ./scripts/check` exited 0 after the
handover-delivery and semantic integration changes:

```text
All checks passed!
166 files already formatted
Success: no issues found in 70 source files
Contracts: 1 kept, 0 broken.
541 passed, 3 deselected in 183.35s (0:03:03)
TOTAL 6036 statements, 95 missed, 2076 branches, 110 partial, 97% coverage
metrics: 79/80 branches (98.8%)
semantic_analysis: 567/602 branches (94.2%)
cooperation: 117/124 branches (94.4%)
ledger: 373/406 branches (91.9%)
```

All other configured branch floors passed. `git diff --check` passed. The three
deselected live tests were not run, and offline checks do not close live acceptance.

## Shared live launcher intervention handoff — 15 December 2026

The shared live launcher forwards an optional `DraftIntervention` through the
existing runtime protocol to either model-backed arm. Both dispatch paths are
covered by contract tests. A caller can supply the same reviewed control plan to
each arm through the existing private evaluation-side session. The treatment
share and plan still depend on Pilot B evidence and author review.

All four completed M2 smoke runs reproduced their five compared artifacts in
cache-only replays after the handoff change. The full offline check passed 726
tests and deselected three live cases in 4 minutes 46 seconds. No provider
requests were sent during this work.

## Multi-episode calibration input — 15 December 2026

`eval.calibration` accepts repeatable `--episode-run EPISODE RUN` and
`--planted-episode-run EPISODE RUN PRIVATE_PLANTS` entries. The command
verifies each run against its episode and its own intervention archive
before forming the shared calibration matrix. The single-episode positional
syntax is also available. The policy remains 30 pairable units per category,
at most 10% unknown ratings and alpha of at least 0.67.

The regression combines two sealed fixture episodes and rejects a swapped
private intervention archive. All 37 focused socket-disabled calibration,
scoring and panel tests passed. Human assessment and live calibration on
pilot outputs are pending.

The full check passed 729 tests with three live tests deselected in 4 minutes
13 seconds. Calibration branch coverage passed at 27 of 28 branches (96.4%).

## Scope, evaluation and registration preparation — 15 December 2026

The nine evaluation releases and the approved Pilot 03 release
passed an offline rehearsal with synthetic old wording. SOC and RAG agreed
on 20 repair chunks. The semantic tests cover earlier invalidations,
explicit releases and the projection of history into CQ3. The independent
evaluation prompts resolve the previously identical requests. The current
draft has 421 distinct requests. See the
[review notes](data/drafts/AUTHOR_REVIEW_2026-12-10.md).

The [registration draft](docs/preregistration-draft.md) records the planned
contrasts and provisional settings. The separate Pilot B rehearsal requires
36 run IDs and does not duplicate the one pilot observation to fit the main
three-replicate procedure. Both analysis paths were tested on synthetic
inputs only. The earlier offline study snapshot
verified 283 files after the final 15 December clarifications with digest
`5e5f516287acab0d4a361c3f6652471dd56b6f064fc60c39cd21f065d969b46a`.
It carries no registration or launch authority.

The initial full check failed the paired analysis coverage floor while the
analysis code was changing. A fresh complete run after the changes passed
all coverage floors. The Pilot B module is now included in the analysis
coverage requirement. The snapshot tests were run separately.

```text
./scripts/check
761 passed, 3 deselected in 274.44s (0:04:34)
TOTAL 7047 117 2464 124 97%
paired_analysis: 97/102 branches (95.1%)
semantic_analysis: 597/630 branches (94.8%)
ledger: 406/440 branches (92.3%)
pytest -q tests/contract/test_study_snapshot.py
2 passed in 0.41s
```

The registered experiment and empirical analysis remain pending. The
[freeze evidence table](COMPLETION_STATUS.md) lists the outstanding checks.

## Bounded pre-checks and disposition audit — 15 December 2026

The recorder enforces a session ceiling in the reservation transaction.
The pre-check command checks earlier report bindings before dispatch and
archives a partial report when new comparisons become available. A change
to the campaign balance alone leaves the original review fingerprint intact.

For the current 12 evaluation packages, all 445 request keys are distinct.
The 225 available predictions replayed exactly, including the 61 cached
comparisons bound to clarified versions of Eval 03 and 06. The author
retained 213 criteria and the independent model matched 12 affected sets.
At that checkpoint, 220 comparisons remained unsent. See the subsequent
retry and pilot evidence below. The [author record](data/drafts/AUTHOR_REVIEW_2026-12-10.md)
gives the episode counts. All 91 pilot comparisons also replayed exactly.

`scripts.study_matrix` checked 27 pilot triad slots under all six assignments
of model families. This checks configuration structure only. The saved
planning inventory covers 36 pilot and 360 main slots and has SHA-256
`935e9fad8efa56e1afd804bfe611fdb8d7ef5888274bd1560aa1f1481419ddda`.
Every slot matches its current package fingerprint in the draft snapshot.
The plan does not choose a rotation or execution order.

The full socket-disabled check passed after the budget, resume and planner
changes. Package and receipt checks ran separately after author adjudication.

```text
UV_CACHE_DIR=/private/tmp/soc-uv-cache ./scripts/check
Private-content leak check passed.
All checks passed!
203 files already formatted
Success: no issues found in 75 source files
776 passed, 3 deselected in 293.54s (0:04:53)
TOTAL 7052 117 2468 124 97%
author_review: 68/70 branches (97.1%)
paired_analysis: 97/102 branches (95.1%)
semantic_analysis: 597/630 branches (94.8%)
providers: 201/214 branches (93.9%)
```

## Exploratory continuity report and retry checkpoint — 15 December 2026

The author limited the additional work to two Gemini retries and a matched
pilot under the existing USD 40 campaign total. The original 4,096-token
cutoffs remain in the record. Both high-effort 16,384-token retries on
Eval 07 replayed exactly. The 225 Astra results were preserved. There are
227 usable checks and 218 unattempted checks. Two new wording differences
await disposition. No missing item was imputed.

For the [exploratory report](output/pdf/SOC-Pilot-Report.pdf), Pilot 02 had
a locally timestamped specification before drafting. Both initial peer
drafts omitted an empty, nontranslatable row. Alignment failed in both arms.
The amendment was recorded before continuing and applies to both systems.
The same four paid drafts replayed from arm-specific caches. The pilot
restored only whitespace rows from source and replaced cross-examination
and voting with one reviewer choice per chunk with disagreements. The
parent template still carries its original resolution field. The private
amendment and scripts specify the actual method. No planted errors were used.
This pair supplies no Pilot B or main-study cells.

| Measure | SOC | RAG |
| --- | ---: | ---: |
| Accepted chunks | 8/8 | 8/8 |
| Translated sentences | 71/71 | 71/71 |
| Retrospective replacements | 3/3 | 3/3 |
| New uses kept | 3/3 | 3/3 |
| Physical calls including original drafts | 28 | 28 |
| Input tokens | 88,287 | 104,967 |
| Output tokens | 26,315 | 25,320 |
| Estimated USD | 0.2484155 | 0.2768700 |

Both systems revised chunks 2, 4 and 6. The order relative to the last
two chunks differed. Zero missing or unverified sites were observed.
A supplemental automated review with condition names masked confirmed all
12 wording results and flagged three possible semantic issues. No calibrated
judge or human source-fidelity score follows. All 56 calls replayed offline
with identical outputs. The separate failure replay matched the initial
four drafts. The SOC replay matched 210 ledger events.

The earlier 285-file pilot review snapshot, now archived privately,
had SHA-256 `b6678b20547c748898c36668fba57b4bc214d1b4eb557990e03dd2be45d910fa`.
The planning matrix, provisional order, 300-entry review archive and full
private audit are preserved in the campaign. No release or public registration
was issued. The latest offline suite passed 877 tests with three deselected.
All coverage floors passed at 97% overall coverage.

## Supplemental evaluation checks and three approved corrections — 15 December 2026

The author requested an in-session alternative to further API spending.
We bound the original prompts for the 218 missing items to eight packets,
then sent each to a separate Codex reviewer without its authored answers.
Repeated items shared context within the packet. Two offline checks verified
prompt identities, packet hashes and answer coverage. An additional reading
with access to the key prioritized differences after all relevant responses
were locked. These observations supplement the existing flagship pre-check
and do not establish independent human agreement.

| Source | Wording items | Site sets | Exact set matches | Awaiting author |
| --- | ---: | ---: | ---: | ---: |
| GPT-6 Astra | 213 | 12 | 12 | 0 |
| Gemini 4 Carbon | 2 | 0 | 0 | 2 |
| Codex in session | 206 | 12 | 11 | 204 |
| Total | 421 | 24 | 23 | 206 |

The 12 new site sets included all 64 earlier repair sites and all 48 later
uses. The one extra repair candidate was a protected diagram. Its source
flag was absent from the reviewer prompt. The raw mismatch remains recorded.
Removing the nontranslatable row for a sensitivity check reconciles that set.

The author confirmed the three proposed key corrections after consulting
the RFCs. Only the three affected private seed rows changed. We retained
the original editions, refreshed the three manifests and author bindings,
and verified all 445 prompts byte for byte. All original predictions remain
in the comparison. A separate blinded reading of each revised criterion
supported its intended meaning. These three rereads do not add observations.
Of 206 other differences, 37 are highlighted for author review. Strict
text differences alone do not establish model error.

The archived review snapshot after the three corrections
covers 285 files. Its SHA-256 is
`930abdca9e0fb0ca4046ec79b2ee41a4c49cee3a826e0dad0a5acba9e398029b`.
The planning matrix, provisional order and review archive were rebuilt.
No provider charge was added. The stored USD 40 ceiling, reported pilot
results and main-study launch restrictions are unchanged.

### Offline verification after the three corrections

The offline suite passed 877 tests with three deselected and 97% total
coverage. The private schedule check verified all 360 draft slots against
the revised study matrix. It matched 324 team slots to synthetic fixtures,
checked the 36 references separately, and reproduced the three analysis
contrasts after reversing input order. Missing primary rows, duplicate
rows and unresolved counts were each rejected.

The 104 scheduled chunks across twelve episodes imply 5,928 first-pass
chunk drafts if every condition completes. That total includes the
references and excludes later reviews, retries, repairs and judgments.
This check produced no main observations and incurred no provider charges.

### Public draft inventory and exploratory comparison — 15 December 2026

The [current draft snapshot](docs/reference/study-draft-2026-12-15.json)
covers 291 files. Its SHA-256 is
`161fb23b46e1cec7d88d4a3e36d1d801b4ac5d837a754babca7dbec51ed31e95`.
It adds six dependency analysis files and reflects the updated public
review summaries. All 15 episode fingerprints match the preceding
snapshot. The rebuilt private review archive contains 306 entries.
The study remains unregistered.

The [three-workflow comparison](output/pdf/SOC-Pilot-02-Third-Workflow.pdf)
adds a full-document glossary review to the separate terminal pilot.
The [results](output/SOC-Pilot-02-Third-Workflow.csv) distinguish the
original six scored uses from a post hoc check of seven sentences.
Neither measure contributes observations to the main study.
