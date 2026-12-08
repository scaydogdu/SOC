# Recommended answers to OPEN_QUESTIONS.md

**Prepared by:** Claude (reviewer) · **Date:** 4 December 2026 · **For:** Can

**Status:** Section A was approved by Can on 4 December 2026. Sections B–E were approved on 9 December 2026. Can also authorized one bounded review-only successor recovery attempt, with inherited standing and vote weight unchanged. The dated decision records are in `config/decisions/`. Approval does not assert that billing has been reconciled, episodes reviewed, instruments calibrated or registration completed.

How to use this file:

- Mark each item **Agree** or write a different answer.
- Codex then records the decisions in `OPEN_QUESTIONS.md`, `PROJECT_PLAN.md` and the configuration.

Items are grouped by how urgent they are for the 13 December freeze. The numbers in brackets are the line numbers in `OPEN_QUESTIONS.md` on 4 December.

---

## A. Blocking the freeze — decided 4 December 2026

Can agreed all ten recommendations below, as written. Each item is marked **Decided (Can, 2026-12-04)**.

### A1. Form primary contrast [24]

**Decided (Can, 2026-12-04): Agree.**

**Recommendation:** cross-examination versus principal-only.

The proposal's Form hypothesis is about cross-examination: that a triad which must cite checked evidence can match the client. Open discussion versus principal-only becomes a reported, non-primary contrast. A pooled contrast would blur the very mechanism the study is testing.

### A2. Power target [25]

**Decided (Can, 2026-12-04): Agree.**

**Recommendation:** report it honestly, and do not change the design.

- The fixed check gives about 76% unadjusted and about 60% Holm-adjusted power at dz = 0.9 with 12 episodes.
- Change the plan's wording from "near 80%" to "about 76% unadjusted, about 60% after Holm, for a large effect (dz = 0.9)".
- Keep 12 episodes. No post-hoc tuning.
- State in the report that only large effects are detectable, as the proposal already says.

### A3. Label-swap invariance [26]

**Decided (Can, 2026-12-04): Agree.**

**Recommendation:** confirm Codex's reading.

- The invariance holds for the two-sided paired tests: Keep and Align.
- Form's non-inferiority test is one-sided with a 5-point margin, so it is checked with the margin and direction transformed explicitly.

### A4. `ALL` scope [15]

**Decided (Can, 2026-12-04): Agree.**

**Recommendation:** confirm `ALL` for normative force, polarity (negation) and numbers only. Everything else follows the table (terms and style at `QUORUM`, brief gaps `SERIAL`).

This already matches the reviewer's classification instruction in the code: "normative for force, polarity or numbers". So it is a confirmation, not a change.

### A5. Repair rounds [14]

**Decided (Can, 2026-12-04): Agree.**

**Recommendation:** confirm a maximum of 2 repair rounds per chunk, the same in both arms. Report first-pass violations as well as final ones.

The first-pass figure shows how much each memory prevents. The final figure shows how much it repairs.

### A6. Revision scope [9]

**Decided (Can, 2026-12-04): Agree.**

**Recommendation:** allow a revision to **narrow** a decision's scope (fewer keys or sentences). Do not allow widening before the freeze.

- The coverage rule needs a scope-limited revision in every episode.
- Narrowing is already supported by impact analysis: chunks that used a removed site are flagged.
- Widening can collide with other rulings and needs new conflict handling. Defer it.
- The episode format should let a revision carry the new, smaller list of keys or sentence IDs.

### A7. Successor policy [27]

**Decided (Can, 2026-12-04): Agree.**

**Recommendation:** confirm the same family's small model as the successor, rotating which family is replaced across episodes.

This keeps three distinct families in every triad.

### A8. Automatic replacement and a reviewer who loses review rights [20]

**Decided (Can, 2026-12-04): Agree.**

**Recommendation:** use the same rule as the executor successor policy. Do not stop the run.

- An agent sanctioned to "replaced" is swapped for its own family's small model, which inherits or starts fresh according to the Align arm rule.
- A reviewer that loses review rights is replaced the same way, so the reviewer role stays in the same family.
- A `cooperation_blocked` stop in a main run would remove data from one arm. That is worse than a documented swap.

### A9. Main-run host, Pilot B episodes and OSF [28]

**Decided (Can, 2026-12-04): Agree.**

**Recommendation:**

- **Host:** your own machine, since the keys are in its Keychain and the cache and spend ledger already live there. Keep it awake (for example with `caffeinate`) and run the conditions in batches. A cloud machine would need the keys copied over and a new campaign set up.
- **Pilot B:** 3 episodes, as planned.
- **Registration:** do a quick public OSF registration as well as the repository tag. It is free, takes about an hour, and backs the decks' claim that the design is "registered before any run".

### A10. Principal question matching [30]

**Decided (Can, 2026-12-04): Agree.**

**Recommendation:**

- Authors give each private preference 2–3 paraphrased question aliases, matched after normalising the text.
- **No model fallback in the main runs.** An unmatched question gets one fixed reply ("No stated preference; follow the brief"), which is logged and counted as client workload.

This keeps the client identical across conditions and needs no extra model.

