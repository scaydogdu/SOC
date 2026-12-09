"""Generate public, scripted audit fixtures through the real ledger API."""

import json
from pathlib import Path

from soc.ledger.models import (
    Actor,
    ChunkBuilt,
    Commitment,
    DecisionSubject,
    DecisionUse,
    ExecutorRebound,
    GateFinding,
    OperationAuthority,
    Quote,
    Rule,
    Ruling,
    RulingApproval,
    RulingBallot,
    VersionRef,
)
from soc.orchestrator.ledger import open_run_ledger

TOY = Path(__file__).resolve().parents[2] / "data/episodes/toy"
# parents[2] is repository root (analysis/semantic/fixtures.py).
CLIENT = Actor(agent="client", model="human", role="principal")
WORKER = Actor(agent="worker", model="model-a", role="worker")
VOTERS = ["worker", "second", "reviewer"]


def generate(root: Path):
    root.mkdir(parents=True, exist_ok=True)
    manifest = []
    for name in (
        "history",
        "sites",
        "scope",
        "no-authority",
        "normative",
        "provisional",
        "unresolved",
        "revocation",
        "strength",
        "overturn-sites",
        "overturn-adjacent",
    ):
        run = root / name
        run.mkdir(exist_ok=True)
        if (run / "ledger.sqlite").exists():
            raise FileExistsError(run / "ledger.sqlite")
        authority = (
            None
            if name == "no-authority"
            else OperationAuthority(operation="toy", principal="client")
        )
        triad = name in {
            "normative",
            "provisional",
            "unresolved",
            "overturn-sites",
            "overturn-adjacent",
        }
        actor = WORKER if triad else CLIENT
        with open_run_ledger(TOY, run / "ledger.sqlite", name, authority=authority) as (
            episode,
            ledger,
        ):
            identity = Commitment(
                id="D1",
                operation="toy",
                owner=actor.agent,
                debtor="client",
                creditor="reader",
                authority="triad" if triad else ("principal" if authority else None),
                subject=None
                if name in {"scope", "no-authority"}
                else DecisionSubject(
                    kind="normative" if name == "normative" else "term",
                    key="access token",
                ),
            )
            sites = [s.id for s in episode.source if "access token" in s.scope_keys]
            ruling = Ruling(
                scope=["access token", "refresh token"]
                if name == "scope"
                else ["access token"],
                rendering="erişim jetonu",
                source_quote=Quote(sentence_id="9999-1-s01", text="access token"),
                rule=Rule(kind="term", parameters={"term": "access token"}),
                rationale="Scripted semantic audit fixture",
                evidence=["source:9999-1-s01", "brief:B1"],
                proposer="worker",
                ratifier=actor.agent,
                consistency="ONE" if triad else ("SERIAL" if authority else "ONE"),
                state="provisional" if triad else "ratified",
                sentence_ids=None if name in {"scope", "no-authority"} else sites,
            )

            def approve(value, authority=authority, triad=triad):
                if not authority:
                    return {}
                supporters = VOTERS[:1] if value.state == "provisional" else VOTERS[:2]
                approval = RulingApproval(
                    operation="toy",
                    triad=VOTERS if triad else [],
                    approvers=supporters if triad else ["client"],
                )
                return {
                    "approval": approval,
                    "ballots": tuple(
                        RulingBallot(
                            voter=v, choice=value.rendering if v in supporters else None
                        )
                        for v in VOTERS
                    )
                    if triad
                    else (),
                }

            first = (
                ledger.propose(actor, identity, ruling, "propose", **approve(ruling))
                if triad
                else ledger.ratify(
                    actor, identity, 0, ruling, "ratify", **approve(ruling)
                )
            )
            observed = first.seq
            numbers = {}
            executor = [WORKER]

            def build(
                chunk,
                version=1,
                snapshot=None,
                site=None,
                numbers=numbers,
                observed=observed,
                ruling=ruling,
                executor=executor,
            ):
                count = numbers.get(chunk, 0) + 1
                ref = VersionRef(commitment_id="D1", version=version)
                ledger.record(
                    executor[0],
                    ChunkBuilt(
                        ledger_version=observed if snapshot is None else snapshot,
                        uses=[ref],
                        decisions={"D1": ruling.rendering},
                        build_number=count,
                        output_ref=f"{chunk}-{count}.json",
                        use_sites=[DecisionUse(ref=ref, sentence_id=site)]
                        if site
                        else [],
                    ),
                    chunk_id=chunk,
                    base_build=count - 1,
                )
                numbers[chunk] = count

            def gate(chunk, findings=(), numbers=numbers):
                ledger.check_builds(
                    WORKER, {chunk: numbers[chunk]}, evaluate=lambda *_: findings
                )

            if name in {"overturn-sites", "overturn-adjacent"}:
                build("chunk-1", site="9999-1-s01")
                gate("chunk-1")
                new = ruling.model_copy(
                    update={
                        "state": "amended",
                        "consistency": "QUORUM",
                        "sentence_ids": ["9999-1-s01"],
                        "evidence": [*ruling.evidence, "source:9999-2-s01"],
                    }
                )
                revision = ledger.transition(
                    "Revised",
                    actor,
                    "D1",
                    1,
                    new,
                    "narrow provisional sites",
                    **approve(new),
                )
                gate("chunk-1")  # Closest reachable gate after the atomic transition.
                if name == "overturn-adjacent":
                    build("chunk-1", snapshot=observed, site="9999-1-s01")
                    gate("chunk-1")
            elif triad:
                for i in range(1, 5):
                    build(f"chunk-{i}")
                    gate(f"chunk-{i}")
                if name == "unresolved":
                    manifest.append(
                        {
                            "run": str(run.resolve()),
                            "episode": str(TOY.resolve()),
                            "source": "scripted",
                            "authority": True,
                        }
                    )
                    continue
                new = ruling.model_copy(
                    update={
                        "state": "amended",
                        "consistency": "QUORUM",
                        "rendering": "erişim belirteci",
                        "evidence": [*ruling.evidence, "source:9999-2-s01"],
                    }
                )
                revision = ledger.transition(
                    "Revised", actor, "D1", 1, new, "overturn", **approve(new)
                )
                gate("chunk-1")
                build("chunk-4")  # Late build against the original snapshot.
                gate("chunk-4")
                build("chunk-1", 2, revision.seq)
                gate("chunk-1")
            else:
                build("chunk-1", site="9999-1-s01")
                gate("chunk-1")
                if name == "sites":
                    build("chunk-2", site="9999-1-s03")
                    new = ruling.model_copy(update={"sentence_ids": ["9999-1-s01"]})
                elif name == "scope":
                    # Client appears in chunk 3 but access token does not govern this use site.
                    sid = next(
                        s.id
                        for s in episode.source
                        if "refresh token" in s.scope_keys
                        and "access token" not in s.scope_keys
                    )
                    chunk = next(
                        f"chunk-{i}"
                        for i, c in enumerate(episode.events.chunks, 1)
                        if sid in c.sentence_ids
                    )
                    build(chunk, site=sid)
                    new = ruling.model_copy(update={"scope": ["access token"]})
                elif name == "revocation":
                    new = ruling.model_copy(update={"state": "revoked"})
                elif name == "strength":
                    new = ruling.model_copy(update={"strength": "should"})
                else:
                    new = ruling.model_copy(update={"rendering": "erişim belirteci"})
                executor[0] = WORKER.model_copy(update={"model": "model-small"})
                ledger.record(
                    executor[0],
                    ExecutorRebound(
                        old_model="model-a",
                        new_model="model-small",
                        ledger_version=ledger.snapshot().ledger_version,
                    ),
                )
                second = ledger.transition(
                    "Revoked" if name == "revocation" else "Revised",
                    actor,
                    "D1",
                    1,
                    new,
                    "revise",
                    **approve(new),
                )
                for chunk in list(numbers):
                    gate(chunk)
                if name == "history":
                    restored = ledger.transition(
                        "Revised",
                        actor,
                        "D1",
                        2,
                        ruling,
                        "restore rendering",
                        **approve(ruling),
                    )
                    gate(
                        "chunk-1"
                    )  # Persistent mark differs from current-only semantics.
                    build("chunk-1", snapshot=observed)
                    gate("chunk-1")
                    build("chunk-1", 3, restored.seq)
                    gate(
                        "chunk-1",
                        [
                            GateFinding(
                                rule="meaning",
                                detail="Missing model",
                                outcome="unknown",
                                strength="must",
                            )
                        ],
                    )
                elif name == "sites":
                    ledger.repair_request(WORKER, "chunk-2", "review")
                    build("chunk-2", snapshot=observed, site="9999-1-s03")
                    gate("chunk-2")
                elif name == "no-authority":
                    build("chunk-1", 2, second.seq)
                    gate(
                        "chunk-1",
                        [
                            GateFinding(
                                rule="term",
                                detail="Advisory",
                                outcome="warning",
                                strength="should",
                            )
                        ],
                    )
        manifest.append(
            {
                "run": str(run.resolve()),
                "episode": str(TOY.resolve()),
                "source": "scripted",
                "authority": authority is not None,
            }
        )
    for row in manifest:
        (Path(row["run"]) / "semantic_source.json").write_text(
            json.dumps(row, sort_keys=True) + "\n"
        )
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest
