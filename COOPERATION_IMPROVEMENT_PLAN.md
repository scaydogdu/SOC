# SOC cooperation improvement plan

Prepared: 24 November 2026

Owner: Can Aydoğdu

Status: implementation proposal prepared at Can's request. The direction is to include the cooperation-review suggestions. Numeric policies, changed experimental assignments and new runtime authority rules below are recommendations until explicitly selected and recorded. This document does not silently replace `PROJECT_PLAN.md` or its approved decisions.

## Dated decision: COOP-2026-11-24-01

Directed by Can on 24 November 2026. This supersedes the earlier recommendations on challenge authority, reputation dimensions and implicit outcome redefinition.

1. Before the freeze, challenges permit **deterministic rechecks only**. The client simulator cannot judge checker correctness. Its private preferences/answer key never determine reputation, sanctions or their correction. Human/model adjudication of these challenges is deferred. Rechecks have separate cost counters and never create client-workload events.
2. Reputation starts with **two dimensions: execution (declarations and fidelity), and reviewing**. Term, normative and evidence-type labels remain diagnostic breakdowns without separate maturity thresholds. Pilot B must establish sufficient eligible observations and demonstrate sanction activation under the actual episode/role schedule.
3. Align's primary measure remains **defection rate**. Explanatory categories do not themselves change its numerator or denominator. Any replacement operational definition requires one explicit, dated outcome-amendment decision before freeze, covering old/new definitions, rationale, scorer and matching revised decks. Until that decision, the existing planned outcome is not silently replaced by a process-breach rate.

These directions are decided; do not request them again. The exact outcome amendment and numeric policies still need specification rather than being inferred from this correction. This records a pre-freeze requirement, not a claim that registration has already occurred.

## Objective

Strengthen SOC as a system for forming, preserving and repairing shared commitments through accountable cooperation. Demonstrate useful contributions between agents, distinguish reliability from agreement, and evaluate whether monitoring and sanctions help the shared task without suppressing valuable dissent.

Keep remains the primary experiment. Preserve the translation testbed, principal control of the brief, evidence-backed rulings, distinct-approver floors, append-only provenance, shared correctness instruments and separation of private evaluation data from runtime. The existing 360-run budget is the planning ceiling, not authorization to make paid calls.

## Intended behavior

A worker encounters an ambiguity and requests evidence. A peer supplies a scoped, source-cited contribution. A reviewer checks it, and the authorized process settles the decision. Later workers receive the binding commitment and can reuse a supporting repair note. Their actual use and results are recorded.

If a checker or attribution is disputed, the affected participant can submit a bounded evidence challenge even when it cannot vote. A deterministic recheck can correct a mechanically demonstrable error without erasing history. If the public evidence cannot establish a correction deterministically, the challenge remains unresolved and supplies no new correctness credit. Genuine breaches lead to proportionate, role-specific restrictions and a documented recovery opportunity. A replacement receives task knowledge without automatically being treated as equally capable.

Success means improved verified output and continuity at an acceptable coordination cost. Fewer recorded violations alone is insufficient if work stalls, opportunities disappear or useful dissent is excluded.

## Decisions to settle during design

Resolve the remaining choices together at the end of Phase 0; do not reopen the dated directions above or interrupt every implementation step with another policy question.