---

## B. Settle before Pilot B (7 December)

### B1. Standing policy numbers [17]

**Recommendation:**

- Keep the current defaults (window 20, minimum 5, thresholds 0.8 / 0.6 / 0.4 / 0.2, multiplier 0.5) as the Pilot B starting point.
- Apply decision COOP-2026-11-24-01 first: two dimensions, execution and reviewing, and **remove credit for winning a vote or a flag** (the `evidence_ruling` and `flag_ruling` checks become participation records only).
- Pilot B's activation gate then decides whether these numbers stay.

### B2. Weighted approval [18]

**Recommendation:** confirm the conservative rule: the existing distinct-approver count **plus** a strict weighted majority.

Weighting can veto a quorum but never replaces two approvers with one or relaxes `ALL`. This is C3 in the cooperation plan.

### B3. Align analysis and prompt compliance [16]

**Recommendation:** confirm both:

- the descriptive analysis of behaviour against displayed standing;
- the stated caveat that an announced-rules effect may partly be prompt compliance.

### B4. Prompt treatments and tokenizers [19]

**Recommendation:**

- Confirm the 1,024-token section budget and the padding wording.
- For the 2% length check, **use each provider's own token-count endpoint**, recorded once when the prompts are prepared and cached, instead of local tokenizer files. Claude's and Gemini's tokenizers aren't published as local files, so this requirement could otherwise block Align.
- Record the counts and the endpoint versions in the manifest.

### B5. Meaning-check model [11]

**Recommendation:**

- One flagship model that passes its checks, fixed for all conditions.
- From the price table, `claude-opus-5-5` is much cheaper per call than `gpt-6-astra`.
- Because every family also appears in the triads, a human spot-check of a sample of its verdicts should be a reported instrument check.
- Rerun the cost estimate with it.

### B6. Final Form/Align effort [33]

**Recommendation:** pick it from Pilot A.

If Pilot A cannot run before 7 December, use **low** effort for Form and Align (cheaper, and already used in the prepared conditions), and say so in the report. Keep compares low and high effort as planned.

### B7. Judge calibration settings [23]

**Proposed starting values** (all of these are new numbers for Can to set):

- at least 30 pairable units per category;
- at most 10% unknown;
- calibration categories matching the scoring dimensions (source fidelity, client preference, continuity);
- each judge compared with the author separately, plus a pooled figure.

### B8. Evaluation calibration [22]

**Recommendation:** no answer needed now, only a procedure:

1. Can labels a reviewed sample during Pilot B.
2. Rubrics are frozen only after agreement reaches the plan's alpha ≥ 0.67.

### B9. Planted errors [21]

**Recommendation:** confirm the procedure. The share comes from Pilot B's natural-error rate, the same private plan applies to every condition, and Can reviews the error-kind labels.

**Note:** this conflicts with the review dimension needing enough opportunities to mature. If the natural rate is too low for sanctions to activate, decide in Pilot B whether to raise the share or let Align run with a review dimension that stays immature.

---

## C. Only Can can do these

| Item | Action |
|---|---|
| **C1. Gemini probes [12]** | Re-run the probe. If Gemini 4 Argon still fails, choose a fallback for the Gemini role: Gemini 3.5 Flash-Lite passed both effort levels but is a smaller tier, which must be stated. |
| **C2. Gemini reservations [32]** | Check the five calls in the Google billing console, then record the amounts with `spend settle`. |
| **C3. M2 continuation [35]** | This is a status note, not a question. The approval stands; launch waits on C1 and C2. |
| **C4. Licence [3]** | MIT for the code. CC BY 4.0 for the documents and data authored in the project. RFC text stays under the IETF Trust's terms, with its notices kept. |

---

## D. Low stakes — confirm the current default

| Item | Recommendation |
|---|---|
| D1. Namespace IRI [4] | Keep `https://w3id.org/soc-testbed#`. Submit the free w3id redirect request before the freeze; if it isn't merged in time, state that it is provisional. |
| D2. SHACL in the write path [5] | Keep it. Measured cost is about 4 ms median and 10 ms at p95 per write, negligible next to model calls. |
| D3. One-based chunks [6] | Confirm: positions are one-based and an event at chunk N happens after chunk N. |
| D4. `Revised` vs `Superseded` [7] | Confirm no further difference beyond event type and allowed states. Not worth changing before the freeze. |
| D5. Inspect AI [8] | Drop it. The thin clients replay exactly, which Inspect's cache did not. |
| D6. Toy fixture [10] | Already decided on 24 November. No action. |

---

## E. Missing from OPEN_QUESTIONS.md

These come from `COOPERATION_IMPROVEMENT_PLAN.md` and should be added to the list:

- **C6, the Align pairing fix.** Recommend deciding it now. `standing.py` still gives each episode's announced and hidden arms opposite successor policies, which confounds Align's primary contrast.
- **The defection-rate definition.** The analysis driver needs an explicit definition ID. Recommend keeping the original definition (silent choices + broken commitments + rubber-stamped reviews, per chunk) unless a dated amendment is made.
- **A schedule cut line before the freeze.** Neither plan states one yet.
