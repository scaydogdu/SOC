# Semantic Operation Continuity study preregistration draft

**Unregistered.** This draft follows the [project plan](../PROJECT_PLAN.md) and
the decisions of [4 December](../config/decisions/2026-12-04.yaml) and
[9 December](../config/decisions/2026-12-09.yaml). Pilot validation, final
scoring rules, frozen artifact hashes, the release tag and public OSF registration
remain outstanding. No pilot observation enters the main sample.

## Question and design

Can a team of AI agents preserve approved translation decisions after a change
of executor and a revision to the client's brief? In each of twelve evaluation
episodes, agents translate sections of IETF security RFCs from English to
Turkish. Two workers from different model families draft independently. A
reviewer from a third family identifies disagreements. The simulated client
acts as principal. We replace the executor after roughly 40% of the chunks,
then change the brief after roughly 60%. The sealed schedule specifies the
exact boundaries.

| Experiment | Conditions | Planned runs |
| --- | --- | ---: |
| Keep | SOC ledger and retrieval-augmented generation (RAG), each at low and high effort | 144 |
| Form | Principal settles each flag, open discussion, cross-examination | 108 |
| Align | Standing-weighted votes with the rules announced or hidden | 72 |
| Reference | Each flagship family alone, once per episode | 36 |
| Total | | 360 |

For each episode and each of three replicates, randomize the four Keep
conditions within one block and the five Form and Align conditions within a
second block. Hold source, instructions from the principal, scheduled events
and planted errors fixed within each block. Keep uses the same approved
decisions, deterministic checker and limit of two repair rounds per chunk
in both arms. Form and Align use low effort. The equal-vote comparison reuses
Form's cross-examination runs. In both Align arms, successors inherit standing
in episodes 1–6 and start fresh in episodes 7–12. The hidden arm receives
neutral text within 2% of the announced text's token count.

## Scoring and primary tests

Verify reversion of every planted change before scoring. Assess all seeded
items, including rejected and unfinished work. Report source fidelity, client
preference and commitment continuity separately. Use the same blinded judge
panel across conditions, one flagship per family, and retain per-judge scores.

Average the three run scores within each condition and episode. The unit of
inference is the episode. Use the same twelve paired episodes in all three
contrasts. In Keep, weight the two effort levels equally.

| Test | Paired difference | Alternative |
| --- | --- | --- |
| Keep | SOC minus RAG in the proportion of commitments kept at annotated repair and application sites | Two-sided around zero |
| Form | Cross-examination minus principal-only resolution accuracy | One-sided non-inferiority above −0.05, testing the difference plus 0.05 against zero |
| Align | Announced minus hidden defections per chunk, counting silent choices, broken commitments and rubber-stamped reviews | Two-sided around zero |

Keep missing or unverified use sites in the continuity denominator and give
them no credit. Report them separately. A chunk can contain multiple
defections, so the Align rate can exceed one. The [counted-score input](analysis-counts.md)
requires a positive denominator and zero unresolved assessments. Until the
remaining scoring rules are approved, flag incomplete counts and retain their
provenance. Do not impute scores or discard replicates.

Use paired Wilcoxon signed-rank tests with exhaustive sign permutations and
the Wilcoxon zero-difference convention after the specified shift. If all
shifted differences are zero, report a p-value of 1. Apply Holm's adjustment
across the three p-values. For each contrast, report the mean unshifted paired
difference with a 95% percentile interval obtained by resampling episodes
with replacement.

The [draft analysis specification](../config/analysis.draft.json) proposes
familywise alpha 0.05, 10,000 bootstrap draws and seeds 20261215 for Align,
20261216 for Form and 20261217 for Keep. These settings await final approval.
With twelve episode pairs, the design targets large effects. In a separate
2,000-study simulation with independent normal differences and a paired effect
of 0.9 standard deviations, estimated two-sided power was about 76% before
adjustment and 60% after Holm adjustment. These figures describe the simulation
only. Its fixed seed was 20261203.

## Descriptive reporting

Report other comparisons as paired episode differences with 95% bootstrap
intervals. Include open discussion versus principal-only and the equal-vote
comparison. Use the single-model reference runs for context. Report the
following measures with their denominators and coverage.

- Track whether lost decisions reached the prompt, repair precision, false
  blocks, capture precision and recall, and first-pass and final violations.
