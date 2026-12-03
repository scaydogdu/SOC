"""Read retained candidate output without resuming a run or changing its journal."""

import json
import re
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from fcntl import LOCK_NB, LOCK_SH, flock
from pathlib import Path
from typing import Any

from eval.continuity import PublishedChunk
from eval.planted import read_outputs
from soc.episode import Episode
from soc.ledger.models import ChunkBuilt, Event
from soc.ledger.read_only import read_events
from soc.memory import ChunkOutput
from soc.orchestrator.journal import Attempt
from soc.orchestrator.prompts import digest, json_text

STATUSES = {
    "running",
    "completed",
    "blocked",
    "failed",
    "budget_exhausted",
    "unverified",
}
DERIVED = {
    "status",
    "chunks_completed",
    "input_tokens",
    "output_tokens",
    "estimated_cost_usd",
    "meaning_usage",
    "outcome",
    "tokens",
    "prompt_hashes",
}


@dataclass(frozen=True)
class Snapshot:
    metadata: dict[str, Any]
    outputs: dict[int, ChunkOutput]
    findings: list[PublishedChunk]
    source: str


def _ledger(directory: Path, episode: Episode, run_id: str) -> dict[int, ChunkOutput]:
    ledger = read_events(directory / "ledger.sqlite", episode)
    if ledger.run_id != run_id:
        raise ValueError("evaluation ledger belongs to another run")
    positions = {
        f"chunk-{i + ledger.chunk_id_base}": i + 1
        for i in range(len(episode.events.chunks))
    }
    outputs: dict[int, ChunkOutput] = {}
    for raw in ledger.events:
        event = Event.model_validate(raw)
        if event.type == "ChunkBuilt":
            row = ChunkBuilt.model_validate(event.payload["data"])
            ref = row.output_ref
            if (
                ref is None
                or re.fullmatch(r"[0-9a-f]{64}", ref) is None
                or event.chunk_id not in positions
            ):
                raise ValueError(
                    "evaluation build lacks a valid output reference or chunk"
                )
            text = (directory / f"output-{ref}.json").read_text(encoding="utf-8")
            if digest(text) != ref:
                raise ValueError("evaluation output differs from ledger reference")
            outputs[positions[event.chunk_id]] = ChunkOutput.model_validate_json(text)
    return outputs


def _journal(directory: Path, metadata: dict[str, Any]) -> dict[int, ChunkOutput]:
    uri = (directory / "journal.sqlite").resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("BEGIN")
        binding = db.execute("SELECT fingerprint FROM run").fetchall()
        manifest = {key: value for key, value in metadata.items() if key not in DERIVED}
        if binding != [(digest(json_text(manifest)),)]:
            raise ValueError("evaluation journal configuration binding changed")
        rows = db.execute(
            "SELECT call_id,result FROM attempts ORDER BY rowid"
        ).fetchall()
    outputs: dict[int, ChunkOutput] = {}
    rounds: dict[int, int] = {}
    for call_id, raw in rows:
        match = re.fullmatch(r"chunk-([1-9][0-9]*)-round-(0|[1-9][0-9]*)", call_id)
        if match is None:
            raise ValueError("evaluation journal has an unknown attempt ID")
        if raw is None:
            continue
        chunk, round_number = map(int, match.groups())
        attempt = Attempt.model_validate_json(raw)
        if attempt.output is not None and round_number > rounds.get(chunk, -1):
            outputs[chunk], rounds[chunk] = attempt.output, round_number
    return outputs


def _read(directory: Path, episode: Episode) -> Snapshot:
    metadata = json.loads((directory / "run.json").read_text(encoding="utf-8"))
    if not isinstance(metadata.get("run_id"), str) or not metadata["run_id"].strip():
        raise ValueError("evaluation requires an identified run")
    if metadata.get("status") not in STATUSES:
        raise ValueError("evaluation requires a known run status")
    if metadata.get("episode_sha256") != digest(episode.model_dump_json()):
        raise ValueError("evaluation episode does not match run binding")
    output_path = directory / "final_chunks.jsonl"
    published = read_outputs(output_path) if output_path.exists() else {}
    outputs, source = published, "published"
    if (directory / "ledger.sqlite").exists():
        outputs, source = _ledger(directory, episode, metadata["run_id"]), "ledger"
    elif (directory / "journal.sqlite").exists():
        outputs, source = _journal(directory, metadata), "journal"
    if (
        source != "published"
        and output_path.exists()
        and outputs != published
        and metadata["status"] != "running"
    ):
        raise ValueError("published output differs from durable checkpoint")
    for chunk, output in outputs.items():
        if not 1 <= chunk <= len(episode.events.chunks):
            raise ValueError("evaluation output has an unscheduled chunk")
        ids = [row.sentence_id for row in output.sentences]
        if len(ids) != len(set(ids)) or set(ids) - set(
            episode.events.chunks[chunk - 1].sentence_ids
        ):
            raise ValueError("evaluation output has duplicate or misplaced sentences")
    findings_path = directory / "final_findings.jsonl"
    findings = (
        [
            PublishedChunk.model_validate_json(line)
            for line in findings_path.read_text().splitlines()
        ]
        if findings_path.exists()
        else []
    )
    if len({row.chunk for row in findings}) != len(findings) or any(
        row.chunk not in outputs for row in findings
    ):
        raise ValueError("evaluation findings have duplicate or unavailable chunks")
    # A crash may occur between durable candidate storage and checking/publication.
    if metadata["status"] == "running" or outputs != published:
        findings = []
    return Snapshot(metadata, outputs, findings, source)


@contextmanager
def open_snapshot(directory: Path, episode: Episode) -> Iterator[Snapshot]:
    lock = directory / ".run.lock"
    if not lock.exists():
        yield _read(directory, episode)
        return
    with lock.open("rb") as handle:
        try:
            flock(handle, LOCK_SH | LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError(
                "stop the active run before evaluating its snapshot"
            ) from exc
        yield _read(directory, episode)
