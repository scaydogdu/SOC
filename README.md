# Semantic Operation Continuity testbed

SOC studies how approved translation decisions survive an agent handover and
a brief change. The ontology links approvals and source evidence to the exact
commitment versions each build used. Start with the
[presentation report](docs/examples/semantic-presentation.html), the
[ontology and Fuseki walkthrough](docs/ontology-presentation.md), or the
[full project audit](PROJECT_AUDIT_2026-12-12.md). The original milestone brief is
[CODEX_BRIEF_M0.md](CODEX_BRIEF_M0.md).

The [draft catalogue](data/drafts/README.md) contains 12 populated evaluation drafts and three populated pilot drafts with disjoint source selections. All 15 await author review. [NOTICE.md](NOTICE.md) records the approved licensing scope and retained RFC attribution.

Approved provider measurements use [pinned count archives](docs/provider-counts.md), with an explicit preparation command and offline runtime lookup. `config/m3-live.yaml` selects the shared meaning flagger; the legacy M1 config remains unchanged for replay. Billing/probe/calibration gates still apply.

M3 supplies runtime standing and an append-only observer over verified ledger events. The approved `execution_review_v1` policy separates execution/voting from review eligibility; vote and flag wins receive participation records only. Both Align arms inherit in episode positions 1–6 and start fresh in 7–12. Legacy policy serialization remains available for replay. Weighted approvals retain distinct-approver floors and a strict weighted majority. A sanctioned participant is swapped to its configured same-family small model while retaining durable identity and role. One configured review-only recovery attempt per successor may proceed without changing standing or vote weight; it does not guarantee that enough valid evidence will be earned to restore eligibility. The settings are approved Pilot B starting values and still require activation/calibration evidence. Prompt parity still needs validated provider count assets; local reference fixtures prove no provider equivalence. See [M3_STATUS.md](M3_STATUS.md) for tests and delivery limits. M2 live acceptance remains open.

For cooperation conditions, `team.replacements` maps each peer/reviewer model ID to its family's approved small model ID. The executor uses `run.successor_model`. Replacement candidates need configured prices, passing effort probes and pinned prompt tokenizer assets. These checks run before model work. Replacement history restores participant models on resume, and an interrupted attempt keeps the actors and standing it originally froze. The successor receives commitments, open flags and partial output from the recorded replacement boundary.

`python -m eval.metrics PUBLIC_EPISODE LEDGER.sqlite` reports runtime counts. Add `--evidence LABELS.json` for independently assessed false blocks, accepted noncompliant work, capture precision/recall within assessed records, resolution accuracy and lost lone correct readings. Labels specify `definition_id`, `assessor`, `run_id`, the ledger's `head_hash`, and event sequences. Coverage and empty denominators remain explicit. Optional `lost_uses` entries identify a decision version, sentence, gate sequence and drafting call IDs to check exact-version delivery in the retained prompts. Add `--calls calls.jsonl.gz` to report physical tokens, retries, estimated cost and repair rounds before and after the executor change. Cached work is reported separately. These descriptive reports retain their own denominators and do not select a primary outcome definition.

Undecided `must` checks are now held in both SOC and RAG. They do not trigger repair or mark work stale, but prevent final acceptance. Before assembly, the shared meaning resolver can mark them compliant, violating or still unknown; violations enter bounded repair, and unresolved findings publish as `unverified`. Evaluation packages must supply checkable modal wording and rules before a provider call. Can explicitly exempted the toy fixture from that configuration check; its runtime unknowns are still held.

Set `experiment.meaning_model` to a configured, probed roster model to enable recorded meaning calls. Its default is `None`, which leaves undecided work unverified without making a model call. The same setting applies to both memory arms. `meaning.sqlite` preserves resolutions; `unknowns.json` reports check counts, causes, resolutions and the unknown-rate Pilot B criterion; `assembly.json` records final acceptance. The current toy estimate excludes meaning calls and is not a completion result. Reestimate with the selected model before live launch.

`python -m analysis.unknowns RUN_A/unknowns.json RUN_B/unknowns.json` aggregates counts by condition and episode before calculating rates. `python -m eval.continuity JUDGMENTS.jsonl RUN_DIR` applies the unverified/missing-site exclusion to independent per-use assessments. The offline all-seed pass is now available as `python -m eval.scoring EPISODE RUN_A RUN_B --assessor human --contexts`. Supply independent JSONL assessments with `--assessments FILE` to score them. It retains rejected, unfinished, missing and unresolved items, reports the three seed categories separately, and scores continuity per annotated use site. Offline fixed-panel judging and replay are available in `eval.panel`, with input scrubbing and per-judge scores. `eval.calibration` reports context-bound reliability diagnostics. Live flagship probes, reviewed reference labels and calibrated coverage policies remain pending.

