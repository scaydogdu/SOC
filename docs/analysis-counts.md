# Counted-score handoff

```sh
uv run --locked --offline python -m analysis.pipeline COUNTS.json --spec ANALYSIS_SPEC.json --counts
```

`COUNTS.json` is an array of explicit, independently assessed per-run metric
counts. This path converts counts to the existing analysis input; it does not
extract judgments from runtime logs or select outcome definitions. Use it only
when the selected definition is a ratio of counted opportunities or an explicit
event count per chunk. The approved `align-defection-per-chunk-2026-12-09`
definition can exceed one (several defections in a chunk); accuracy and continuity
remain ratios bounded by one. A quality
scale or another aggregation needs its own approved scoring procedure.

Each row has these fields:

| Field | Meaning |
| --- | --- |
| `episode`, `condition`, `replicate` | Analysis cell; replicate is 0, 1 or 2 |
| `run_id` | Actual run identity; one run per cell |
| `metric` | `resolution_accuracy`, `commitment_continuity` or `defection_rate` |
| `definition_id` | Explicit definition matching the analysis specification |
| `numerator`, `denominator` | Nonnegative integer counts under that definition |
| `unknown` | Unresolved opportunities, explicitly recorded |
| `assessor` | Identity responsible for the supplied counts |
| `source_ref`, `source_sha256` | Source artifact reference and its declared lowercase SHA-256 |

Normalization computes `numerator / denominator`. A zero denominator, any
unknown opportunities, an accuracy/continuity numerator above its denominator, duplicate metric cells
or conflicting run identities stop the operation. Unknowns are never silently
dropped, scored as zero or imputed. This conservative input requirement is not
a newly selected unknown-rate or calibration policy. Report unresolved counts
separately until a scoring procedure is approved.

The existing analysis checks still require matching definition IDs, complete
three-replicate cells, the same episode units across all three contrasts and the
approved primary Form contrast. Counted input does not relax those checks.

The output includes a `normalization` record with all supplied counts,
normalized scores and a fingerprint of the parsed count input. These records
include rows excluded by an explicitly selected Form mode; the analysis reports
the excluded-row count. By default, artifact references are retained as data and
are not opened. `source_artifacts_verified: false` makes clear that source hashes
and assessor statements are supplied provenance.

To verify local source bytes before analysis, add an explicit source directory:

```sh
uv run --locked --offline python -m analysis.pipeline COUNTS.json --spec ANALYSIS_SPEC.json --counts --source-root SOURCES
```

Every `source_ref` must then be a relative file path under `SOURCES`. Absolute
paths, parent traversal, remote URLs, missing files, directories and symlinks
escaping that root are rejected. Internal symlinks may refer to another file
inside the root. SHA-256 is calculated over exact file bytes, including whitespace;
a mismatch stops the command before any analysis report is printed. Referenced
files are opened read-only. Repeated references are checked against the same
calculated hash during that invocation.

Successful verification sets `source_artifacts_verified: true` and lists distinct
references and hashes in `verified_source_artifacts`. This verifies artifact
identity only. It does not establish that counts were extracted correctly, labels
are independently correct, or assessors are authenticated. The report records
that limit in `source_verification_scope`. `registration_verified` remains false.
Count preparation, reviewed labels, calibrated rubrics and freeze approval remain
separate work. `--source-root` requires `--counts`.

Omit `--counts` to retain the existing normalized-score input format.
