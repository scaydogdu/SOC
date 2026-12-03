# Open questions for Can

- Which licence should the project use? The repository is hosted at [scaydogdu/SOC](https://github.com/scaydogdu/SOC).
- Confirm the proposed `soc:` vocabulary IRI `https://w3id.org/soc-testbed#`.
- Decide whether to keep SHACL in the write path after reviewing the measured timings.
- Confirm that chunk positions are one-based and that an event at chunk N happens after that chunk. Coverage currently counts uses at or before N on the earlier side and uses after N on the later side. The ledger defaults to `chunk_id_base=1` and pins the selected ID base for each bound episode.
- Confirm whether `Revised` and `Superseded` should differ beyond the event type and allowed replacement states.
- Decide whether to keep Inspect AI's model layer after reviewing the [M1 trial](M1_STATUS.md). Thin clients are the working path.
- Decide whether an episode revision should be able to narrow or widen a decision's scope keys. M1 treats a scope-limited revision as a value change within the existing scope, as specified in the M1 brief.
- Decided by Can on 24 November: keep the toy episode explicitly exempt as a fixture. `brief.yaml` now records `fixture: true`. This exempts configuration preflight only; runtime `must` unknowns are still held and cannot pass final acceptance. Evaluation episodes require approved modal mappings in their public brief.
- Choose the shared meaning-check model from the configured roster before live held resolution, then rerun the cost estimate with that model. `experiment.meaning_model` defaults to `None`; unconfigured resolution publishes `unverified` and makes no model calls. The previous estimate does not include meaning calls.
- Resolve the Gemini 4 Argon rate limit and Gemini 3.8 Flash server errors, then verify both effort levels for each model. The completed preflight and live toy are recorded in the [M1 exit checklist](M1_STATUS.md#m1-exit-checklist).

- Confirm the shared maximum of two repair rounds per chunk and whether to report first-pass violations.
- Decide whether `ALL` should cover only normative force, polarity and numbers. The M2 agreement table currently requires `ALL` for normative meaning.
- Confirm the Align standing analysis and the interpretation of announced rules as possible prompt compliance.
- M3 standing policy: confirm the recent-check window, minimum evidence, relative importance of runtime check kinds, sanction thresholds, lighter-vote multiplier and probation recovery rule. Initial configurable defaults are in `config/m3-cooperation.yaml`; opt-in serial SOC runs enforce them. They remain provisional, not registered settings.
- M3 weighted approval: confirm the opt-in conservative rule in `M3_STATUS.md`: preserve the existing distinct-approver count and additionally require a strict weighted majority. It can veto a quorum but never replace two approvers with one or relax ALL. Numeric standing policy and this rule are provisional, not registered settings.
- M3 prompt treatments: confirm the provisional fixed 1,024-token section budget, padding wording and use of explicit model-to-tokenizer assets. Supply independently validated tokenizer JSON files with provenance and SHA-256 for each executor, successor, peer and reviewer before claiming provider-specific matching or launching Align. The committed BPE is an offline reference fixture only; no provider asset has been substituted.
- M3 automatic replacement: identify authorized replacement candidates for each role, and the policy for a reviewer who loses reviewing permission. Current opt-in runs stop with `cooperation_blocked`; no model is substituted automatically.
- M3 planted errors: use Pilot B natural-error observations to select the share and review the same private plan for every condition. The injector is disabled unless explicitly supplied; there is no default share or automatic error synthesis. Exact span mismatches and ambiguous reversion stop rather than silently changing which arm receives a plant. Authored error-kind labels and their runtime references still need human calibration/review.
- M3 evaluation: calibrate independent source-fidelity/client-preference assessments and judge rubrics before study scoring. The offline pass reports diagnostic verified-correct/total counts, retains missing/unresolved opportunities and keeps affected-use continuity separate from continuity seed diagnostics. It does not define Form's overall quality scale or amend Align's primary defection rate.
- M3 judge calibration: select the versioned minimum pairable-unit count, maximum unknown fraction, calibration categories and author-comparison rule (each judge or pooled). These are required inputs with no defaults. Supply reviewed author labels before claiming a calibrated panel; synthetic agreement tests do not meet Pilot B.
- M3 Form primary contrast: the plan names one Form primary test but contains two triad modes. Select cross-examination versus principal-only, open discussion versus principal-only, or an explicitly specified pooled contrast before freeze; the analysis primitives do not infer this.
- M3 power target: confirm whether "near 80%" refers to unadjusted or Holm-adjusted power. The fixed 2000-study normal-shift check at n=12, effect=0.9 gave 75.75% raw and 59.8% Holm-adjusted focal power. Preserve the fixed design pending an explicit decision; no post-hoc tuning or expanded unit count is authorized.
- M3 analysis: the exit test says label swapping preserves every p-value, but the Form non-inferiority test is one-sided with a fixed margin. Confirm that invariance applies to two-sided paired tests, while non-inferiority is tested with its direction/margin transformed explicitly.
- Confirm the executor successor policy. The plan defaults to the same family’s small model and rotates the family.
- Confirm the number of Pilot B episodes, the main-run host, and whether to register publicly on OSF.

- Confirm how frozen episodes should supply question aliases or a principal fallback for their private preferences. The simulator currently takes an isolated question-to-answer map and an optional trusted fallback callback.

- Reconcile the five open Gemini reservations in the existing campaign against the Google billing console. The operator records confirmed amounts before the roster re-probe.
- Select the final shared Form/Align effort after Pilot A. The prepared M2 smoke conditions retain low effort for the two other modes.

- The continuation approval in `M2_STATUS.md` covers the four prepared M2 conditions, provisional low effort for the two other modes, external toy principal wording and proposed USD 15 incremental budget. Operator reconciliation and passing provider probes remain required before live launch; the existing cap and reservations are unchanged.

The five M2 design decisions approved on 11 November 2026 are recorded in [Section B of the second M0 review](REVIEW_M0_2.md#b-design-questions--decided-by-can-on-11-november-2026).
