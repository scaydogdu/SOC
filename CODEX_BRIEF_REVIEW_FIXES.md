# Brief: fixes from the 9 December review

**From:** Claude (reviewer) · **For:** Codex · **Date:** 9 December 2026
**Approved by:** Can, 9 December 2026.
**Source:** `REVIEW_2026-12-09.md`, findings F1–F5.
**Deadline:** before the freeze. Everything here lands in hashed paths, so it must be finished and reviewed before the freeze manifest is written (F5). The freeze date is moving; Can will set it.

**Scope:** none of this changes runtime behaviour, experiment arms, registered measures, spending or provider calls. If a fix seems to need one of those, stop and log it in `OPEN_QUESTIONS.md`.

Order: section 1 first, because it changes repository hygiene before Can starts authoring. Then 2, 3 and 4.

## 1. Keep private episode content out of the public repository (F3)

`scaydogdu/SOC` is public. Each package under `data/drafts/` tracks `hidden.yaml`, `seeds.jsonl` and `affected.jsonl`. Once Can authors them, the private client preferences, planted-error plans, seeded answers and affected sets would be published before the runs.

1. **A private content root outside the repository.**
   - Default: `~/Library/Application Support/SOC/private/episodes/<episode-id>/`, configurable in one place, the same pattern as the principal key.
   - The files that live there: `hidden.yaml`, `seeds.jsonl`, `affected.jsonl`, and any planted-error plan or author-label file.
   - Public files stay in the repository: source, brief, events, manifest, notices and draft status.
2. **Stop tracking those files.**
   - `git rm --cached` the private files under `data/drafts/` (they are all empty skeletons today, so nothing is lost).
   - Write the empty skeletons into the private root instead.
   - Add `.gitignore` rules for those file names under `data/drafts/` and `data/episodes/`.
   - **Exception:** the toy fixture under `data/episodes/toy/` stays tracked, as an exempt fixture.
3. **Loaders and tools.** Update `eval.authoring` (skeleton, coverage, seal), episode validation, `eval.precheck`, the principal simulator and the scorers to read private files from the private root.
   - Each package records the SHA-256 of each private file in its public manifest when sealed.
   - Validation refuses a package whose private files are missing or whose hashes differ from the manifest.
   - Errors name the package and the file, never the file's contents.
4. **Guard against leaks.**
   - Add a check to `./scripts/check` that fails if any tracked path outside the toy fixture is named `hidden.yaml`, `seeds.jsonl` or `affected.jsonl`, or matches the planted-error or author-label file patterns.
   - Confirm that worker inputs still cannot reach the private root. Reuse the existing principal-key isolation test.
5. **Freeze and publication.**
   - The freeze manifest records the private files' hashes, not their contents.
   - The OSF registration cites those hashes.
   - Add a documented `publish-private` step that copies the private files into the repository after the main runs, and verifies they match the frozen hashes.
6. **Docs.** Update `data/drafts/README.md` and `docs/author-review.md` so Can authors private files in the private root.

**Exit tests**

1. A sealed package with all private files in the private root validates. Moving or editing one private file makes validation fail, naming the file.
2. The leak check fails when a `hidden.yaml` is added anywhere outside the toy fixture, and passes on the current tree.
3. No worker-visible input contains a path inside the private root.
4. `publish-private` refuses files whose hashes differ from the manifest.

## 2. Close the shadow gate's untested rules (F1)

I broke the shadow-gate queries in 10 ways. Four mutations caused no disagreement on any data, either in the 99-source suite corpus or in the seven scripted histories:

- `shadow-refresh.rq`: ignore `?state = "revoked"`;
- `shadow-refresh.rq`: ignore a strength change (`?us != ?ns`);
- `shadow-stale.rq`: ignore the overturned-ruling branch;
- `shadow-stale.rq`: count an overturn only if `?overturned < ?time` (strictly before the gate).

Also, of 572 corpus gate checks, only 8 involve a stale build and 13 a structural block.

1. **Scripted histories,** built with the store API like the existing seven, one per untested rule:
   - **Revocation:** a version used by a build is revoked, then the build is gated.
   - **Strength-only revision:** the same rendering and rule, with the strength changed (for example `should` to `must`).
   - **Overturned provisional ruling with unchanged rendering:** this exercises the overturn branch where the refresh relation alone would not flag it. If no such history can exist under the store's rules, say so with the reason, and remove the branch or document it as redundant. Don't keep a rule no data can reach.
   - **Overturn and gate at the same sequence boundary,** so `<=` and `<` give different answers. If sequence numbers make this impossible, document why and simplify the comparison.

   Each history must make the code gate produce the relevant stale or blocked outcome, so it is a positive case, not just more data.
