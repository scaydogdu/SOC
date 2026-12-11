# Unreviewed episode drafts — updated 11 December 2026

This directory contains 12 proposed evaluation packages and 3 proposed pilot
packages, prepared because no reviewed package collection was available. They
are **not reviewed episodes, calibration labels or launch-ready inputs**. They
remain outside `data/episodes/`. The toy there remains an exempt fixture only.

`catalogue.json` records role, RFC source URL/hash, section range, sentence count,
coverage gaps and explicit unreviewed/launchable status. Every package contains
8–11 nonempty source sections. All 1,449 selected sentence IDs are disjoint across
the 15 drafts, so pilot and evaluation selections do not overlap. RFC 9700, 9449,
9126 and 9207 are the four proposed source documents. The original XML and notices
are retained in `../sources/`; see the repository's `NOTICE.md`.

The skeletons were produced with `eval.authoring.generate_skeleton` using each
catalogue entry's exact first/last section and archived XML. For a fresh output
directory the equivalent CLI is:

```sh
uv run --locked --offline python -m eval.authoring skeleton SOURCE.xml NEW_DIRECTORY --first FIRST_SECTION --last LAST_SECTION
```

`candidate-decisions.json` contains mechanically proposed recurring scope keys
and their use positions. These are suggestions, not ratified decisions or human
labels. Each `DRAFT_STATUS.json` records the missing coverage requirements.
Claude populated the briefs, scope annotations, events and private seed/preference/affected
drafts on 10 December. The 11 December offline audit verifies all 15 packages
against their sealed hashes and coverage rules: 553 proposed seeds, 75 proposed
preferences and 30 affected entries. Public source text and IDs are unchanged.
These are model-authored proposals; no human reference judgments or author
calibration labels are claimed. `VALIDATION_2026-12-11.json` records counts and
manifest hashes, without private answers. All packages remain unreviewed and
`launchable: false`; structural validity does not authorize a run. See
`AUTHOR_REVIEW_2026-12-10.md` and each private `AUTHORING_NOTES.md`.

For each proposed package, Can's content review still needs to:

1. Confirm the selected source sections and candidate decisions. Replace a draft
   if its source cannot support the five decisions used across the executor event.
2. Write the Turkish public brief, including checkable modal mappings; set the
   executor event and later brief revision, with term and non-lexical/scope-limited
   revisions and annotated repair/apply sites.
3. Author the seeds and expected answers, private preferences and 2–3 normalized
   aliases per preference. Preserve the pilot/evaluation split. Select a private
   planted-error plan only after reviewed natural-error observations exist.
4. Run `python -m eval.authoring coverage DRAFT`, then `seal` after filling gaps.
   A passing package still needs a bound independent pre-check and recorded author
   dispositions; see `docs/author-review.md`. Paid calls retain the campaign's
   existing billing/probe gates.
5. Move only reviewed, validated packages to `data/episodes/`, retaining
   `RFC_NOTICE.txt`; provide independent author calibration labels for Pilot B.

No flag in this catalogue is an author approval. The source split and draft count
do not satisfy the experiment's content, instrument, calibration or freeze gates.

## Private content layout and sealing

Author public source/brief/events in the package directory. Author `hidden.yaml`,
`seeds.jsonl`, `affected.jsonl`, `planted-error-plan.json` (or YAML/JSONL), and
`author-labels.json` (or YAML/JSONL) outside this public repository at:

```text
~/Library/Application Support/SOC/private/episodes/<episode-id>/
```

Set `SOC_PRIVATE_EPISODES_ROOT` to configure that root in one place. Episode IDs
are the unique package directory names; keep the same name when promoting a
reviewed draft. The root must be outside the repository. The 15 empty private skeletons were moved there on 9 December and populated as
unreviewed proposals on 10 December. Fresh `skeleton` jobs create
public and private directories separately and refuse to overwrite either.
The toy fixture alone stays tracked with colocated private examples.

`coverage`, `seal`, episode validation, pre-checks, principal-key export and
scorers use the author-side loader. Workers still use only the three public
runtime files and do not import the private resolver. A sealed public
`manifest.json` hashes all six content files and any named private supplements;
missing or edited private files fail validation. Private parse errors name the
package and filename without echoing answers. The tracked-file leak check runs
first in `./scripts/check`, including paths outside the episode directories.

At freeze, retain each sealed `manifest.json` in the frozen artifacts and cite
its private hashes in registration; never copy private contents into registration.
After the main runs, an explicit publication command verifies both the current
files and an independently retained frozen manifest before copying any files:

```sh
uv run --locked --offline python -m eval.authoring publish-private PACKAGE --frozen-manifest FROZEN_MANIFEST.json --after-main-runs
```

The acknowledgment flag is an operator declaration, not automatic proof that
runs finished. The command refuses hash changes and existing destinations. It
copies ignored files for a release archive; it does not stage or commit them.
The pre-study tracked-file guard remains active: changing public Git publication
policy after the study requires an explicit release decision. Do not force-add
private files during authoring. Do not publish pre-check predictions or labels
merely to make a package portable.

## Read the proposals in context

`python -m eval.review_packet data/drafts/eval-* data/drafts/pilot-*` prepares a
private, read-only HTML review aid for all 15 packages. The command prints the
private path; no answers are printed or copied into this directory. Start with
the pilot packages via its episode navigation. Every seed has source context;
prefs, aliases, affected sites and a full chunk/source map are included. Edit
canonical files, reseal and regenerate after corrections. See
`docs/author-review.md` for snapshot verification and privacy boundaries. Reading
this aid does not approve a draft or create calibration labels.
