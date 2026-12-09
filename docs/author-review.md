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