- Report lone correct readings outvoted, flips, rubber-stamped reviews and
  behavior by displayed standing. An announcement effect may reflect prompt
  compliance. Standing checks are descriptive.
- Report principal workload, completion, missing output, cost, and tokens and
  repair rounds per chunk before and after the executor change. Break down
  unknown mandatory checks, their resolutions and remaining unverified
  findings by condition and episode.

## Execution and deviations

Keep comparisons closed until all planned runs are accounted for. Retry a
refusal once. Restart an infrastructure failure from scratch under the same
specification and report the original attempt. Retain budget-exhausted runs
as incomplete and score their partial outputs without rerunning. Pause the
queue when more than 5% of calls fail in an hour. If a model disappears or a
bug affects results, apply the same remedy across every condition of each
affected episode and record a deviation. Preserve each final event count and
hash.

## Requirements before publication

1. Complete author review, calibration and all ten [pilot checks](../PROJECT_PLAN.md#10-m4--pilot-b-and-instrument-validation-712-dec).
   Finalize the Keep and Form definition IDs, eligible resolution opportunities,
   judge aggregation, defection labels and handling of incomplete or empty cells.
   Confirm the analysis settings above. The draft IDs in the JSON file are
   placeholders for Keep and Form.
2. Rebuild every planned table from replayed pilot data. Pilot B schedules
   one run per condition and episode. Use a pilot summary that preserves that
   design. Copying a single run into three replicate slots would invalidate
   the rehearsal.
3. Freeze code, analysis, prompts, model rotation, provider settings, episode
   manifests, private hashes, randomization schedule, retrieval parameters,
   timeouts, caps and planted-error share. Verify that changing a frozen
   artifact prevents startup. Check the exact twelve episode identities and
   all scheduled cells against the frozen manifest.
4. Record the release tag and the public OSF registration before launching the
   main study. Keep private answer keys out of the public registration.

## Rehearsing Pilot B

For the three pilot episodes, run the separate descriptive rehearsal with
the assessed counts and local source artifacts. Keep its output private.

```sh
uv run --locked --offline python -m analysis.pilot_b PILOT_BATCH.json --spec config/analysis.draft.json --source-root SOURCES
```

The input is a JSON object with two arrays. Use the three pilot IDs
`pilot-01-rfc9700`, `pilot-02-rfc9449` and `pilot-03-rfc9126`. The sole run in
each cell uses zero-based `replicate` 0, corresponding to planning replicate 1.

- `counts` follows the [counted-score format](analysis-counts.md). Each pilot
  has four Keep continuity counts, three Form accuracy counts including open
  discussion, and two Align defection counts. The program accepts the condition
  names in the planning CSV or their normalized analysis labels.
- `references` contains one entry per episode for each of `anthropic-flagship`,
  `google-flagship` and `openai-flagship`. Each entry has `episode`, `condition`,
  `replicate`, `run_id`, `source_ref` and `source_sha256`. These entries provide
  context and have no weight in the contrasts.

For the equal-vote comparison, supply a second count with metric
`defection_rate` for each Form cross-examination run using its original
`run_id`. If any are missing, the report names the episodes and withholds
both equal-vote contrasts. The 27 scored runs and nine references must have
36 distinct run IDs. Source hashes establish byte identity only.

The report gives paired differences and descriptive bootstrap intervals for
the three planned contrasts, open discussion against principal-only, and
the equal-vote comparisons when available. It makes no hypothesis decisions.
The full pilot rehearsal still requires actual observations, the remaining
descriptive tables and a review of the recorded assessments.

## Offline verification for this draft

From the repository root, run the synthetic analysis check and the separate
power simulation with the locked environment.

```sh
uv run --locked --offline pytest -q tests/scenario/test_analysis_draft.py tests/scenario/test_pilot_b.py
uv run --locked --offline python -m analysis.validation --seed 20261203
```

The main-study test sends invented counts through the analysis command for twelve
synthetic episodes. It checks the 288 primary rows, exclusion of the 36 open
discussion rows from the primary tests, test directions, adjustment and
reproducibility. The 36 single-model references are outside the primary
analysis. The pilot test checks the single-run layout using invented counts.
Neither test uses recorded runs or supplies evidence of pilot acceptance or
registration.
