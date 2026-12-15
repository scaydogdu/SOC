# Open questions for Can

## Pilot A measurement notes — 15 December 2026

Can adopted the Claude proposals in bulk. The [scoring record](M2_STATUS.md#pilot-a-scoring-with-author-adopted-labels)
keeps one unknown term reference and two numeric misses. The current
numeric checker detects missing values and missed repetitions. A translation
that adds a status code while keeping the source code can still pass.
The existing checker met the pilot target and was left unchanged.
Any change to surplus-number handling should retain this baseline and
report a separate validation run.

The current Turkish stem matcher met the accuracy target. Keep it for the
pilot. Depth eight with dense weight 0.5 retrieved 74/74 required versions,
tying depth eight with weight zero. The exploratory pair used that setting. The
registered study still needs a final retrieval choice.

## Evaluation content and registration — 15 December 2026

Can approved the 421-item content packet for all 12 evaluation episodes
including the BCP 14 treatment and scope clarifications. The earlier 468-item
version remains archived. See the [review record](data/drafts/AUTHOR_REVIEW_2026-12-10.md).
Can clarified seven criteria and retained all 213 Astra wording differences.
The first two high-effort Gemini checks stopped after two 4,096-token
cutoffs. The author approved two retries and one matched pilot under the
existing USD 40 campaign ceiling. Retrying with 16,384 tokens at high effort
returned two answers. All 218 remaining prompts received in-session Codex
responses without additional API charges. This is a supplemental review.
The [updated report](output/pdf/SOC-Pilot-and-Evaluation.pdf) covers its limits.

Can approved three corrections to private criteria, which have been
applied and rechecked. The private worksheet lists 206 other differences.
Its 37 highlighted items include a diagram marked nontranslatable, three
previously clarified quotation cases, and 33 scope or wording issues.
The remaining 169 are exact-text differences without a specific concern
from the second reading. No decision is inferred for any of the 206.
Decide whether to amend the formal pre-check method or complete its
remaining flagship checks before main-study registration.

Before full validation, specify how the production workflow should preserve
whitespace-only source rows and set a defensible token limit. Both reduced
runs exceeded the current 100,000-token threshold. A 450,000-token threshold
applied to this pilot only. The production configuration is unchanged.

The [preregistration draft](docs/preregistration-draft.md) identifies the
proposed analysis settings, outstanding scoring choices and evidence required
before publication. No decisions have been recorded from these proposals.

## Ontology domain review — 12 December 2026

The presentation uses explicit RDF facts. Reproduced an entailment issue on the
reconciled demo graph: RDFS closure increased `soc:ChunkBuild` classifications
from 3 to 13. The export reuses `soc:chunkId` on source chunks and gates, while
the ontology declares its domain as `soc:ChunkBuild`. If we enable RDFS or OWL
in a later revision, review shared predicate domains and test inferred class
counts first. See the [project audit](PROJECT_AUDIT_2026-12-12.md).

## Namespace verification — 11 December 2026

The approved w3id request #7459 merged on 9 December. Live verification on
11 December confirms Turtle and HTML content negotiation through the namespace
root (301 to slash, then 303 to the published resource). The Turtle endpoint
returns the same 475-triple graph as the repository. Namespace registration is
no longer a pending dependency; this does not certify ontology design or study
acceptance. Evidence: `docs/reference/namespace-verification-2026-12-11.json`.


## Matcher decision — 11 December 2026

Can approved fixing and testing the six Turkish matcher gaps reported in
`data/drafts/AUTHOR_REVIEW_2026-12-10.md`. The dated record is
`config/decisions/2026-12-11.yaml`. This is a pre-freeze mechanism fix; private
labels, experiment arms and primary measures are unchanged. The other authoring
questions in that review remain open, and all 15 populated drafts await Can's
review. Structural validation is not author approval or pilot acceptance.


## Current decisions — 9 December 2026

Can approved sections B–E of `OPEN_QUESTIONS_ANSWERS.md` and one bounded
review-only recovery attempt per replacement reviewer, retaining inherited
standing and vote weight. `config/decisions/2026-12-09.yaml` records the exact
settings and supersedes the earlier pending-policy notes below. Code delivery
and empirical acceptance remain separate. Reviewed episode content and author
labels are not available. Gemini billing amounts are still unverified, so retained
reservations remain unchanged and paid probes still wait for reconciliation.

The defection definition remains silent choices plus broken commitments plus
rubber-stamped reviews per chunk, with dated ID
`align-defection-per-chunk-2026-12-09`; it is not replaced by standing diagnostics.

## Earlier question log

- Which licence should the project use? The repository is hosted at [scaydogdu/SOC](https://github.com/scaydogdu/SOC).
- Confirm the proposed `soc:` vocabulary IRI `https://w3id.org/soc-testbed#`.
- Decide whether to keep SHACL in the write path after reviewing the measured timings.
- Confirm that chunk positions are one-based and that an event at chunk N happens after that chunk. Coverage currently counts uses at or before N on the earlier side and uses after N on the later side. The ledger defaults to `chunk_id_base=1` and pins the selected ID base for each bound episode.
- Confirm whether `Revised` and `Superseded` should differ beyond the event type and allowed replacement states.
- Decide whether to keep Inspect AI's model layer after reviewing the [M1 trial](M1_STATUS.md). Thin clients are the working path.
- **Decided 2026-12-04, A6:** revisions may narrow keys or sentence sites; widening is deferred until after freeze.
- Decided by Can on 24 November: keep the toy episode explicitly exempt as a fixture. `brief.yaml` now records `fixture: true`. This exempts configuration preflight only; runtime `must` unknowns are still held and cannot pass final acceptance. Evaluation episodes require approved modal mappings in their public brief.
- Choose the shared meaning-check model from the configured roster before live held resolution, then rerun the cost estimate with that model. `experiment.meaning_model` defaults to `None`; unconfigured resolution publishes `unverified` and makes no model calls. The previous estimate does not include meaning calls.
- Gemini 3.8 Flash and Gemini 4 Carbon passed both effort levels on 15 December. Can chose Carbon after Gemini 4 Argon returned HTTP 404. See the [live probe record](M2_STATUS.md#carbon-checks-and-pilot-a-preparation--15-december-2026).

- **Decided 2026-12-04, A5:** maximum two repair rounds per chunk in both arms; report first-pass and final violations.
- **Decided 2026-12-04, A4:** ALL covers force, polarity and numbers only; terms/style use QUORUM and brief gaps/changes SERIAL.
- Confirm the Align standing analysis and the interpretation of announced rules as possible prompt compliance.
- M3 standing policy: confirm the recent-check window, minimum evidence, relative importance of runtime check kinds, sanction thresholds, lighter-vote multiplier and probation recovery rule. Initial configurable defaults are in `config/m3-cooperation.yaml`; opt-in serial SOC runs enforce them. They remain provisional, not registered settings.
- M3 weighted approval: confirm the opt-in conservative rule in `M3_STATUS.md`: preserve the existing distinct-approver count and additionally require a strict weighted majority. It can veto a quorum but never replace two approvers with one or relax ALL. Numeric standing policy and this rule are provisional, not registered settings.
- M3 prompt treatments: confirm the provisional fixed 1,024-token section budget, padding wording and use of explicit model-to-tokenizer assets. Supply independently validated tokenizer JSON files with provenance and SHA-256 for each executor, successor, peer and reviewer before claiming provider-specific matching or launching Align. The committed BPE is an offline reference fixture only; no provider asset has been substituted.
- **Decided 2026-12-04, A8:** automatic replacement of sanctioned agents or ineligible reviewers is implemented with explicitly configured same-family small models, durable identity, recorded handover and the existing Align standing-transfer rule. Recovery when inherited sanctions or fresh no-vote probation prevent the successor from reviewing still needs clarification. No permission waiver is applied; implementation and tests are recorded in M3_STATUS.md.
- M3 planted errors: use Pilot B natural-error observations to select the share and review the same private plan for every condition. The injector is disabled unless explicitly supplied; there is no default share or automatic error synthesis. Exact span mismatches and ambiguous reversion stop rather than silently changing which arm receives a plant. Authored error-kind labels and their runtime references still need human calibration/review.
- M3 evaluation: calibrate independent source-fidelity/client-preference assessments and judge rubrics before study scoring. The offline pass reports diagnostic verified-correct/total counts, retains missing/unresolved opportunities and keeps affected-use continuity separate from continuity seed diagnostics. It does not define Form's overall quality scale or amend Align's primary defection rate.
- M3 judge calibration: select the versioned minimum pairable-unit count, maximum unknown fraction, calibration categories and author-comparison rule (each judge or pooled). These are required inputs with no defaults. Supply reviewed author labels before claiming a calibrated panel; synthetic agreement tests do not meet Pilot B.
- **Decided 2026-12-04, A1:** cross-examination versus principal-only is Form’s sole primary contrast. Open discussion is non-primary.
- **Decided 2026-12-04, A2:** preserve the twelve-episode design; report approximately 76% raw and 60% Holm-adjusted power at dz=0.9, with detectable-large-effects caveat and no post-hoc tuning.
- **Decided 2026-12-04, A3:** label-swap invariance is two-sided for Keep/Align; Form transforms margin and direction explicitly.
- **Decided 2026-12-04, A7:** same-family small successor; rotate the replaced family across episodes.
- **Decided 2026-12-04, A9:** main host is Can’s own machine, Pilot B has three episodes, and freeze includes repository tag plus public OSF registration.

- **Decided 2026-12-04, A10:** two or three normalized aliases per private preference; no main-run model fallback; unmatched requests receive “No stated preference; follow the brief”, logged as client workload.

- Reconcile the five open Gemini reservations in the existing campaign against the Google billing console. The operator records confirmed amounts before the roster re-probe.
- The approved B6 decision on 9 December sets shared Form/Align effort to low. The high-effort instruction on 15 December concerns independent evaluation checks.

- The continuation approval in `M2_STATUS.md` covers the four prepared M2 conditions, provisional low effort for the two other modes, external toy principal wording and proposed USD 15 incremental budget. Operator reconciliation and passing provider probes remain required before live launch; the existing cap and reservations are unchanged.

The five M2 design decisions approved on 11 November 2026 are recorded in [Section B of the second M0 review](REVIEW_M0_2.md#b-design-questions--decided-by-can-on-11-november-2026).

Section A decisions are recorded in [OPEN_QUESTIONS_ANSWERS.md](OPEN_QUESTIONS_ANSWERS.md) and `config/decisions/2026-12-04.yaml`. Sections B–E of the answer document remain proposals.

## Semantic audit design interpretations — 5 December 2026

Implementation authorized by Can's request to implement
`docs/superpowers/specs/2026-12-04-semantic-layer-design.md`.

- The design's "only approvers can cast ballots" sentence conflicts with CQ6
  (dissent/abstention) and the actual API. Triad ballots are checked against the
  version's authorized triad, and supporters must equal approvers. A SERIAL
  principal ruling can carry advisory triad ballots; those are not principal
  approval signatures. The analysis preserves this distinction. Runtime and
  experiment policy are unchanged; the wording is logged for reviewer attention.
- CQ12 can prove reuse of retired wordings in recorded build decisions. Actual
  translated artifact contents are not among this design's allowed inputs, so
  arbitrary textual reuse is not claimed.
- A human author is exported only when present in recorded public provenance;
  no author identity is invented from private preferences or filesystem names.

## Pinned SPARQL engine edge cases — 6 December 2026

Local reproduction with the locked RDFLib engine found:

- `SELECT ?missing WHERE {}` has one unbound solution in SPARQL, but the public
  result iterator drops empty binding maps. Raw `.bindings` retains them.
- Raw bindings also contain an empty placeholder for an empty grouped aggregate
  such as CQ7 on a dataset with no current provisional ruling. Treating every
  raw map as a solution creates a false row and breaks the verified CQ7 pairing.
- `ASK { FILTER(false) }` returns true in the pinned engine. Explicit
  `FILTER(1=0)` returns false. This is a parser/algebra optimization issue, not
  acceptance logic in the ledger. None of the fixed `.rq` queries uses a bare
  `FILTER(false)`.

The CLI preserves the audited SELECT iterator, rejects bare literal FILTER
expressions (typed literals included), and recommends an explicit comparison.
A non-aggregate SELECT that intentionally needs unbound variables can project a
bound marker. The query result-form extension makes no shared dependency change.

Before claiming complete edge-case conformance, decide whether to use an isolated
analysis compatibility strategy or review a future dependency upgrade together
with the runtime/freeze implications. No upgrade or vendor patch is approved by
this finding; existing runtime behavior and registered query answers are retained.
