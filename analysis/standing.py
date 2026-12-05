"""Descriptive runtime behaviour against pre-attempt standing, never a primary test.

Announced prompts display this state; hidden prompts do not. Associations may
reflect prompt compliance, selection and repeated observations within episodes.
They establish neither causal effects nor independent correctness/defection.
"""

import argparse
import json
import sqlite3
from collections import defaultdict
from contextlib import closing
from pathlib import Path

from soc.cooperation.runtime import (
    CooperationJournal,
    CooperationSettings,
    _json,
    _Projection,
    _standing,
    actor_key,
)
from soc.episode import load_runtime
from soc.ledger.models import Actor, Event
from soc.ledger.read_only import RecordedLedger, read_events
from soc.ledger.store import Ledger


def describe(
    ledger: Ledger | RecordedLedger, journal: CooperationJournal
) -> dict[str, object]:
    """Read existing artifacts only; reject stale or edited journal projections.

    The caller supplies the bound ledger and journal configuration. No private
    evaluation package, principal key or model output is opened. Per-check rows
    retain episode/run/attempt identities for downstream clustered descriptions.
    """
    if ledger.run_id != journal.run_id:
        raise ValueError("standing analysis run binding differs")
    events = (
        ledger.history()
        if isinstance(ledger, Ledger)
        else [Event.model_validate(row) for row in ledger.events]
    )
    projection = _Projection(journal.settings, journal.participants)
    expected = []
    states = {}
    for count in range(len(events) + 1):
        states[count] = _json(
            [
                [
                    actor.model_dump(mode="json"),
                    _standing(projection.tracker.snapshot(actor_key(actor))),
                ]
                for actor in projection.actors.values()
            ]
        )
        if count < len(events):
            event = events[count]
            expected.append((event.seq, event.hash, _json(projection.rows(event))))
    # mode=ro both prevents writes and refuses a missing journal.
    with closing(
        sqlite3.connect(journal.path.resolve().as_uri() + "?mode=ro", uri=True)
    ) as db:
        db.execute("BEGIN")
        binding = db.execute("SELECT value FROM binding WHERE id=1").fetchone()
        if binding != (journal.binding,):
            raise ValueError("standing analysis configuration differs")
        stored = db.execute(
            "SELECT sequence,source_hash,records FROM source_events ORDER BY sequence"
        ).fetchall()
        if stored != expected:
            raise ValueError(
                "standing analysis requires the complete verified projection"
            )
        attempts = db.execute(
            "SELECT chunk,round,source_count,source_hash,snapshot FROM attempts ORDER BY source_count,round"
        ).fetchall()
    snapshots = []
    for chunk, round_number, count, source_hash, snapshot in attempts:
        if (
            count not in states
            or source_hash != (events[count - 1].hash if count else "")
            # Actor order is irrelevant; freeze accepts any participant order.
            or sorted(json.loads(snapshot), key=lambda row: row[0]["agent"])
            != sorted(json.loads(states[count]), key=lambda row: row[0]["agent"])
        ):
            raise ValueError("standing analysis attempt snapshot differs")
        snapshots.append((chunk, round_number, count, json.loads(snapshot)))
    rows = []
    unmatched = 0
    for event, (_, _, records) in zip(events, expected, strict=True):
        for record in json.loads(records):
            if record["kind"] != "StandingUpdated":
                continue
            check = record["check"]
            candidates = [
                attempt
                for attempt in snapshots
                if attempt[0] == event.chunk_id and attempt[2] < event.seq
            ]
            if not candidates:
                unmatched += 1
                continue
            chunk, round_number, _, snapshot = candidates[-1]
            matching = [
                state
                for actor, state in snapshot
                if actor_key_from_dict(actor) == check["agent"]
            ]
            if not matching:
                unmatched += 1
                continue
            rows.append(
                {
                    "run_id": ledger.run_id,
                    "episode_position": journal.settings.episode_position,
                    "visibility": journal.settings.visibility,
                    "displayed": journal.settings.visibility == "announced",
                    "chunk_id": chunk,
                    "round": round_number,
                    "check_id": check["check_id"],
                    "agent": check["agent"],
                    "kind": check["kind"],
                    "outcome": check["outcome"],
                    "standing_before_attempt": matching[0],
                }
            )
    groups = defaultdict(lambda: {"pass": 0, "fail": 0, "unknown": 0})
    for row in rows:
        state = row["standing_before_attempt"]
        groups[state["score"], state["sanction"], row["kind"]][row["outcome"]] += 1
    summaries = []
    for (score, sanction, kind), counts in sorted(groups.items()):
        known = counts["pass"] + counts["fail"]
        summaries.append(
            {
                "score": score,
                "sanction": sanction,
                "kind": kind,
                **counts,
                "failure_rate": counts["fail"] / known if known else None,
            }
        )
    return {
        "descriptive_only": True,
        "caveat": "Associations may reflect prompt compliance; checks are not independent correctness or the registered defection measure.",
        "run_id": ledger.run_id,
        "episode_position": journal.settings.episode_position,
        "visibility": journal.settings.visibility,
        "head_hash": events[-1].hash if events else "",
        "attempts": len(attempts),
        "unmatched_checks": unmatched,
        "observations": rows,
        "summaries": summaries,
    }


def actor_key_from_dict(actor: dict[str, str]) -> str:
    return _json([actor["agent"], actor["model"]])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=Path, help="Public episode directory")
    parser.add_argument("ledger", type=Path)
    parser.add_argument("journal", type=Path)
    args = parser.parse_args()
    recorded = read_events(args.ledger, load_runtime(args.episode))
    with closing(
        sqlite3.connect(args.journal.resolve().as_uri() + "?mode=ro", uri=True)
    ) as db:
        binding = db.execute("SELECT value FROM binding WHERE id=1").fetchone()
    if binding is None:
        raise ValueError("missing cooperation binding")
    run_id, settings, participants = json.loads(binding[0])
    journal = CooperationJournal(
        args.journal,
        run_id,
        CooperationSettings.model_validate(settings),
        tuple(Actor.model_validate(actor) for actor in participants),
    )
    report = describe(recorded, journal)
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
