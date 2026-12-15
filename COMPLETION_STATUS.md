# Completion status — updated 15 December 2026

## Current execution checkpoint

**Freeze pending.** The [preregistration draft](docs/preregistration-draft.md)
and [analysis specification](config/analysis.draft.json) are for review.
There is no release tag for this study, public registration receipt, completed
Pilot B matrix or registered main outcome in the campaign evidence.

**Exploratory pilot complete.** The [updated report](output/pdf/SOC-Pilot-and-Evaluation.pdf)
and [aggregate tables](output/pdf/SOC-Pilot-and-Evaluation-Tables.zip) cover one matched
low-effort pair on Pilot 02. SOC and RAG each delivered 71 translations in
eight chunks and kept 3/3 repaired uses and 3/3 new uses. The first alignment
failed on a blank row. The amended procedure replayed the paid drafts, restored
whitespace from the source, and used chunk-level selection without voting.
Both completed runs replayed exactly. This pair is outside the planned matrices.
It measures lexical continuity on one episode and cannot establish equivalence.

**Additional Pilot 02 comparison.** A separate [terminal run](output/pdf/SOC-Terminal-Pilot-02.pdf)
compared SOC and RAG. We added a [glossary workflow](output/pdf/SOC-Pilot-02-Third-Workflow.pdf)
after seeing the tie. Each workflow matched all six scored uses. A post hoc
check of all 71 source sentences found a seventh relevant sentence in the
approval chunk. SOC and RAG kept the old term there, so each matched 6/7
across the excerpt. The glossary team matched 7/7 after receiving all 39
earlier sentences for review. SOC and RAG each received three. The
[comparison table](output/SOC-Pilot-02-Third-Workflow.csv) keeps the two
measures separate. These exploratory observations count toward neither
Pilot B nor the 360 planned main runs.

**All 445 evaluation questions now have responses.** The record preserves
225 Astra and two Gemini checks. Eight answer-blind Codex batches covered
the other 218 items with zero new provider charges. They shared context
within each batch and supplement the planned flagship method. The formal
flagship procedure and author review remain open.

The author approved three corrections after comparing each with the RFC.
Their updated criteria and separate blinded checks are stored privately.
A total of 213 earlier criteria were retained, three corrected and 23 site
sets matched. That leaves 205 wording comparisons and one site set for
author review. Of these, 37 are flagged for closer reading. The corrected
edition retains the original 445 prompts and predictions.

### Registration readiness review

**Decision on 15 December 2026 — hold.** The pre-pilot inventory held 17 toy
run records. The exploratory runs are stored separately. No Pilot B or main study result
is available. The schedule-slip route in section 13 of the plan allows
Keep to go first. It still requires validation and baseline tuning.

The private [review archive builder](scripts/registration_packet.py) bundles
the draft protocol, current study files, aggregate planned counts, sealed
package fingerprints and the 396-slot planning inventory. It omits private
answer files. The current review build verifies 306 archive entries.
The updated draft includes the launch integrity checks and pilot tools.
The archive is for review only and carries no registration
or launch authority.

Run `python -m scripts.registration_packet --write OUTSIDE_REPO.zip` to
preserve a fresh review copy. Use `--check OUTSIDE_REPO.zip` against the
same workspace and private episode store to detect changes.

The current evaluation packages contain 121 repair and 100 application
sites. The four Keep conditions and three replicates would require 2,652
site assessments. The three pilots have 40 sites and would require 160
assessments across their 12 Keep slots. These figures count opportunities
in the design. They do not measure model performance.

