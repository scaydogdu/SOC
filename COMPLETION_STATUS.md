# Completion status — updated 11 December 2026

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

## Next execution order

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
