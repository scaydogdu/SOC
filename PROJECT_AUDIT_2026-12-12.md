# SOC project audit · 12 December 2026

The ontology and audit are ready for a course presentation using the committed
scripted history. The experiment has working offline tooling and historical
evidence from one live RAG toy. Live SOC acceptance, instrument validation,
the freeze and main runs remain open. The [presentation runbook](docs/ontology-presentation.md)
uses the same public fixture in Apache Jena Fuseki and in the offline report.

| Area | What is verified | What remains |
| --- | --- | --- |
| M0 ledger and authority | M0 is accepted. The event store is append-only, with version and build tracking, hash-chain checks, recorded authority and ballots, and write-path SHACL Core. | Maintain replay and authority coverage as the study advances. [Plan](PROJECT_PLAN.md) · [M0](M0_STATUS.md) |
| M1 providers and baseline | The historical roster has 14 passing probes, two failed and two skipped. A live OpenAI RAG toy covered four chunks. Its socket-disabled replay still matches six saved artifacts byte for byte. | Reconcile Gemini billing before a paid re-probe. Provider selection, check coverage and retrieval must pass live acceptance. [M1](M1_STATUS.md) · [Live brief](CODEX_BRIEF_M2_LIVE.md) |
| M2 SOC lifecycle | Scripted scenarios exercise the three discussion modes, evidence and voting, handover, revision impact, repair, and refusal on held findings. | Live SOC acceptance remains open. The four Pilot A evidence CSVs have headers only. [M2](M2_STATUS.md) · [Pilot A](docs/pilot-a/README.md) |
| M3 cooperation | Execution and reviewing standing, scoped sanctions, matched successor policies and bounded review recovery have offline tests. Prompt count archives can be prepared and pinned. | Actual provider parity and sufficient opportunities to observe sanctions in Pilot B. [M3](M3_STATUS.md) · [Provider counts](docs/provider-counts.md) |
| Content and privacy | All 15 sealed drafts validate. They contain 1,449 disjoint source sentence IDs and 553 seed proposals. Private preferences, expected answers and affected sets are stored outside the public checkout. The tracked-file check is green. | All 15 await author review and the independent pre-check. Calibration labels and reviewed pilot inputs are still needed. [Draft inventory](data/drafts/VALIDATION_2026-12-11.json) · [Author workflow](docs/author-review.md) |
| Scoring and analysis | Offline all-seed scoring, blind panel inputs, calibration diagnostics and the paired analysis driver exist. The code aggregates replicates at the episode level and applies the three-test correction. | Instrument thresholds, author agreement and measured Pilot B evidence. The 12-episode design is powered for large effects, about 76% unadjusted and 60% after Holm at dz = 0.9 under the documented simulation. [Plan](PROJECT_PLAN.md) · [Analysis](docs/analysis-counts.md) |
| Spend and operations | The local spend ledger records a $40 cap, $0.1193114 settled and $34.9568 held across five Gemini reservations. | Can needs confirmed billed amounts and the paid-run approvals. Reservations do not establish billed amounts. [Completion status](COMPLETION_STATUS.md) |
| Freeze and release | The plan requires a manifest, tag, OSF registration and a runner that refuses mismatched inputs. | The current campaign launcher validates the public episode and model configuration. It does not check a freeze manifest or consume the draft's `launchable` flag. Operators must treat those drafts as review material until the study gates pass. [Launcher](soc/orchestrator/live.py) · [Plan](PROJECT_PLAN.md) |

## Ontology and the presentation

- **Vocabulary.** The registered namespace resolves to the published vocabulary
  and reference. The Turtle graph contains 475 triples, including 29 classes,
  28 object properties and 64 datatype properties. SOC describes commitments,
  versions, approvals, evidence and gate events and reuses PROV-O to connect
  entities, activities and agents. [Turtle](soc/ledger/schema/ontology.ttl) ·
  [Published namespace](https://w3id.org/soc-testbed/)
- **RDF export.** The public history fixture has 1,471 quads in 21 populated
  named graphs. Per-event graphs preserve history. The derived graph
  reconciles validity intervals. The shadow gate holds recorded targets apart
  from primitive inputs. One dataset per run avoids clashes between
  operation-local identifiers. [TriG fixture](docs/examples/semantic-history.trig) ·
  [Exporter](analysis/semantic/data.py)
- **SPARQL and SHACL.** Fuseki 6.3.0 returned the same bindings as RDFLib and
  the Python comparison for all 12 competency queries on the demo history.
  Three of the 12 have empty answers on this fixture. The five shadow-gate
  comparisons and both SHACL validators were rechecked offline. The runtime
  schema defines 20 SHACL Core node shapes. The analysis schema defines 13
  node shapes, including 10 SPARQL constraints. The fault matrix distinguishes
  12 recorded-ledger representations from six RDF-export-only cases.
  [Report](docs/examples/semantic-presentation.html) ·
  [Evidence JSON](docs/examples/semantic-audit.json)
- **What the gate evidence covers.** The curated set has 41 agreements across
  11 histories, including 14 stale checks, 20 structural blocks and one
  refusal driven by text input. The retained suite has 572 agreements across
  99 histories, including eight stale checks, 13 structural blocks and 347
  text-input refusals. The populations can overlap. These are scripted
  comparisons. Turkish text findings after held mapping are inputs to the
  shadow gate. [Corpus](docs/reference/semantic-corpus-evidence.json)
- **Inference limitation.** RDFS closure on the audited view classifies 13
  nodes as `soc:ChunkBuild` where the source explicitly types three. The
  `soc:chunkId` domain is `soc:ChunkBuild`, but the exporter also uses that
  predicate on source chunks and gates. Reconcile shared-property domains
  and test class counts before enabling entailment. The demo uses explicit
  facts and interval queries. [Vocabulary](soc/ledger/schema/ontology.ttl) ·
  [Exporter](analysis/semantic/data.py)
- **Demo verification.** The tab displayed the three version intervals and
  two `prov:wasRevisionOf` edges. The endpoint preserved 21 named graphs,
  listened on loopback, refused updates (405) and disabled federated
  `SERVICE` queries (422). Java and Fuseki are presentation tools. The
  existing Python gate and SHACL test path provide the validation evidence.
  [Launcher](scripts/fuseki-demo) · [Apache Fuseki documentation](https://jena.apache.org/documentation/fuseki2/)

## Priorities

1. Present one decision from approval and evidence through handover, revision
   and stale-build diagnosis. Show the missing-quote SHACL example and keep
   long fault and timing tables in reserve.
2. For the study, finish episode review and the paid-run prerequisites, then
   collect Pilot A and Pilot B evidence. Use the existing acceptance checks to
   evaluate readiness.
3. Before main runs, implement and exercise the registered manifest lock. If
   the ontology will be used with RDFS or OWL inference, resolve the shared
   predicate domains and verify them under the intended entailment regime.

## Verification

`./scripts/check` passed with 694 tests and three live tests deselected. Every
configured branch floor passed, including semantic analysis at 94.7% and the
ledger at 91.9%. The check also passed formatting, types, the private-content
guard and the runtime import boundary. The four saved query results were
reviewed against the public history, including the browser execution of the
version timeline. The SPARQL endpoint test compared all 12 competency questions
against both reference implementations.
