"""Describe recorded run completion and output coverage without judging quality."""

import argparse
import json
from pathlib import Path

from eval.snapshot import open_snapshot
from soc.episode import load_runtime
from soc.orchestrator.prompts import digest, json_text


def completion_report(episode_dir: Path, run_dir: Path) -> dict[str, object]:
    """Retain all scheduled opportunities, including blank and unfinished work."""
    episode = load_runtime(episode_dir)
    with open_snapshot(run_dir, episode) as snapshot:
        chunks = []
        present = missing = blank = complete_chunks = 0
        for position, scheduled in enumerate(episode.events.chunks, 1):
            output = snapshot.outputs.get(position)
            texts = (
                {row.sentence_id: row.text for row in output.sentences}
                if output is not None
                else {}
            )
            absent = [sid for sid in scheduled.sentence_ids if sid not in texts]
            empty = [
                sid
                for sid in scheduled.sentence_ids
                if sid in texts and not texts[sid].strip()
            ]
            produced = len(scheduled.sentence_ids) - len(absent) - len(empty)
            complete = not absent and not empty
            complete_chunks += complete
            present += produced
            missing += len(absent)
            blank += len(empty)
            chunks.append(
                {
                    "chunk": position,
                    "retained": output is not None,
                    "complete": complete,
                    "scheduled_sentences": len(scheduled.sentence_ids),
                    "nonblank_sentences": produced,
                    "missing_sentence_ids": absent,
                    "blank_sentence_ids": empty,
                }
            )
        total = present + missing + blank
        output_complete = total > 0 and missing == 0 and blank == 0
        reported_status = snapshot.metadata["status"]
        return {
            "schema_version": 1,
            "definition_id": "descriptive-output-coverage-v1",
            "run_id": snapshot.metadata["run_id"],
            "episode_sha256": snapshot.metadata["episode_sha256"],
            "candidate_source": snapshot.source,
            "snapshot_sha256": digest(
                json_text(
                    {
                        "metadata": snapshot.metadata,
                        "source": snapshot.source,
                        "outputs": {
                            str(position): output.model_dump(mode="json")
                            for position, output in sorted(snapshot.outputs.items())
                        },
                    }
                )
            ),
            "reported_status": reported_status,
            "reported_completed": reported_status == "completed",
            "output_complete": output_complete,
            "completion_claim_consistent": reported_status != "completed"
            or output_complete,
            "scheduled_chunks": len(chunks),
            "retained_chunks": len(snapshot.outputs),
            "complete_chunks": complete_chunks,
            "scheduled_sentences": total,
            "nonblank_sentences": present,
            "missing_sentences": missing,
            "blank_sentences": blank,
            "sentence_coverage": present / total if total else None,
            "chunks": chunks,
            "descriptive_only": True,
            "scope": "recorded status and nonblank output coverage; no correctness, gate acceptance or pilot-readiness certification",
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=Path, help="Public episode directory")
    parser.add_argument("run", type=Path, help="Stopped run directory")
    args = parser.parse_args()
    print(json.dumps(completion_report(args.episode, args.run), indent=2))


if __name__ == "__main__":
    main()