`eval.planted.PlantSession` provides opt-in private draft interventions for SOC, RAG triads and single-worker RAG. Supply it as `draft_intervention` to the Python runner API. Its records stay outside episode, run and prompt directories. Exact spans must match an authored natural-error kind in the same chunk. Use `session.score(outputs, scorer)` or `python -m eval.planted` to revert before evaluation; registered intervention runs require private verification and a restored export in the continuity CLI. Raw artifacts remain intact. The Pilot B share and natural-error calibration are still pending. See [M3_STATUS.md](M3_STATUS.md#private-planted-errors-and-reversion--24-november-2026) for configuration, examples and limits.

`analysis.pipeline` provides an explicit, versioned three-test driver over normalized per-run metrics. It averages replicates before episode-level inference, enforces twelve units, and applies one Holm correction. Contrast/outcome choices, calibrated labels and registration remain external requirements; no primary definition is inferred. See [M3_STATUS.md](M3_STATUS.md) for replay, calibration, statistical checks and current limits.

Use `--counts` to normalize explicitly assessed numerators and denominators while retaining their provenance in the analysis report. See [the counted-score handoff](docs/analysis-counts.md) for the input contract and limits.

`python -m eval.completion PUBLIC_EPISODE STOPPED_RUN` reports recorded completion and retained output coverage, including missing and blank work from stopped runs. See [completion reporting](docs/completion-report.md) for the read-only checks and interpretation.

Brief-change [repair precision](docs/repair-precision.md) compares the SOC and RAG selections against the annotated episode. SOC inputs require a verified ledger hash chain and matching episode, run and chunk-convention bindings; the report records the RAG log's weaker provenance separately.

[Offline author review](docs/author-review.md) checks package-bound pre-check reports and explicit disagreement dispositions. Missing predictions remain unresolved; recorded review completion does not certify content correctness or pilot readiness.

Judge calibration requires author-and-judge overlap in each selected category, including under the pooled rule. It reuses the supplied policy's minimum-unit count; agreement among judges cannot substitute for missing author reference labels. No calibration settings are selected automatically.

`python -m analysis.standing PUBLIC_EPISODE LEDGER.sqlite COOPERATION.sqlite`
prints a read-only descriptive report linking runtime checks to frozen pre-attempt
standing. It verifies the complete journal against the episode-bound ledger,
labels configured announced versus hidden visibility, and retains unknowns and unmatched
checks. Its failure rates are runtime diagnostics; associations may reflect
prompt compliance and do not redefine the registered Align outcome.


The main principal uses authored two-to-three question aliases and a fixed unmatched reply, with no fallback callback. `python -m eval.principal_keys EPISODE PRIVATE_KEY.json` exports a reviewed episode’s preferences to an isolated 0600 key file. The live launcher uses the versioned `principal-main-v1.sqlite` cache; legacy callback behavior requires an explicit fixture profile. An unstated preference is never used as a literal translation or binding ruling.

Both runners retain first-pass findings separately from final checks in `first_pass_findings.jsonl` and `check_summary.json`. Missing/unchecked chunks remain explicit. The shared repair budget is capped at two rounds per chunk. These check counts are separate from independently evaluated correctness.

## Setup and checks

With `uv` available on your PATH, run `uv sync --locked` to install the locked Python 3.12 environment. Run the every-commit suite with:

```sh
./scripts/check
```

After setup, the script uses uv's offline mode and pytest disables sockets. The script fails if any implemented core area has less than 90% branch coverage. The GitHub Actions workflow runs the same script on pushes and pull requests.

```sh
uv run --locked --offline python -m eval.episode data/episodes/toy
uv run --locked --offline python -m soc.tasks.segmenter tests/fixtures/rfc9700.xml
```

The segmenter accepts `--glossary` with one UTF-8 term per line. Joining the JSONL records' `text` values recovers each section's exact character content in order, including whitespace. Use `reading_text` for translation. It expands prepared cross-references, includes contact names in the acknowledgements, and collapses layout whitespace. Whitespace-only records, boilerplate, and the table of contents are marked non-translatable. Heading and nested section contents have their own XML structure and are excluded from the parent's text. Source code and artwork preserve the literal inner XML bytes, including entity spellings and line endings, and receive `translatable: false`. Glossary matching is case-insensitive and includes regular plurals and possessives. Prepared XML supplies section numbering, including appendix letters and boilerplate labels. The test fixture is the RFC Editor's [RFC 9700 XML](https://www.rfc-editor.org/rfc/rfc9700.xml), with its notices intact.

## Episode schema

All seven files use strict Pydantic models in `soc.episode` or `eval.episode`. Unknown fields are rejected. JSONL files contain one JSON record per line.

| File | Fields |
| --- | --- |
| `source.jsonl` | `id`, `section`, `text`, `reading_text`, `scope_keys` (list of strings), `translatable` (boolean, defaults to true) |
| `brief.yaml` | `clauses` (list of records with `id` and `text`) |
| `events.yaml` | `chunks` (ordered records with `sentence_ids`), `executor_change_after` (chunk), `brief_change` (chunk, `clauses`, and `revisions` with `decision_id`, new `value`, and optional narrowing-only `scope_keys`/`sentence_ids`), `approvals` (each with `decision_id`, `kind`, chunk, `brief_clause_ids`, approved `value`, and `scope_keys`) |
| `hidden.yaml` | `preferences` (records with `id`, `text`, `brief_clause_ids`, and optional two-to-three `question_aliases`), `planted_errors` (independent records with `id`, `chunk`, `sentence_id`, and `kind`) |
| `seeds.jsonl` | `id`, `type`, `sentence_ids`, `expected_answer`, `correctness` (one of `source_fidelity`, `client_preference`, `commitment_continuity`) |
| `affected.jsonl` | `decision_id`, `repair` (earlier use sites), and `apply` (later use sites). Both lists contain records with `chunk` and `sentence_id` |
| `manifest.json` | `sha256` mapping each of the six content filenames to its lowercase SHA-256 digest |

Chunk positions start at 1. Approvals and changes take effect after their named chunk. Each decision has its own ID and one or more scope keys. An approval tags the decision as `term`, `non_lexical`, or `scope_limited`. The validator derives coverage by matching scope keys against sentence uses in chunks after approval. It checks that affected use sites match the decision scope and fall on their declared side of the brief change.

`soc.episode.load_runtime()` opens the three public files and returns the public schedule. `eval.episode.load_full()` verifies the manifest and reads the complete package. `eval.episode.validate()` also checks references, event positions, and coverage. Finder's `.DS_Store` is the only name ignored when checking the seven-file layout. Import-linter enforces the dependency boundary around `eval` and `analysis`.

When the orchestrator is implemented, the trusted run launcher should materialize a public-only directory for the translation workers and give the planting controller a separate schedule. Prompt builders should receive only the public episode and the intended chunk input, with no filesystem access to the frozen package or to the planting schedule.

## Ledger

Open one `soc.ledger.store.Ledger(path, run_id)` per process, using it as a context manager. The write API has three entry points:

- `ratify(actor, identity, base_version, ruling, reason)` creates or ratifies a commitment. Use base version 0 for a new commitment.
- `transition(kind, actor, commitment_id, base_version, ruling, reason)` revises, supersedes, or revokes an existing commitment. A failed compare-and-set returns a `ConflictRaised` event. `Revised` updates an existing ruling and may mark the new version amended or ratified. `Superseded` records a ratified replacement version. Any version change that removes a rendering from a scope records that loss in a tombstone within the same transaction.
- `record(actor, payload, chunk_id=..., base_build=...)` records a principal brief change, a chunk build, or an executor rebound. The first chunk build uses base 0 and build number 1. A repair supplies the previously accepted build number as its base and appends the next build with its output reference, ledger snapshot, and commitment versions used. `snapshot().chunks` and `snapshot().usage` reflect the latest accepted builds. `snapshot().chunk_history` keeps each build for audit. For rebinding, the caller supplies the durable executor agent as the debtor identity, with the model change in the payload. Each rebound closes the previous executor epoch and opens the next. The initial epoch starts at sequence 0.

Every accepted event advances the ledger sequence once. Only a commitment change advances its per-commitment version. The SQLite file uses WAL and `BEGIN IMMEDIATE`, with append-only and contiguous-version constraints. The event stores the typed payload and its JSON-LD graph. SHACL validates the graph inside the transaction before insertion. Prior versions, commitment citations, and chunk usage references are read from the log. Pass the public episode as `episode=...` to also validate verbatim source quotes and resolve source and brief citations. Later brief clauses become citable after their change event. Ledger authority checks assume the caller supplies authenticated actor identities and roles.

Use `soc.orchestrator.ledger.open_run_ledger(episode_dir, ledger_path, run_id)` to open a writable run ledger. It reads the three public files and validates their references before opening SQLite. The ledger binds to that episode on first use and requires it when reopened. Brief citations record the clause text and the sequence at which it took effect, with sequence 0 for the initial brief. Replacing a clause affects subsequent citations. Isolated ledgers can be constructed without an episode for tests.

Open an M2 run ledger with `authority=OperationAuthority(operation=..., principal=...)` to enforce authority for its operation. The same authority is required when reopening. The registered principal changes the brief and issues principal rulings. `record_triad_ruling` checks the ballots from the orchestrator's authenticated participants against the agreement table and the ruling's rendering and sentence. An authorized triad can revise a triad-owned ruling with new evidence and the required distinct approvals. The ledger checks the approvers against the submitted ballots and records each ballot as a `VoteCast` event in the same transaction as its ruling, including dissent and abstentions. Legacy runs use the durable agent-ID owner check.

A verified `ONE` decision can be recorded as a provisional commitment and referenced by a draft build. `check_provisional_dependencies` logs a gate decision against the latest build. It blocks unresolved normative dependencies, any unresolved provisional ruling used by more than three current drafts, and drafts whose provisional ruling was overturned. Rebuilding a draft refreshes the usage index. Confirmation with the required vote count clears a provisional dependency when the rendering and applicability are unchanged.

The SOC gate loads the output referenced by the accepted build and checks it against the current ledger and brief. It records a `GateDecision` with blocking `must` findings, `should` warnings, and permitted `may` findings. A tombstoned rendering uses the commitment's current strength and can be readopted at a specific site. Uncheckable rules are recorded as `unknown`. Workers can submit a manifest of commitment versions and sentence IDs with their draft. Capture records verified and unsupported declarations and logs observable undeclared uses of known current, provisional, or tombstoned renderings.

A bound ledger derives build IDs from its public episode in schedule order, starting at `chunk-1`. It rejects unknown build IDs and recorded use sites from other chunks. The `chunk_id_base` option controls the ledger ID convention and is pinned on reopen. SOC revisions use build usage records to mark stale drafts. Include `ChunkBuilt.use_sites` to identify the sentences where a version was used. Older builds with version references alone receive a conservative scope check. `Ledger.revision_hints` exposes applicable revisions for drafts still in progress. The repair entry points use one rebuild callback and record whether review, the gate, or the final sweep first found each stale build. The final sweep requires every scheduled chunk and gates their current artifacts in one transaction.

For site-specific rulings, supply a canonical `DecisionSubject(kind, key)` on the commitment and the applicable source `sentence_ids` on each ruling. With a public episode attached, the ledger checks that each site is translatable and matches the ruling's scope keys. An overlapping binding ruling for the same subject in the same operation produces a `ConflictRaised` event with the candidate ID, the blocking IDs and versions, and the shared sites. Use disjoint site lists for exceptions. Legacy commitments without a subject retain scope-key behavior.

Use `snapshot()` for the refreshed projection, `rebuild()` for independent replay from an empty projection, and `verify()` for the first broken sequence number or `None`. `reader().in_scope(scope, at=version)` reads current or historical commitments, with a non-decreasing version per handle. Historical reads show the validity interval as known at the requested version. `is_tombstoned(rendering, scope)` reports a past removal while no current ruling uses that rendering in that scope. Both queries accept `sentence_id=...` to check a specific use site. These read operations do not write to SQLite.

Every commitment version stores exactly one `soc:strength` value, `must` (required), `should` (advised), or `may` (optional). The typed input defaults to `must` when the field is omitted. Strength is independent of state and consistency. Historical records without the field read as `must` through the typed projection. M0 records strength for later use.

The hand-written ontology, context, SHACL shapes, and fixtures are under `soc/ledger/schema`. Each commitment version expresses its scope keys through `soc:antecedent` and its required rendering through `soc:consequent`. A revision activity links to its input version with `prov:used` and its output version with `prov:generated`. The generated version links to its predecessor with `prov:wasRevisionOf`. Historical events retain the JSON-LD context and graph stored at write time. See the [approved M2 ontology design](REVIEW_M0_2.md#b4-antecedent-and-consequent-mean-something-else-here).

Run the extended state machine and toy write benchmark after setup:

```sh
SOC_LEDGER_EXAMPLES=10000 uv run --locked --offline pytest -q --hypothesis-show-statistics tests/property/test_ledger_state_machine.py
uv run --locked --offline python -m scripts.measure_shacl
```

The extended run can also be split into independent, seeded runs of 2,500 examples each. Run the following in four terminals with a different seed from 401 to 404:

```sh
SOC_LEDGER_RANDOM=1 SOC_LEDGER_EXAMPLES=2500 uv run --locked --offline pytest -q --hypothesis-seed=401 --hypothesis-show-statistics tests/property/test_ledger_state_machine.py
```

## Shared translation checker

`soc.enforce.checker.Checker` accepts source sentences, an aligned `ChunkOutput`, the active brief, and applicable decisions and forbidden renderings. It checks sentence IDs, verbatim segments, capitalized BCP 14 wording, numbers, approved terms, and forbidden wording. Findings include the rule, sentence ID, available decision or brief references, strength, and output character offsets when there is text to point to.

Pass approved Turkish modal wording as `NormativeRendering` entries tied to active brief clauses. Missing or conflicting wording produces `unknown`. The checker covers negation through BCP 14 polarity. General negation and semantic checks belong to the M3 meaning checker. The M1 Turkish stem matcher handles common inflections and consonant softening. Pilot A evaluates replacements behind the `Lemmatizer` interface.

## RAG baseline

`soc.baseline.memory.RAGMemory` implements the shared memory interface. Each prompt receives the current glossary and style guide, plus the top retrieved notes with rationale. `RetrievalConfig` defaults to five notes and equal weights for normalized BM25 and dense cosine similarity. A revision replaces the indexed note, keeps its history, and searches saved output for the previous wording with the checker's inflection matcher. Executor handover includes the current notes and partial translation.

The offline suite uses a deterministic hash embedder. To provision the pinned BGE-M3 checkpoint and run its separate smoke test, use the optional `embeddings` dependencies.

```sh
uv run --locked --extra embeddings python -c 'from soc.baseline.retrieval import BGEM3Embedder; BGEM3Embedder(local_files_only=False)'
uv run --locked --offline --extra embeddings pytest -q -m nightly tests/unit/test_rag_memory.py
```

The normal adapter loads the checkpoint from the local model cache. [Pinned BGE-M3 model](https://huggingface.co/BAAI/bge-m3/tree/5617a9f61b028005a4858fdac845db406aefb181)

## Offline episode runner

Record the scripted toy episode and replay it from its cache.

```sh
soc_run_root=$(mktemp -d)
uv run --locked --offline python -m soc.orchestrator data/episodes/toy "$soc_run_root/recorded" \
  --config tests/fixtures/toy-run-config.yaml --cache "$soc_run_root/cache.sqlite" \
  --script tests/fixtures/toy-run.yaml
uv run --locked --offline python -m soc.orchestrator data/episodes/toy "$soc_run_root/replay" \
  --config tests/fixtures/toy-run-config.yaml --cache "$soc_run_root/cache.sqlite"
```

Use the same run directory and configuration to resume. The runner restores completed worker steps from `journal.sqlite` and recovers a pending step from its exact cached response when present. It can repeat an interrupted request if the response had yet to reach the cache.

`run.json` records the run identity, configuration, prompt hashes, status, token counts, and estimated cost. The directory also contains compressed call logs, delivered decision versions, scheduled events, per-attempt checker findings, final chunks, and a final check against the active brief. The single experiment-level repair limit covers both draft and post-revision repairs. The toy CLI uses scripted responses, a hash embedder, and test-only modal wording.

## Nightly live checks

Set `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, and either `GEMINI_API_KEY` or `GOOGLE_API_KEY` in the execution environment. Use one campaign directory for probes, the live toy, and its replay. The live toy uses the pinned local BGE-M3 checkpoint.

```sh
uv run --locked python -m soc.orchestrator.live probe --output /path/to/m1-campaign
uv run --locked --extra embeddings python -m soc.orchestrator.live toy --config config/m3-live.yaml --output /path/to/m1-campaign
uv run --locked --offline --extra embeddings python -m soc.orchestrator.live replay --config config/m3-live.yaml --output /path/to/m1-campaign
```

Keep the campaign directory to reuse its SQLite response cache and spend ledger. Live commands reuse recorded responses for matching model, effort, messages, schema, sampling settings and replicate. They make provider calls on cache misses and can retry previous rate-limit, server or budget failures. `probe` uses `config/m3-live.yaml`, whose Google flagship is Gemini 4 Carbon. For a toy replay, pass the exact recording configuration. The `toy` and `replay` commands default to `config/m1-live.yaml` for M1 records. Replay needs the exact recorded run, call ID and request key, and runs with zero provider calls and no API keys.

`config/m3-live.yaml` sets a shared USD 40 ceiling on standard text-generation charges. Each physical attempt reserves the UTF-8 byte length of its provider JSON body at the input rate and the explicit request output limit at the output rate. The output limit includes reasoning tokens for all three provider adapters. The per-model limits validate each request. Reported usage settles the reservation at the configured price ceilings. A usage overrun trips the campaign guard and an attempt with unknown usage retains its reservation.

Run the spend tools against the existing campaign directory.

```bash
uv run --locked --offline python -m soc.orchestrator.live spend status --output "$CAMPAIGN"
uv run --locked --offline python -m soc.orchestrator.live spend settle --output "$CAMPAIGN" \
  --reservation "$RESERVATION_ID" --usd "$CONFIRMED_USD" --reason "$REASON" --approved-by "$APPROVER"
uv run --locked --offline python -m soc.orchestrator.live spend set-cap --output "$CAMPAIGN" \
  --usd "$APPROVED_CAP_USD" --reason "$REASON" --approved-by "$APPROVER"
```

`status` opens the database read-only. Use `settle` after confirming the charge in the provider billing console. A confirmed unbilled attempt can be settled at USD 0. Use `set-cap` for an approved campaign cap change, then match `spend_cap_usd` in the configuration to the stored amount. Both mutations append an operator record with the old and new amount, timestamp, reason and approver.

## Scripted SOC episode runner

`soc.orchestrator.ledger_runner.run_ledger_episode` runs a validated public episode with an injected async chunk worker. `LedgerRunSpec` configures the resolution mode, executor models, and a concurrency limit of one to three chunks. Scheduled approvals, the executor rebind, and the brief change form barriers. The worker receives the active brief, commitment versions, repair hints and the executor handover. It returns a `WorkerDraft` with the ledger sequence it used or a provider outcome. The runner captures uses at that sequence, persists builds, applies the repair limit, and gates the final outputs. Reopening the same run directory resumes from recorded builds and gates.

`run_triad` accepts `cross_examination`, `open_discussion`, or `principal_only`. Open discussion gives each participant one opportunity to comment before the vote. Principal-only routes each draft difference to the principal. Cross-examination can read current evidence before validating each answer.

The trusted launcher passes an isolated YAML file containing an `answers` map from question text to answer text to `PrincipalSimulator`. Conditions for the same episode share its private SQLite answer cache. The simulator normalizes questions and logs the single answer delivered for each logical request. A trusted callback can answer questions absent from the key. Without a matching entry or callback answer, the simulator raises `UnansweredQuestion`. Keep the key and answer cache outside worker inputs.

## Model-backed SOC runs

`soc.orchestrator.model_triad.run_model_ledger_episode` uses the shared model client for two independent drafts, review, evidence responses, discussion and voting. Model drafts include a decision-use manifest. The three initial roles use distinct provider families and the successor uses the executor's family. For a reusable term, the reviewer identifies a source scope key and the exact term in each draft. The recorded votes approve the selected term, while the chunk output keeps the selected sentence. The ruling covers the originating site and matching later chunks up to any scheduled principal approval of that scope.

The live launcher uses the existing campaign's probes, cache and spend guard. A SOC condition YAML has a `run` object with the `LedgerRunSpec` fields and a `team` object with `peer_model` and `reviewer_model`. Set `run.resolution` to `cross_examination`, `open_discussion` or `principal_only`. Supply the isolated principal key separately.

```bash
uv run --locked python -m soc.orchestrator.live soc \
  --output /path/to/campaign --episode /path/to/public-episode \
  --condition /path/to/condition.yaml --principal-key /path/to/principal.yaml \
  --run-dir /path/to/recorded-run
```

`soc` and `soc-replay` default to `config/m3-live.yaml`. For cache-only replay, use `soc-replay` with the recording configuration, campaign, condition, episode and principal key, and a fresh run directory. When an approved revision gets a separate answer key, use `--principal-cache PATH` to share the revised answer cache across conditions and replay. For deterministic replay from an empty ledger, configure `max_in_flight: 1`. Reopening the original run directory retains prepared call prompts, restores recorded token use and resumes saved work.

## Paired RAG and SOC runs

Use `memory: rag` at the top level of a model-backed condition to run the same triad on the RAG workflow. The RAG arm uses the pinned local BGE-M3 checkpoint and accepts optional `retrieval` settings for `top_k` and `dense_weight`. It carries reusable terms in its notes and selects prior chunks for repair by searching their translated text. The SOC arm selects repairs from ledger usage. The model-backed RAG runner is sequential. Set `run.max_in_flight: 1` in the paired SOC condition to match scheduling, and use distinct run IDs with the same model team, agreement table, resolution mode, effort, and replicate.

Run the repair-precision report on the evaluation side with the frozen episode and the two run directories.

```bash
uv run --locked --offline python -m eval.repair_precision /path/to/frozen-episode \
  --rag /path/to/rag-run --soc /path/to/soc-run
```

The report counts each scheduled decision and selected chunk once. A selection is correct if the frozen episode marks at least one repair site in that chunk for that decision. It also lists the number of annotated chunks and reports null precision when an arm selects no chunks. The benchmark annotations stay in the evaluation process.

To count votes at independently annotated brief-gap sites, use the resolution audit. Each resolved flag counts once per review attempt when at least one participant casts a non-abstaining vote. The site's annotation is supplied to evaluation separately from the model's classification.

```bash
uv run --locked --offline python -m eval.brief_gap /path/to/soc-run \
  --arm soc --sentence-id 9700-4.2-s03
```

## Live M2 preparation

Proposed conditions are under `config/m2-live/`. They cover cross-examination at low and high effort, plus open discussion and principal-only at provisional low effort. The approved 9 December decision selects low effort for Form and Align; the archived M2 preparation configurations are retained for reproduction.

Exercise those conditions with scripted providers and generate a cost estimate.

```bash
uv run --locked --offline python -m scripts.prepare_m2_live \
  --principal-key "$HOME/Library/Application Support/SOC/principal/toy.yaml" \
  --out /tmp/m2-live-estimate.json
```

The report lists actual scripted call counts, assumed input/output usage, full request reservations, a retry allowance, and the peak concurrent reservation. Usage assumes one token per four UTF-8 bytes. Live decisions and repairs can add calls. The script uses temporary campaign databases and invokes scripted providers. For live and replay commands, pass `--code-commit` with the revision that produced the recorded run. The explicit value overrides the preparation revision in the condition file.

## Commitment timeline

Export a recorded SOC ledger and its public episode as one offline HTML page. The exporter verifies the hash chain and episode binding through a read-only SQLite connection before writing either output.

```bash
uv run --locked --offline python -m analysis.timeline /path/to/soc-run /path/to/public-episode \
  --out timeline.html --json timeline.json
```

Use `--label` for runs whose metadata lacks a display label. The [scripted example](docs/examples/commitment-timeline.html) shows the decision matrix, build and version details, ledger strip and filterable event log.

JSON schema version 1 has these top-level fields.

| Field | Contents |
| --- | --- |
| `schema_version`, `run` | Schema version, run and episode IDs, label, head hash, final sequence and chunk ID base |
| `schedule` | Public executor and brief boundaries and their recorded event sequences |
| `chunks` | Public sentences and scope keys, successive builds, decision versions used, use sites, gate verdicts, stale marks and detections |
| `commitments`, `tombstones` | Commitment identity, authority and subject, version records and ballots, plus tombstone records |
| `events`, `unplaced_events` | Sequence-ordered event records with their JSON-LD graphs and contexts omitted, plus placement warnings |
| `final_stale`, `summary` | Scheduled chunks whose latest build was marked stale and counts derived from the recorded events |

## Episode authoring

Create a draft from an inclusive RFC section range. The generator makes one chunk per section, retains stable source IDs, and prints candidate scope keys. Add `--glossary FILE` to include known terms. Fill the brief, events, preferences, seeds, and affected sites in the draft before sealing it.

```sh
uv run --locked --offline python -m eval.authoring skeleton tests/fixtures/rfc9700.xml /path/to/draft --first 1 --last 4
uv run --locked --offline python -m eval.authoring coverage /path/to/draft
uv run --locked --offline python -m eval.authoring seal /path/to/draft
```

The coverage report works before the event positions are filled and lists all unmet checks. Sealing validates the complete package before updating its manifest. For a nightly independent review, run `python -m eval.precheck /path/to/draft --campaign /path/to/m1-campaign` after the chosen flagship passes its high-effort probe. The precheck keeps the answer keys out of model prompts, puts reports and cache entries outside the episode, and leaves disagreements for the author to adjudicate. Seed wording differences, including paraphrases, appear for review.

## Semantic audit (read-only)

The semantic layer in `analysis/semantic/` exports finished SOC ledgers as
standard TriG and audits them with twelve paired SPARQL/Python competency
questions, a SPARQL shadow gate and analysis-only SHACL-SPARQL lifecycle rules.
It does not change the experiment or runtime gate. Source databases are opened
with `mode=ro`; SHA-256 checks detect changes during the audit. Only the three
public episode files and the explicitly listed optional cooperation/final-check
artifacts are read, plus the capture provenance sidecar `semantic_source.json`
when present. Private keys, seeds, affected sets and hidden preferences are
not inputs.

```sh
uv run --locked --offline python -m analysis.semantic export RUN_DIR PUBLIC_EPISODE --out run.trig
uv run --locked --offline python -m analysis.semantic query run.trig CQ3
uv run --locked --offline python -m analysis.semantic query run.trig analysis/semantic/queries/CQ9.rq
uv run --locked --offline python -m analysis.semantic report RUN_DIR PUBLIC_EPISODE --out report.html
uv run --locked --offline python -m analysis.semantic ontology --out ontology.html
```

Reports include the query text and both answers, gate comparisons, lifecycle
pairs, an executed eighteen-fault matrix, code sizes and measured median runtimes.
Detection credit requires an unmodified passing baseline for the same layer;
shadow-gate detection also requires existing gate observations. Failed or
unassessed baselines are retained as N/A, with their reasons. Anonymous SHACL
shape references use canonical blank-node identifiers and findings have stable
ordering, so repeated validation gives repeatable diagnostics. They require no
network resources or JavaScript. Vocabulary IRIs appear as text.
The JSON companion retains findings and source hashes. A mismatch exits nonzero
**after retaining the report**; it must be reviewed rather than patched away in
the runtime. Timings are empirical observations and can vary; RDF serialization
and query results are deterministic for an unchanged ledger.

The shadow gate uses versions, event order, scopes and use sites. It recomputes
persistent revision-driven staleness, provisional overturns and structural
blocks. It receives recorded **text** findings after the gate's held mapping;
it does not reimplement Turkish matching, held mapping, post-run unverified
assignment or standing. Recorded stale marks, structural findings and acceptance
flags are comparison targets only. Store-owned structural findings are partitioned
by their fixed message templates; evaluator findings sharing a rule name remain
inputs. Legacy records do not carry a separate finding-origin field. Current-only staleness is reported separately
because it can differ after a wording is restored without a rebuild. Counts are
split by authority-bound versus unbound runs; ungated builds get no agreement
credit. The tombstone query detects reuse in **declared build decisions**, with a
scope-evidence label; missing use sites remain unknown, and arbitrary unrecorded
translated text is outside its scope.

Generate scripted examples or capture the existing scenario suite:

```sh
uv run --locked --offline python -m analysis.semantic fixtures --out /tmp/soc-semantic-fixtures
uv run --locked --offline python -m analysis.semantic corpus --manifest /tmp/soc-semantic-fixtures/manifest.json --out /tmp/soc-semantic.html
uv run --locked --offline pytest tests/scenario -p analysis.semantic.capture --semantic-corpus /tmp/soc-semantic-corpus
uv run --locked --offline python -m analysis.semantic corpus --manifest /tmp/soc-semantic-corpus/manifest.json --out /tmp/soc-semantic-corpus.html
```

Use a fresh capture directory. Capture runs after fixture cleanup so test
monkeypatches cannot affect the copy operation. It copies verified public-bound
ledgers and three-file public episode packages; intentionally corrupted,
unbound or unsupported sources are listed in `capture-skipped.json`. Corpus
inputs may also be supplied as `corpus RUN_A RUN_B --episode PUBLIC_EPISODE
--out PAGE.html`, or use each captured run's `semantic_source.json` to locate
its public package. Future Pilot A/B/main ledgers require an explicit public
episode binding; scripted evidence is not a live-run result.

For an external SPARQL 1.1 store, create an empty dataset/database and upload the
`.trig` file using the store's RDF import UI with format **TriG** (named graphs
preserved). Run the fixed `.rq` files against the union of the metadata, derived
and input graphs; recorded event graphs preserve historical snapshots, so they
must not be unioned into an as-of-version query. Both CQ names and custom `.rq` files use this reconciled view by
default. Use `query RUN.trig QUERY.rq --raw` to inspect the complete dataset,
including the original named event graphs. In raw mode, constrain named graphs
explicitly for interval/epoch queries. Named competency questions reject `--raw`
so their audited meaning remains fixed. Use a separate store dataset/database per run: runtime
commitment IRIs are operation-local and are preserved verbatim. No external store
is a dependency. The local custom-query tool refuses `SERVICE` and `FROM` to
keep demos offline.

See `SEMANTIC_STATUS.md` for the design interpretations, reproduced findings,
source counts, tests and exact verification output.

Committed examples: [audit report](docs/examples/semantic-audit.html),
[JSON evidence](docs/examples/semantic-audit.json),
[queryable TriG](docs/examples/semantic-history.trig),
[ontology reference](docs/reference/soc-ontology.html), and
[existing-corpus evidence](docs/reference/semantic-corpus-evidence.json).
Open the self-contained HTML files locally. Claude completed a visual review
of the original audit view, and automated checks cover the presentation view.

The [ontology presentation runbook](docs/ontology-presentation.md) includes a
local Fuseki demo and an offline fallback. The [semantic demo guide](docs/semantic-demo.md)
covers the broader audit, and the [project audit](PROJECT_AUDIT_2026-12-12.md)
records study readiness.


Custom query output follows the SPARQL result form:

| Form | Standard output |
|---|---|
| SELECT | JSON rows, with duplicate returned rows retained and missing bindings shown as empty strings |
| ASK | JSON `true` or `false` |
| CONSTRUCT / DESCRIBE | Deterministic Turtle with canonical blank-node labels |

DESCRIBE uses RDFLib's local description of the requested resources. Empty graph
results are empty Turtle documents. The offline SERVICE/FROM restrictions apply
to all forms in both dataset views. Bare literal filters (including
`FILTER(false)` and `FILTER(true)`) require an explicit comparison; use
`FILTER(1=0)` for a false filter. The pinned engine has known optimizer and
wholly-unbound SELECT limitations, recorded in `OPEN_QUESTIONS.md`. Its validated
SELECT iteration remains in use; a raw-binding workaround creates false empty
aggregate rows. Project a bound marker if a non-aggregate demo intentionally
needs unbound variables. The runtime dependency is unchanged.

The vocabulary namespace `https://w3id.org/soc-testbed#` was registered through
[w3id PR #7459](https://github.com/perma-id/w3id.org/pull/7459). Live Turtle/HTML
redirects were verified on 11 December 2026, with the remote 475-triple vocabulary
matching the repository graph. Evidence is in
[namespace verification](docs/reference/namespace-verification-2026-12-11.json).