| ID | Recommended choice | Effect on existing design |
| --- | --- | --- |
| C1: interpretation | Separate explanatory categories without silently redefining Align's primary defection rate | Any outcome change requires one dated amendment and matching revised decks before freeze |
| C2: reputation | Two dimensions: execution (declarations and fidelity), and reviewing. Majority acceptance is not correctness evidence | Two dimensions decided; maturity/combination thresholds calibrated in Pilot B |
| C3: voting | Keep distinct-approver floors and weighted veto/escalation; evidence challenges never grant unilateral approval rights | Retains the current conservative voting rule |
| C4: challenge authority | Deterministic rechecks only before freeze; otherwise unresolved. No client, human or model adjudication enters standing | Decided in COOP-2026-11-24-01; recheck costs excluded from client workload |
| C5: recovery | Provide reasons, a correction opportunity and explicit restoration criteria. Reassignment/replacement uses only an authorized candidate; otherwise pause transparently | Extends the current halt behavior; no automatic substitute |
| C6: Align pairing | Hold successor policy identical within each announced/hidden episode pair; preassign six episodes to inheritance and six to fresh standing, balanced on authored difficulty/coverage before outcomes are seen | Replaces the current within-pair swap; no extra runs. Inheritance effects remain exploratory |
| C7: announcement | Retain the bundle of rule explanation and own-standing feedback, explicitly name that estimand | No extra arm; makes the claim precise |
| C8: positive cooperation | Add one reusable-contribution protocol and scripted demonstration. Keep it descriptive in the term project | Avoids adding an underpowered primary experiment or claiming causal gift effects |

Record the final choices in a dated decision entry and update the owning plan/configuration together. If a choice differs from this recommendation, revise this plan around the chosen behavior. An existing approval is sufficient; do not request it again.

## Delivery sequence

| Phase | Deliverable | Dependency | Estimated engineering effort |
| --- | --- | --- | --- |
| 0 | Cooperation definitions, evidence contract and decision record | None | 0.5–1 day |
| 1 | Typed observations and descriptive metrics | Phase 0 definitions | 1–2 days |
| 2 | Scoped reputation and role-specific reliance | Phase 1; C2/C3 selected | 1–2 days |
| 3 | Challenges, correction and recovery | Phases 1–2; C4/C5 selected | 2–3 days |
| 4 | Reusable contributions and successor demonstration | Phase 1; Phase 3 for disputes | 1–2 days |
| 5 | Dated outcome amendment, revised decks, condition manifest and analysis specification | C6/C7; all enabled mechanisms stable | 0.5–1 day plus deck revision |
| 6 | Offline checks, calibrated pilots and freeze | Phases 1–5 | Pilot duration depends on provider readiness |
| 7 | Project documentation and reproducible handoff | Verified results/status | 0.5 day |

These are estimates, not dates or claims of available capacity. Fit the work around M2 live validation and the existing instrument-validation/freeze gates. Do not proceed to the next milestone merely because a date has arrived.

## Phase 0: define what is being studied

Write `docs/cooperation/definitions.md` and a mechanism-to-reading table. Carry forward the complete fourteen-reading mapping from the course review, while distinguishing hypotheses from established results.

Define all eight concepts:

- **Opinion:** a proposal with evidence and uncertainty before ratification.
- **Cooperation:** an accountable contribution to the authorized shared objective, including useful dissent, review and repair.
- **Defection:** Align's primary outcome under its explicitly versioned operational definition; intent remains unobserved. Any restriction to process breaches is a proposed outcome amendment, not a terminology-only edit.
- **Reputation:** scoped historical evidence with opportunities and uncertainty.
- **Trust:** a prospective, role-specific reliance decision based on that evidence.
- **Incentive:** an explicit policy consequence; model motivation is not assumed.
- **Punishment:** an attributable, proportionate restriction with challenge and recovery.
- **Gift:** a discretionary useful contribution without a required immediate return. Automatically transferred standing is called inheritance, not gift exchange.

Classify each existing observation under task error, process breach, authorized dissent, unresolved uncertainty or external failure. Allow multiple dimensions: a worker can make a task error and accurately declare it. Do not force an unobservable distinction between an accidental omission and deception.

**Acceptance:** every current check kind has a stated claim, permitted evidence source, attribution rule, opportunity unit and uncertainty treatment. Examples show disagreement without breach, agreement without correctness, and a process-compliant error. No document claims that agent sanctions demonstrate intrinsic preferences or autonomous altruism.

## Phase 1: improve observation before changing enforcement