2. **A standing mutation test** in `tests/scenario/test_semantic_layer.py`:
   - Apply a catalogue of at least these ten mutations to copies of the shadow queries:
     - the four above;
     - removed sentence IDs;
     - removed scope keys;
     - the authority requirement;
     - provisional limit 3 → 4;
     - drop the normative-provisional rule;
     - `held` does not block.
   - Run each against the scripted histories.
   - Every mutation must cause at least one disagreement. A mutation that survives fails the test, and its name is printed.
   - Keep the catalogue in one data file, so a new shadow rule must add its own mutation.
3. **State occupancy wherever agreement is reported:** the report pages, the corpus evidence JSON, `SEMANTIC_STATUS.md` and `docs/semantic-demo.md`. For each source group, give gate checks, stale gate checks, structurally blocked gate checks and refusals driven by text input, next to the agreement count.

   Example: "572 gate checks agree; 8 involve a stale build and 13 a structural block; 357 refusals come from text findings taken as input."

**Exit tests**

1. Each new history makes the code gate stale or blocked for the intended reason.
2. All ten mutations are caught.
3. The occupancy counts in the report equal counts computed directly from `code_answers`.

## 3. Honest wording for the fault matrix (F2)

Six faults can't be represented in a ledger, so the model, store and hash-chain layers are N/A for them:
- overlapping intervals;
- gapped intervals;
- a revision cycle;
- a revision branch;
- overlapping executor epochs;
- a removed authority binding.

1. **Representation column.** Add a column to the matrix: `ledger and RDF` or `RDF export only`.
2. **Report wording.** The report and the demo guide state:
   - for RDF-export-only faults, the ledger cannot record them, and SHACL-SPARQL names the broken rule if the exported RDF is edited;
   - for faults made by editing a recorded ledger, the hash chain detects every such edit, and the other layers add which rule broke.
3. **No "caught only by the semantic layer" summary** may count an RDF-export-only fault without that label.

**Exit test:** the generated matrix carries the representation column, and its summary counts the two groups separately.

## 4. A presentation view of the semantic report (F4)

The current page renders without errors. I checked it on 5 December through a local static server, which closes the "visual review outstanding" item. But it opens with a raw JSON block and wide engineering tables.

Add `--view presentation` to `analysis.semantic report` and `corpus`. It writes a separate self-contained page; the existing audit page stays as it is. Same rules as before: offline, no scripts unless they are needed and tested, escaped content, deterministic.

The page, in this order:

1. **Headline:** sources, builds, gate checks, agreement, and the occupancy line from section 2.3, labelled scripted or pilot.
2. **One worked competency question,** for example CQ2 (who approved the governing version, and what its evidence quotes). Show:
   - the plain-English question;
   - the SPARQL text;
   - the SPARQL answer;
   - the Python answer, next to it.
3. **The shadow gate in one picture:** for one history with a stale build, show:
   - the build;
   - the revision that made it stale;
   - the SPARQL-derived verdict;
   - the code verdict.

   Mark which facts were recomputed and which were taken as input.
4. **The fault matrix,** with section 3's representation column and wording. Use readable labels, not internal IDs.
5. **The RQ2 table** (agreement, size, existing code, cross-artifact, runtime), with no winner implied.
6. **Limits:** text checks are taken as input; the held mapping is input; the data is scripted, not pilot data; and the rdflib edge cases.

Width: readable on a 1280-pixel projector and on a phone, with wide tables scrolling inside their own boxes. Generate the page from the scripted histories into `docs/examples/semantic-presentation.html`.

**Exit tests**

1. The page has no network references.
2. Its numbers equal the JSON report's.
3. Each section above is present.
4. Rendering it a second time gives an identical file.

## 5. Freeze reminder (F5)

The semantic code in `analysis/` and the ontology terms in `soc/` are hashed at the freeze. Land sections 1–4 before the freeze manifest is written. If you find you need a semantic-layer change after the freeze, don't make it. Log it in `OPEN_QUESTIONS.md` for Can, with the option of moving the semantic tooling outside the hashed paths with a dated note.

## 6. Hand back

Add a section to `SEMANTIC_STATUS.md` for 2–4, and to `M3_STATUS.md` for 1. Include:

- the private-root layout, the leak check and the `publish-private` command;
- the new histories, and why each exercises its rule, or why a rule was removed as unreachable;
- the mutation catalogue and its results;
- the occupancy counts for the corpus and the scripted histories;
- the regenerated matrix with the representation column;
- the presentation page path;
- `./scripts/check` output.

Commit in logical steps. Don't commit `gitlab-sign-in.jpg` or `COOPERATION_IMPROVEMENT_PLAN.md`.
