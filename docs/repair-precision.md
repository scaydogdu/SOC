# Brief-change repair precision

```sh
uv run --locked --offline python -m eval.repair_precision EPISODE --rag RAG_RUN --soc SOC_RUN
```

Add `--output REPORT.json` to write the same report to a file. The command reads
both stopped runs and the validated episode package, including the authored
affected-use annotations. It makes no provider call and opens no runtime writer.

The unit remains a decision/chunk pair. For each scheduled brief revision, the
expected set contains the annotated repair chunks. The selected set comes from
the RAG revision's text-search result or the SOC revision's adjacent impact marker.
Precision is the intersection size divided by the selected set's size; no selected
chunks gives a null precision. Expected counts remain visible for empty selections.
Totals sum across decisions. This does not change the established metric to a
per-sentence measure or certify that selected repairs were successfully performed.

Both run manifests must match the public episode and paired settings. Running
metadata, missing scheduled revisions, invalid chunk conventions and invalid RAG
selection records are rejected. The SOC input now additionally goes through the
shared verified read-only ledger reader. Its public episode binding, hash chain,
run ID and pinned chunk convention must agree with the supplied package and run
metadata before any SOC selection is scored. A future chunk cannot be counted as
a retrospective repair.

The report's `provenance` records the SOC run ID, ledger head hash and completed
hash-chain check. `rag_events_authenticated: false` explicitly preserves the
existing RAG event log's weaker provenance. Checking the SOC ledger does not
authenticate `events.jsonl`, validate author judgments, replay all authority rules
or certify run completion, calibration, registration or Pilot B readiness.

The metric reads durable databases and artifacts without modifying them. SQLite
may create transient WAL/shared-memory sidecars while reading its database.