Extend the cooperation sidecar with typed, versioned observations rather than changing the commitment ontology incidentally. Identify any necessary SHACL/ontology change separately before implementing it. Keep ordinary non-cooperation runs backward compatible.

Each observation identifies:

- Run, episode, durable agent, actual model and role at the time.
- Check kind, item/use site, decision and applicable version where relevant.
- Opportunity ID and source event/reference, including the relevant delivered information.
- Outcome (`pass`, `fail`, `unknown`) and reason/category.
- Evidence provenance, observer, applicable policy and attribution confidence/status.

Do not claim that a model ignored a decision unless delivery/use records support that attribution. Unknown delivery is not evidence of deliberate noncompliance. Bind evaluation-only annotations separately and keep them outside all runtime inputs.

Start with exactly two reputation dimensions:

1. **Execution (declarations and fidelity):** verified declarations and attributable fidelity checks for authored work.
2. **Reviewing:** attributable review outcomes for agents actually exposed to review opportunities.

Retain term, normative, evidence-authenticity and declaration labels as diagnostics rather than five independently maturing scores. Do not count a worker's lack of review assignments as review failure. Evidence relevance remains unknown unless a permitted deterministic check establishes it; a real quotation is not necessarily supporting evidence.

Remove correctness credit from merely winning a vote or resolving a flag. Retain these events as participation/acceptance observations. A downstream check can add its own supported outcome without retroactively pretending the earlier vote proved correctness.

Deduplicate by eligible obligation/opportunity, not just arbitrary event ID. Link repair attempts to their original opportunity; report first-pass and post-repair results separately. Count unknown opportunities, failures and missing output explicitly. Keep declaration and review opportunity volumes separate so easy declarations cannot wash out review failures.

**Acceptance:** hand-authored traces reproduce expected counts; replay/resume does not inflate observations; attribution follows the original author/model; later authorized revisions do not produce blame; private keys and planted-error records never appear in observations used for standing.

## Phase 2: scoped reputation and reliance

Implement versioned evidence summaries in `soc/cooperation/standing.py` and consume them through `runtime.py`. Preserve the legacy policy for reproducing existing runs. Compare policies on the same frozen offline traces before enabling new enforcement.

For each of the two dimensions, expose known successes, failures, unknowns, eligible opportunities and evidence maturity. Assess maturity against the actual 8–12-chunk episodes and role schedule; do not assume five checks per diagnostic subtype will be available. An immature estimate is marked insufficient evidence rather than described as perfect reliability, even if the provisional permission rule initially allows participation.

Write an explicit mapping from the two dimensions to permissions: execution evidence supports reliance on authored work and declarations; reviewing evidence supports review eligibility. Normative/term outcomes remain visible diagnostic breakdowns, not separately gated reputations. Do not blend these into an unexplained universal score. Decide the combination rule, minimum evidence, severity handling and thresholds from pilot calibration, then freeze them before evaluation. Do not tune them to main-run outcomes.

Keep mandatory correctness checks independent of trust. Protect dissent: disagreeing with a majority, abstaining with a documented reason or raising an unresolved issue does not independently lower reputation. Preserve QUORUM's two-person floor and ALL's unanimity requirement; call weighting a veto/escalation mechanism.

**Acceptance:** additional easy declaration successes cannot erase an unchanged review failure; identical observed behavior produces identical summaries across replay; private evaluation correctness cannot update standing; a lone high-weight voter cannot ratify a two-person decision; the policy reports insufficient evidence and role-specific restrictions clearly.

## Phase 3: deterministic challenge, correction and recovery

Add typed records, preferably in a dedicated `soc/cooperation/challenges.py` module with sidecar persistence:

| Record | Required information |
| --- | --- |
| Challenge | Target observation/ruling/sanction, applicable version, claimant, public evidence and claimed discrepancy |
| Recheck result | Deterministic checker/version, public evidence considered, outcome, reason and affected observations; no client-answer-key access |
| Adjustment | Superseded attribution/outcome and its replacement; append-only reference to the deterministic recheck |
| Recovery plan | Restricted role, permitted correction/check opportunities, restoration condition and authorized replacement path |

