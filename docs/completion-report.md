# Completion and output coverage

```sh
uv run --locked --offline python -m eval.completion PUBLIC_EPISODE STOPPED_RUN
```

This descriptive report keeps the recorded run status separate from retained
output coverage. It reads only the public episode files and saved run artifacts;
private preference keys, evaluation seeds and judgment labels are not required.
It uses the same snapshot reader as evaluation, including episode binding,
checkpoint/output checks and the active-run lock. Stop a live writer before use.

Every scheduled chunk and sentence stays in the denominator, including work from
blocked, failed, unverified and budget-exhausted runs. Per-chunk records list
missing sentence IDs and blank sentence IDs separately. An empty or whitespace-only
translation is blank; a missing record is missing. Nonblank text is present
regardless of its quality. `sentence_coverage` is nonblank scheduled sentences
divided by all scheduled sentences.

- `reported_status` and `reported_completed` reflect the saved run metadata.
- `output_complete` requires nonblank output for every scheduled sentence.
- `completion_claim_consistent` is false if metadata says `completed` but output
  is incomplete. Full output in a blocked run does not change its recorded status.
- `candidate_source` identifies the published output, SOC ledger or RAG journal
  used by the existing snapshot reader. Checkpoints can retain work not yet
  published after an interruption.
- `snapshot_sha256` fingerprints the saved metadata, selected output source and
  candidate outputs used in the report. It is provenance, not a freeze approval.

No translation text is included in the report. Completion and nonblank coverage
do not establish correctness, gate acceptance, successful prompt delivery or pilot
readiness. This diagnostic does not replace the independent scoring pass or select
a primary outcome definition. Published-only runs retain the snapshot reader's
existing weaker provenance; they do not gain ledger verification from this report.

The command opens no runtime writer and changes no durable run data. SQLite may
create transient WAL/shared-memory sidecars while reading a ledger; verification
checks preserve the main databases and retained input/output artifacts.
