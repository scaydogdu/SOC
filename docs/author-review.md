# Offline review of episode pre-checks

```sh
uv run --locked --offline python -m eval.author_review EPISODE PRIVATE_PRECHECK.json
```

This lists unresolved seed/affected-entry identities and prints the package and
pre-check fingerprints needed for an author review. It exits 1 while anything
remains unresolved. It does not echo answer keys, candidate answers or rationale
text. The input pre-check remains a private artifact because it contains expected
answers and model predictions.

New `eval.precheck` reports include a run ID and the fingerprint of the validated
episode manifest, covering all public and private package files. Existing live
probe/budget gates still apply to producing predictions; this offline review
command makes no provider call, reads no credentials and writes no files. Legacy
reports without a run/package binding are rejected. Their identity cannot safely
be inferred after the fact; this change does not authorize a new paid pre-check.

The checker requires every seed and affected entry exactly once. Expected values
must match the bound package. Comparison statuses are recomputed with the existing
lexical seed comparison (case and whitespace normalization) and exact site
multisets. A missing prediction is unavailable, never an agreement. This does not
add semantic paraphrase matching or change the pre-check definition.

For each disagreement, the author records a disposition in a separate private
JSON file. For example, replace the fingerprints and identities below with those
from the command's report; every disposition needs an explicit rationale:

```json
{
  "reviewer": "AUTHOR_NAME",
  "package_sha256": "PACKAGE_FINGERPRINT",
  "precheck_sha256": "PRECHECK_FINGERPRINT",
  "decisions": [
    {
      "kind": "seed",
      "id": "SEED_ID",
      "action": "retain_authored",
      "rationale": "AUTHOR_REASON_FOR_RETAINING_THIS_ANSWER"
    }
  ]
}
```

These placeholders are deliberately not a valid review. Supported actions are
`retain_authored`, `revise_package` and `rerun_precheck`. Retaining an authored
answer/set clears only that disagreement. Revision and rerun actions leave it
open. Unavailable predictions remain open under every action: they require a
successful replacement pre-check, rather than an author override of missing
independent evidence. Agreed items need no disposition; duplicate, unknown and
agreed-item disposition identities are rejected.

```sh
uv run --locked --offline python -m eval.author_review EPISODE PRIVATE_PRECHECK.json --review PRIVATE_REVIEW.json
```

This exits 0 only when all recorded disagreements are explicitly retained and
there are no unavailable predictions. After editing the package, seal/validate
it again and obtain a matching pre-check and review. Any package or pre-check
change invalidates the old review binding. Formatting/key ordering alone does
not change the canonical pre-check fingerprint.

`recorded_review_complete` is a bookkeeping result. Fingerprints detect stale or
mixed artifacts; they are not signatures. The tool does not authenticate the
reviewer, attest model responses, judge substantive correctness or certify that
Can reviewed the package. Both authentication fields and
`pilot_readiness_certified` remain false. Can's content review, calibration,
episode-count/coverage requirements and the remaining pilot gates still apply.

## Private content layout and sealing

Author public source/brief/events in the package directory. Author `hidden.yaml`,
`seeds.jsonl`, `affected.jsonl`, `planted-error-plan.json` (or YAML/JSONL), and
`author-labels.json` (or YAML/JSONL) outside this public repository at:

```text
~/Library/Application Support/SOC/private/episodes/<episode-id>/
```

Set `SOC_PRIVATE_EPISODES_ROOT` to configure that root in one place. Episode IDs
are the unique package directory names; keep the same name when promoting a
reviewed draft. The root must be outside the repository. The 15 empty draft
private skeletons were moved there on 9 December. Fresh `skeleton` jobs create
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

## Private read-only review page

Before an independent pre-check, prepare a readable review aid without making a
provider call or creating labels:

```sh
uv run --locked --offline python -m eval.review_packet data/drafts/eval-* data/drafts/pilot-*
```

This creates one private HTML page for all supplied packages under
`SOC_PRIVATE_EPISODES_ROOT/review-packets/<page-sha256>/author-label-review.html`.
The default root remains `~/Library/Application Support/SOC/private/episodes/`.
The filename is covered by the tracked-private-file leak guard. The page and its
snapshot directory are created with permissions 0600 and 0700. No copy goes into
the repository, reports, model prompts, registration or generated public pages.

The page is an offline, script-free reading aid: each proposed seed answer has
its source context, each private preference has its aliases and referenced
public clauses, and each affected set has its approval/revision and proposed
repair/apply sites. Each package's source notice is retained. A collapsible full
source/chunk map lets the author inspect
omitted sites too. Use the episode navigation to start with the pilot packages.
The page displays the canonical sealed-package fingerprints. Its contents include
private answers: do not publish it or supply it to workers or judges.

Review and edit the canonical private/public package files, not this HTML. The
page has no editable form, saved checkbox or approval action. After any edit,
reseal the package and generate a new page; the previous snapshot is preserved.
This command checks whether an earlier snapshot still matches all current sealed
files (supply exactly the same package set):

```sh
uv run --locked --offline python -m eval.review_packet data/drafts/eval-* data/drafts/pilot-* --check PRIVATE_PACKET.html
```

An invalid package, edited page or stale package binding fails. Identical inputs
reuse the existing page without rewriting it; changed content gets a new snapshot
path. Output and check paths must stay inside the resolved private root; symlinks
below that root are rejected. The CLI prints only the output path and a reminder that
review/acceptance remain unrecorded. Opening or checking the page does not change
`author_review_complete`, expected answers, author labels, pre-check results or
pilot readiness. The independent pre-check and bound disposition workflow above
remain required.

## Distinguishing criteria at the same source sentence

A private seed can specify a `target` object with a `source_phrase` occurring
exactly once in its referenced reading texts and a `focus` of `keyword`,
`proposition` or `formatting`. The independent pre-check includes the literal
excerpt and an instruction specific to that focus. The author packet displays
both alongside the proposal. Review the excerpt against the original source.
Do not put a proposed answer or hints in the excerpt.

The evaluation pre-check prepares the complete prompt set before dispatch.
Identical prompts with different normalized answer keys stop the run for
author correction. Adding a seed ID alone would leave the task ambiguous.
Existing untargeted pilot records retain their original input for replay.

## Limiting a pre-check session

Pass `--session-ceiling-usd` to `eval.precheck` to enforce a lower limit for
that invocation. The value is the maximum total of all ledger charges and
outstanding reservations. It includes amounts committed before the invocation.
The ledger checks this value inside the same transaction that reserves a
physical attempt, including any retry. The stored campaign cap and existing
per-run budgets still apply. A new invocation needs its own session limit.

The campaign guard reserves each request's upper bound before dispatch, so
some headroom can remain when a request no longer fits. Budget-exhausted
comparisons remain unavailable. Reusing the same package, probe settings,
campaign and model allows the recorder to reuse earlier successful responses
and retry the outstanding requests under an approved budget. The CLI checks
the existing report against the run and the sealed package before dispatch.
It preserves the report when comparisons are unchanged, even if other runs
have since changed the campaign total. For current balances use the ledger.

When new results fill gaps, the CLI keeps the prior report alongside the new
one as `report-<precheck_sha256>.json`. It refuses to replace an available
comparison with a changed or missing result. Check the final fingerprint
before recording dispositions. A review of a partial report remains bound
to that exact report.