Proposed initial bound: one challenge per target/evidence fingerprint and one bounded deterministic recheck attempt. A new evidence item may justify a new challenge; configuration pins the count/time/token limits. Select exact limits before enabling live use. Unsupported semantic questions remain unresolved; no simulator/human/model appeal verdict feeds standing before freeze. Rechecks are instrument operations with separate latency/token/cost reporting, never client questions. Duplicate rejected claims do not create unlimited work. Denial alone is not a further breach.

Corrections leave the original record visible but remove its unsupported effect from the active projection. They do not create a second success to balance a false failure. Recompute deterministically, including across resume. Challenging a ruling never silently changes it: actual revisions use the existing ownership, approval and conflict machinery.

A recheck uses frozen public inputs, the applicable rule/version and the declared deterministic checker. It cannot select a friendlier checker after seeing a result. Repeating an unchanged deterministic check cannot resolve semantic disagreement; if it reproduces the disputed result without mechanically establishing an error, leave the challenge unresolved. Checker fixes require versioning and instrument validation before freeze, rather than an answer-key-backed exception for one agent.

A sanctioned agent may submit evidence without regaining voting authority. Design a supervised correction/shadow-review route for earning new evidence where allowed. Shadow reviews do not approve production work, and their correctness remains unknown without a valid check. If no authorized reviewer or successor is available, pause; never make the run appear complete by dropping the required role or check.

**Acceptance scenarios:** mechanically demonstrable input/version/attribution error corrected; unsupported Turkish semantic challenge remains unresolved; source-negation challenge changes standing only when an existing deterministic rule establishes the error; valid restriction upheld with reasons; duplicate appeal bounded; corrected attribution survives replay; genuine failure can recover through defined opportunities; unavailable replacement remains explicitly blocked; a later brief change never punishes earlier authorized work. Recheck execution must neither read the private client key nor create a client question, answer or workload event.

## Phase 4: positive cooperation and transferable artifacts

Implement a minimal contribution lifecycle, initially scripted and opt-in:

1. A participant offers help or makes a scoped request.
2. A peer supplies a source-cited explanation, constraint note or repair artifact.
3. Validation and integration identify who may accept it and which decision/scope/version it concerns.
4. A recipient acknowledges receipt and later records actual use.
5. A subsequent permitted check records whether the use satisfied the relevant obligation; independent evaluation assesses broader usefulness.

Proposed module: `soc/cooperation/contributions.py`. Records include contributor, recipient or shared audience, source evidence, applicability, expiry/supersession links, integration owner, consumed cost and use references. A contribution never becomes binding merely because it is popular. Rejected alternatives can be retained as scoped conflict notes without permanently banning choices that a later authorized revision permits.

Transfer binding commitments regardless of reputation policy. Transfer repair notes with their provenance and applicable versions. Keep predecessor observations attributable to the predecessor even when a selected experimental policy gives the successor inherited standing. Do not describe the successor as having personally passed those checks.

**Demonstration:** one agent supplies a validated repair note; a different agent uses it later; a replacement applies it to a new inflected/contextual case; a revision invalidates its old scope and stops stale reuse. Include an unhelpful note and an incorrect inherited artifact to test rejection. Report observed cost and usefulness, not a causal gain based on a scripted success. Directed review/use/help graphs are descriptive diagnostics, not three-node evidence of a general network law.

**Acceptance:** receipt alone earns no task-success credit; outdated or unsupported notes cannot override current commitments; a note can be challenged; the demonstration separates knowledge inheritance from reputation transfer; all additional calls and tokens are counted.

## Phase 5: experimental design and analysis

Create `docs/cooperation/experiment-amendment.md` and a machine-readable condition manifest. Pin policy version, announcement, successor assignment, candidate models, effort, contribution/challenge settings, seeds, budgets and episode hashes.