**Pilot A checker and lemma scoring complete.** Can adopted all 609 Claude
proposals in bulk before scoring. These constructed cases have AI-assisted
references. No blind human comparison was performed. Across 300 pairs the
checker agreed on 406 of 408 binary judgments. One term reference remains
unknown. All six rules reached the precision and recall targets. Numeric
recall was lowest at 25/27 because two added status codes went undetected.
The Turkish stem matcher agreed on 200/200 marked spans. See the
[per-rule results](M2_STATUS.md#pilot-a-scoring-with-author-adopted-labels).

The [importer](scripts/import_pilot_a.py) verified the packet and the
[offline scorer](scripts/score_pilot_a.py) reproduced all 415 output files
and the score receipt. The 164 focused tests passed. The original drafts,
author acceptance and predictions are stored separately.

One run of each pilot would supply at most
54 source-fidelity, 20 client-preference and 11 continuity seed items.
Calibration needs at least 30 pairable observations in each category.
Include multiple distinct pilot runs and verify actual pairability,
unknown rates and agreement before claiming calibration.

The author approved the existing USD 40 campaign total for two retries
and this matched pilot. The USD 0.5252855 pilot cost includes the four
original draft requests. The pilot does not establish a reliable cost
estimate for Pilot B or the main study.

An offline load check reached the configured 100,000-token stopping
threshold in 16 of 21 scripted Keep and Form slots. These draft-only
simulations used approximate token counts and a provisional role rotation.
Check the limit against representative counts before live execution.
The campaign settings are unchanged. Six initial Align count jobs are
prepared privately. Inherited and later states, provider receipts and
visibility-arm parity still need verification.

All four M2 toy conditions completed. Offline replay of the three currently
reviewed pilot packages reproduced 43, 17 and 31 independent comparisons.
All six affected sets matched. The bound reviews have 85 retained seed
dispositions and zero unresolved items. Pilot 03 includes the D3 release. The three
changed requests were independently rechecked and the revised package
was adjudicated and replayed.

All 12 evaluation drafts pass structural coverage and static checker
configuration. There are 421 distinct prompts for 421 items. See the
[author review record](data/drafts/AUTHOR_REVIEW_2026-12-10.md) for changes
to scope, wording and the exclusion of repeated definitions. Can approved
the content of all 12 evaluation packages. The independent pre-check and
adjudication stages are separate. All 15 drafts remain ineligible for launch.

GPT-6 Astra returned **225 of 445** evaluation comparisons. All 12
available affected sets matched. The 213 seed comparisons differ in
wording, often because a Turkish sentence answers an English criterion.
No error rate follows from this count. Can clarified seven private
criteria and retained all 213 authored answers as clarified. All affected
requests stayed identical and the available predictions replayed on the
revised packages. Eval 01–06 have zero unresolved comparisons. The 18 initial
Eval 07 comparisons have recorded dispositions.

The in-session checks cover 15 items in Eval 07 and 203 in Eval 08–12.
The Astra batch cost USD 12.868120. The two initial Gemini cutoffs cost
USD 0.169564 and the two successful retries cost USD 0.190864. The
campaign now shows USD 20.3669263 metered and USD 0.199446 held for
USD 20.5663723 committed. The stored ceiling is unchanged at USD 40.

The roster report contains 18 passing effort checks. The replacement OpenAI
credential returned HTTP 200 for all three study models and worked for the
Pilot 03 pre-check. It was used for the session only.

The isolated principal simulator resolved all 34 pilot and 131 evaluation
question aliases from the authored keys. Normalized replay matched every
answer. Only pilot keys were retained. The refreshed retrieval sweep recovered
74/74 required versions at depth eight with dense weight 0.5. Full-protocol continuity
and calibration remain open.

### Freeze evidence against the ten requirements

| Requirement | Evidence on 15 December |
| --- | --- |
| 1. All Pilot B conditions complete, failures below 5% | 36 planned slots. No recorded Pilot B runs. |
| 2. At least 99% sentence ID preservation | Needs Pilot B worker outputs. |
| 3. Under 1% parse failures per model after repair | Needs Pilot B call logs. |
| 4. Instruments meet thresholds | Checker and matcher met targets on author-adopted references. Authored alias checks passed. Author review, formal flagship coverage, capture, flagger and judge calibration remain open. |
| 5. RAG continuity at least 90% before replacement | The retrieval sweep measures retrieval only. Live continuity remains open. |
| 6. Coverage in all evaluation episodes | Passed on the 12 draft seals. Repeat on the final set. |
| 7. Clean prompt canary scan | Needs the complete pilot prompt archive. |
| 8. Exact replay of a pilot run | The amended pilot replay matched. The planned full-protocol pilot replay remains outstanding. |
| 9. Every registered table on pilot data | Synthetic analysis tests passed. Real pilot scores and descriptive tables remain outstanding. |
| 10. Mandatory check unknowns | All 15 packages pass static configuration. Each condition still needs a measured unknown rate of at most 1%. |

Use `python -m scripts.study_snapshot --write PATH` for a new offline
inventory, then `python -m scripts.study_snapshot --check PATH` to detect
changed inputs. This binds draft manifests, public code, prompts, settings,
dependency lock, archived RFCs and draft analysis to a review snapshot.
It verifies private hashes without exporting answer keys. An inventory
does not certify pilot evidence or permit main execution.

The [offline planner](scripts/study_matrix.py) binds the 36 Pilot B and 360
main slots to those same seals. It checked all six family permutations for
each of the 27 pilot triads. Run `python -m scripts.study_matrix` for the
inventory totals. Use `--write PATH` and `--check PATH` to save and verify
a planning copy. A separate [draft order](scripts/study_order.py) uses a
provisional rotation and seed 20261215. The reference runner checked the
public inputs of all 45 slots offline. The final settings, matching
intervention plans, provider counts for Align and measured pilot outcomes
remain outstanding. The [release integrity checks](docs/release-integrity.md)
compare runtime settings and files with the externally pinned manifest.
They cannot authenticate OSF publication.

After validation, register the release tag and public OSF record before
executing 144 Keep, 108 Form, 72 Align and 36 reference runs. Keep comparisons
closed until all 360 slots are accounted for. Earlier checkpoints below
describe the historical state at their respective dates.

## 11 December checkpoint

This records implementation and acceptance separately. Can approved sections B–E
of `OPEN_QUESTIONS_ANSWERS.md` and bounded reviewer recovery. The decision record is
`config/decisions/2026-12-09.yaml`; implementation evidence is in `M3_STATUS.md`.

| Work | Current evidence | Required next evidence |
|---|---|---|
| Approved cooperation policy | Two dimensions, matched Align transfer, participation-only wins, bounded recovery; offline scenarios | Actual Pilot B activation and opportunity coverage |
| Prompt parity | Provider count archive/preparation tooling and live-route guard tested with mocks | Model-bound provider receipts for real prompt states and measured parity |
| Meaning flagger | Approved model selected and offline planning costs regenerated | Passing probes, human spot-check, instrument recall and measured cost |
| Episodes | 15 populated Claude-authored drafts pass sealed validation and coverage; source text unchanged | Can reviews every private proposal and public brief/event; independent pre-check required |
| Evaluation/calibration | Tools and approved thresholds configured | Author calibration labels, judge outputs and instrument threshold reports |
| Namespace | w3id PR #7459 merged; live Turtle/HTML redirects verified on 11 December | Registration dependency closed; keep redirect targets available |
| Billing | USD 34.9568 retained; USD 0.1193114 settled; cap USD 40 | Can checks provider billing and reconciles actual amounts under the live brief |
| Reviews | Local automated checks recorded | Re-review of the new fixes; prior audit visual review closed by Claude |
| M4–M6 | Not accepted or certified | Pilot evidence, all go/no-go checks, freeze/registration, then registered runs |

## Historical execution order from 11 December

1. Review Claude's populated packages in `data/drafts/` using
   `AUTHOR_REVIEW_2026-12-10.md` and the private authoring notes. All 15 now pass
   structural validation, but remain unreviewed and `launchable: false`. The
   approved matcher gaps were fixed; draft judgments do not replace human labels.
2. Confirm the retained Gemini reservations against actual console billing. No
   release, settlement or cap change has been made. The live brief assigns real
   campaign settlement/cap changes to Can.
3. Prepare provider count archives, finish the configured model probes and obtain
   the independent review before paid acceptance runs. Missing counts must halt
   rather than fall back to another tokenizer.
4. Run Pilot A and instrument calibration using reviewed pilot content. Run the
   full Pilot B matrix and evaluate every go/no-go condition, including standing
   activation and unknown checks. Determine planted-error share, caps and timeouts
   from the resulting evidence.
5. Freeze and register only after all gates pass; then execute and report the
   registered main study. The 13 December freeze is no longer reachable according to the 9 December
   review; Can will set a new date. Validation gates remain required. Follow the
   schedule-slip rule in `PROJECT_PLAN.md`.

No pilot observations, author labels, billed amounts, registration, main-run
results or milestone acceptance have been fabricated. No paid generation or
provider-count calls were made in this completion work. The untracked
`COOPERATION_IMPROVEMENT_PLAN.md` was preserved outside these commits.

## Final local verification — review fixes, 9 December 2026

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

The approved 9 December review fixes are recorded in `M3_STATUS.md` (private
episode storage) and `SEMANTIC_STATUS.md` (shadow sensitivity, occupancy, fault
representation and presentation). The private drafts remain unreviewed.

## 11 December continuation

Can approved the Turkish matcher gap fixes; the 80-test checker suite passed.
The dated implementation and final check evidence are in `M3_STATUS.md`.
`data/drafts/VALIDATION_2026-12-11.json` records the 15 structurally valid drafts
without publishing private answers. No human review or paid-run approval is
inferred from that structural report.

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

## Private review aid — 11 December 2026

`eval.review_packet` now prepares a private, hash-bound, read-only HTML page for
all 15 packages, with source context and proposed private answers. The actual
snapshot is under the external private content root; it is not committed. This
reduces raw-file review work but does not record author review or calibration.
Use `docs/author-review.md` for generation/check commands. Final verification is
recorded in `M3_STATUS.md`.

Namespace registration is now verified live; see
`docs/reference/namespace-verification-2026-12-11.json`. This closes that dependency
without changing the ontology or the study's human-review/pilot gates.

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
