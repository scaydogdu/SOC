# Completion status — 9 December 2026

This records implementation and acceptance separately. Can approved sections B–E
of `OPEN_QUESTIONS_ANSWERS.md` and bounded reviewer recovery. The decision record is
`config/decisions/2026-12-09.yaml`; implementation evidence is in `M3_STATUS.md`.

| Work | Current evidence | Required next evidence |
|---|---|---|
| Approved cooperation policy | Two dimensions, matched Align transfer, participation-only wins, bounded recovery; offline scenarios | Actual Pilot B activation and opportunity coverage |
| Prompt parity | Provider count archive/preparation tooling and live-route guard tested with mocks | Model-bound provider receipts for real prompt states and measured parity |
| Meaning flagger | Approved model selected and offline planning costs regenerated | Passing probes, human spot-check, instrument recall and measured cost |
| Episodes | 12 evaluation and 3 pilot skeletons with source hashes and retained notices | Can's authored seeds, preferences, affected sets, events, review and validation |
| Evaluation/calibration | Tools and approved thresholds configured | Author calibration labels, judge outputs and instrument threshold reports |
| Namespace | Vocabulary published; w3id PR #7459 open | Upstream merge; namespace remains provisional |
| Billing | USD 34.9568 retained; USD 0.1193114 settled; cap USD 40 | Can checks provider billing and reconciles actual amounts under the live brief |
| Reviews | Local automated checks recorded | Independent Claude review and outstanding semantic visual review |
| M4–M6 | Not accepted or certified | Pilot evidence, all go/no-go checks, freeze/registration, then registered runs |

## Next execution order

1. Author and review the packages in `data/drafts/`; the current skeletons are
   deliberately unlaunchable. Follow `data/drafts/README.md`. Can reported no
   known location for an existing reviewed collection; these drafts do not
   replace human reference judgments.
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
   registered main study. The planned 13 December freeze is a target, not a waiver
   of missing evidence. Use the schedule-slip rule in `PROJECT_PLAN.md` if needed.

No pilot observations, author labels, billed amounts, registration, main-run
results or milestone acceptance have been fabricated. No paid generation or
provider-count calls were made in this completion work. The untracked
`COOPERATION_IMPROVEMENT_PLAN.md` was preserved outside these commits.

## Final local verification

`UV_CACHE_DIR=/private/tmp/soc-uv-cache ./scripts/check` exited 0:

```text
All checks passed!
180 files already formatted
Success: no issues found in 73 source files
Contracts: 1 kept, 0 broken.
639 passed, 3 deselected in 186.21s (0:03:06)
TOTAL 6610 statements, 115 missed, 2278 branches, 122 partial, 97% coverage
```

Every configured branch floor passed. `git diff --check` passed. The three live
tests were deselected; this is offline implementation evidence.