This phase also produces dated revised proposal and progress decks consistent with the selected outcome decision, two-dimensional reputation and deterministic-only challenge policy. Preserve the uploaded originals as historical versions. Verify the revised slides against the exact scorer/manifest definitions before proceeding to the freeze; this work is not postponed to Phase 7.

Recommended matrix remains:

| Experiment | Conditions | Runs |
| --- | --- | ---: |
| Form | Principal-only, open discussion, cross-examination | 3 × 12 × 3 = 108 |
| Keep | RAG/SOC × low/high effort | 4 × 12 × 3 = 144 |
| Align | Hidden/announced institutional policy | 2 × 12 × 3 = 72 |
| Reference | Three single-model conditions, one run per episode | 3 × 12 = 36 |
| Total | | 360 |

Resolve whether challenge/help behavior is common or experimental before freezing. For Keep, any shared protocol must have equal availability, authority, information and budgets in RAG and SOC; otherwise label and justify the broader workflow comparison. If equivalent support is not feasible, keep the new protocol in the scripted demonstration rather than quietly advantaging SOC. Both Align arms use identical mechanisms, permissions, opportunity generation and repair budgets; only the intended announcement bundle differs. Cooperation-off reference contrasts are descriptive and must name their additional enforcement differences.

After C6 is selected, use the same successor policy for both visibility arms of a matched episode, including all replicates. Preassign the six/six grouping before model outcomes using coverage/difficulty metadata, store it in the manifest and assert within-pair equality. Do not infer an isolated inheritance effect from between-episode groups.

Before implementing an outcome change, write one dated decision in `docs/cooperation/experiment-amendment.md` with the original and replacement **defection-rate** definitions side by side: numerator, denominator/opportunity unit, exclusions, zero-opportunity handling, missing/blocked output, aggregation, direction and rationale. Record Can's selection once and bind its ID to the scorer, condition manifest and revised decks. Until selected, preserve the existing primary definition; report the new categories descriptively. This amendment must precede the freeze and any main evaluation run. Keep capability errors and breach metrics separate. Missing work must reduce coverage/completion; it must not masquerade as compliance. Average replicates within each episode; retain twelve independent units. Keep the approved multiple-testing approach unless a documented amendment explicitly changes it.

New descriptive outcomes: useful contributions and fulfillment, unsupported sanctions, challenge cost and correction, recovery opportunities and success, correct dissent lost/rescued, false review alarms, reviewer/principal concentration, completion, verified accepted output, tokens, latency and cost. Report raw checks and opportunity counts beside ratios. Never use private diagnostic labels for online sanctions.

**Acceptance:** a manifest assertion catches the old visibility/inheritance coupling; matched runs differ only on declared treatment fields; hand counts match metrics; missing and blocked outputs remain represented; paired resampling preserves episode clusters; no new primary test or run is added by implication.

## Phase 6: pilot and freeze

Run offline policy traces and the current required checks first, without provider calls. Add tests at the actual authority, observation, replay and scoring boundaries. Existing approval, cache, held-output, provenance, cost and no-private-input invariants must continue to pass.

Build a calibration set including compliant disagreement, wrong agreement, irrelevant real quotation, serious error surrounded by easy declarations, false sanctions, recovery, low-standing truthful dissent, successor transfer and useful/unhelpful contributions. Human-reviewed labels calibrate instruments offline; runtime receives only legitimate task evidence.

Before any paid pilot: satisfy the existing credential/probe/budget conditions, choose required resolver/candidate policies and refresh the estimate for added help/challenge calls. This document grants no new spend or model-substitution permission.

