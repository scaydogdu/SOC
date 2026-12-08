# Unreviewed episode drafts — 9 December 2026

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
Seeds, affected sets and private preferences are deliberately empty: no author
judgments or client preferences were fabricated. Event positions are unset, so
these packages cannot accidentally pass the runtime validator.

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
