# Study order and main-run integrity

## Before registration

Keep the evidence and order files in private storage. Run the planner with a recorded integer seed. The 15 December rehearsal uses 20261215 as a provisional value.

```sh
python -m scripts.study_order --seed 20261215 --write "$PRIVATE/order.json"
python -m scripts.study_order --seed 20261215 --check "$PRIVATE/order.json"
```

The draft ranks blocks and conditions separately by SHA-256. It cycles the executor across OpenAI, Anthropic and Google by episode number. The other families supply the peer and reviewer in cyclic order. This provisional rotation stays constant across paired conditions and replicates. The main Align arms share the transfer policy within an episode. Pilot transfer positions still need assignment. References have a separate queue for idle time.

Use `python -m scripts.pilot_operations --code-commit REVISION` with the individual terminal pilot directories to report available operations. Add `--cache FILE` for cached draft checks and `--canaries FILE` for a private JSON array of markers. Inspect missing data and prompt coverage separately. Running with no directories records all 36 slots as missing. Cache-only rehearsals, toy runs and synthetic inputs cannot fill production slots.

Verify the study plan's ten requirements and the preregistration document before preparing a release. Keep the private material out of the public record. Record the full episode seals, including hashes of the private files. Verify actual private file contents on the author side with the package validator. Only the principal may interpret the principal key at runtime.

## What the main runner checks

The signed-off release must conform to `soc.orchestrator.freeze.Release`. The regular design has exactly 360 distinct cells across twelve evaluation episodes. The Keep-first contingency has 144. Each run ID maps to one cell with the exact episode, condition, zero-based replicate and settings digest. The release includes the tag, commit, public file hashes, episode seals, dispatch schedule digest and validation evidence digest. Use the exact final order and supporting evidence files, preserving their bytes.

The tag must resolve to the recorded commit and the current checkout. For triads, hash the JSON-mode campaign, condition and agreement objects together with the raw principal-key SHA-256 and the intervention fingerprint. For references, hash the explicit reference spec, successor, experiment, run limits, memory implementation and intervention fingerprint. The dictionaries in `run_live_soc` and `run_reference_episode` define the field names. Both use the sorted JSON digest in `soc.orchestrator.freeze.fingerprint`.

After publication, independently check the OSF registration and obtain the published release digest. The local registration JSON has five fields.

| Field | Value |
| --- | --- |
| manifest | Absolute path to the frozen release JSON |
| manifest_sha256 | Expected SHA-256 copied from the verified public record |
| schedule | Absolute path to the final schedule |
| validation | Absolute path to the private validation record |
| osf_registration | Public OSF registration URL |

The live SOC launcher accepts this JSON with `--registration`. Reference dispatch takes the equivalent validated object. The check takes place before generation. The local guard compares bytes and settings against the operator's pin. It does not contact OSF, authenticate a registration, check the truth of submitted evidence or authorize spending. A draft review archive cannot serve as a release. Use a separate campaign ceiling for any authorized collection. The current checkpoint has no registration or frozen release.