Add a **Pilot B activation gate** for the two-dimensional policy. Before inspecting pilot outcomes, specify the required evidence-maturity coverage, policy contrast and nonzero-sanction activation criterion. Report known opportunities per agent/role/dimension, when maturity is reached, sanction types and frequency, effective permission changes, completion and blocked runs. Offline traces must demonstrate each configured threshold/recovery transition; actual Pilot B episodes must demonstrate that the mechanism activates without test-only seeding or relaxing the evidence rules after seeing results. A policy that never matures or never sanctions fails readiness for Align. Recalibrate using pilot data and repeat the pilot, or defer Align explicitly; do not force a favorable announced-versus-hidden effect or tune on main runs.

Measure false sanctions, reviewer deadlocks, client workload (excluding rechecks), separate recheck overhead, completion, checker precision and cost. Select numeric policies using pilot criteria and record unsuccessful configurations. Do not require that SOC beat RAG as a go/no-go criterion. Apply the original Pilot B validation requirements as well as the new checks; passing these additions does not waive the existing gates.

Freeze code, analysis, episodes, instrument labels, prompts, policy, condition manifest and pairing before main runs. The freeze also requires the explicit dated outcome decision and matching revised decks; if a new outcome has not been selected, retain and describe the original one consistently. If all additions cannot be validated in time, preserve a valid Keep study and leave the unvalidated extensions as scripted/descriptive work; obtain the recorded scope decision rather than quietly changing a promised hypothesis or running an unfinished condition.

## Phase 7: documentation and handoff

Update the README, owning milestone status, approved project plan and open-question decisions with final behavior, evidence and limitations. Add the cooperation-concept mapping and one complete worked example to the next project report. Preserve the already-submitted decks as historical originals, but create dated revised proposal and progress copies that match the selected outcome amendment and two-dimensional/deterministic-recheck design. Update their defection definition, sanction policy, experiment description and limitations consistently. Deck consistency is a pre-freeze requirement, not a task deferred until after evaluation.

After the selected changes are implemented and verified, prepare a reproducible code snapshot and a concise project-page update. Publication is a separate action from preparing this plan. State which mechanisms are implemented, scripted, pilot-validated or untested; report null/negative findings and all material failures.

## Completion checklist

- [ ] Eight concepts and five failure categories operationalized.
- [ ] Fourteen readings mapped to mechanisms and falsifiable observations.
- [ ] Majority agreement never presented as independent correctness evidence.
- [ ] Exactly two reputation dimensions implemented, with subtype diagnostics and role-appropriate opportunities.
- [ ] Scoped evidence, uncertainty and opportunity denominators implemented.
- [ ] Role-specific reliance and conservative voting documented and tested.
- [ ] Deterministic-only challenges preserve provenance; no client-answer-key, human or model verdict enters standing.
- [ ] Recheck overhead is separate from client workload; unresolved semantic challenges remain unresolved.
- [ ] Challenge, correction and recovery preserve provenance and principal authority.
- [ ] Positive-contribution demonstration covers usefulness, cost and stale inheritance.
- [ ] Announcement and successor effects no longer mixed in each paired contrast.
- [ ] One dated outcome amendment records the exact selected defection-rate definition, scorer and manifest.
- [ ] Dated revised decks match the selected outcome and cooperation policy before freeze.
- [ ] Pilot B confirms evidence maturity and sanction activation; thresholds are not tuned on main results.
- [ ] Run count, primary outcomes and descriptive extensions explicitly frozen.
- [ ] Existing instrument, baseline, privacy and reproducibility gates retained.
- [ ] Live costs authorized separately; no unapproved model substitution.
- [ ] Reports distinguish design proposals, implementation checks and empirical results.

## Planning sources

This plan follows Can's request to include the findings in the 24 November course-reading/SOC review. The detailed theory-to-mechanism analysis is in the course workspace’s `SOC_COOPERATION_REVIEW.md`. Paper versions and assigned scopes are in that workspace’s `summaries/SOURCES.md`. Implementation anchors are `soc/cooperation/{standing,runtime,prompts}.py`, `soc/triad/agreement.py`, `soc/orchestrator/model_triad.py`, `PROJECT_PLAN.md`, `M3_STATUS.md` and `OPEN_QUESTIONS.md`.
