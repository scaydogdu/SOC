"""Prepare or check a private draft ordering of the offline study matrix."""

import argparse
import json
import os
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

from scripts import study_matrix as planner
from soc.cooperation.standing import successor_policy

FAMILIES = ("openai", "anthropic", "google")
BLOCKS = {"keep": {"keep": 4}, "form-align": {"form": 3, "align": 2}}


def _encode(value: dict) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def _rank(seed: int, phase: str, kind: str, *identity: str) -> tuple[bytes, str]:
    # Domain separation keeps block, condition and reference draws independent.
    # Sorting on the input as a secondary key makes even digest ties deterministic.
    key = json.dumps([seed, phase, kind, *identity], separators=(",", ":"))
    return sha256(key.encode()).digest(), key


def _assignment(tiers: dict, position: int, pilot: bool) -> dict:
    executor, peer, reviewer = (
        FAMILIES[(position - 1 + offset) % len(FAMILIES)] for offset in range(3)
    )
    return {
        "executor_family": executor,
        "peer_family": peer,
        "reviewer_family": reviewer,
        "initial_model": tiers[executor]["member"],
        "successor_model": tiers[executor]["successor"],
        "peer_model": tiers[peer]["member"],
        "reviewer_model": tiers[reviewer]["member"],
        "align_episode_position": None if pilot else position,
        "align_successor_policy": None
        if pilot
        else successor_policy(position, "hidden", paired=True),
    }


def _phase(plan: dict, phase: str, seed: int) -> dict:
    pilot = phase == "pilot_b"
    role = "pilot" if pilot else "evaluation"
    packages = plan["packages"]
    names = sorted(name for name, row in packages.items() if row["role"] == role)
    if (pilot and tuple(names) != planner.PILOTS) or (
        not pilot
        and [name.split("-")[:2] for name in names]
        != [["eval", f"{i:02}"] for i in range(1, 13)]
    ):
        raise ValueError("episode IDs do not determine the planned rotation")
    assignments = {
        name: _assignment(plan["model_tiers"], position, pilot)
        for position, name in enumerate(names, 1)
    }
    stage = plan[phase]
    counts = Counter(row["arm"] for row in stage["slots"])
    if counts != planner.EXPECTED[phase] or stage["counts"] != counts:
        raise ValueError("unexpected study matrix counts")

    groups = defaultdict(list)
    references = []
    seen = set()
    for row in stage["slots"]:
        name, rep, arm = row["episode"], row["replicate"], row["arm"]
        identity = name, rep, row["condition"]
        if (
            name not in assignments
            or row["package_sha256"] != packages[name]["package_sha256"]
            or identity in seen
        ):
            raise ValueError("duplicate slot or mismatched episode seal")
        seen.add(identity)
        if arm == "reference":
            if (
                row["block"] is not None
                or rep != 0
                or row["condition"] not in planner.REFERENCES
            ):
                raise ValueError("invalid reference slot")
            references.append(row)
            continue
        lane = "keep" if arm == "keep" else "form-align"
        if row["block"] != f"{lane}/{name}/{rep}":
            raise ValueError("slot assigned outside its paired block")
        groups[row["block"]].append(row)

    blocks = []
    for lane, arms in BLOCKS.items():
        keys = [
            f"{lane}/{name}/{rep}" for name in names for rep in range(1 if pilot else 3)
        ]
        for key in sorted(keys, key=lambda k: _rank(seed, phase, "block", k)):
            rows = groups[key]
            if Counter(row["arm"] for row in rows) != arms:
                raise ValueError("incomplete paired block")
            rows.sort(
                key=lambda row: _rank(seed, phase, "condition", key, row["condition"])
            )
            blocks.append({"block": key, "slots": rows})
    references.sort(
        key=lambda row: _rank(
            seed, phase, "reference", row["episode"], row["condition"]
        )
    )
    return {
        "counts": stage["counts"],
        "assignments": assignments,
        "blocks": blocks,
        "references": references,
    }


def schedule(root: Path, *, seed: int) -> dict:
    """Assign ranks independently of source array order, keeping intact slot records."""
    if type(seed) is not int:
        raise ValueError("an explicit integer seed is required")
    plan = planner.matrix(root)
    if (
        plan["planning_only"] is not True
        or plan["registered"] is not False
        or plan["authorizes_execution"] is not False
    ):
        raise ValueError("only an unregistered planning matrix is accepted")
    return {
        "schema_version": 1,
        "planning_only": True,
        "registered": False,
        "authorizes_execution": False,
        "study_snapshot_sha256": plan["study_snapshot_sha256"],
        "matrix_sha256": sha256(_encode(plan)).hexdigest(),
        "order_script_sha256": planner.study.checksum(Path(__file__)),
        "seed": seed,
        "ranking": (
            "Ascending SHA-256 over compact JSON arrays [seed, phase, kind, ...identity]. "
            "Rank blocks separately for Keep and Form/Align by block ID, then conditions "
            "by block ID and condition. Rank references separately by episode and condition "
            "for idle capacity. The order gives no start times."
        ),
        "rotation": {
            "provisional": True,
            "families": list(FAMILIES),
            "scope": (
                "Cycle executor, peer and reviewer by numbered episode in each phase. "
                "The assignment applies to all triad conditions and replicates for that "
                "episode. Pilot Align transfer positions remain unassigned."
            ),
        },
        **{phase: _phase(plan, phase, seed) for phase in planner.EXPECTED},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, required=True)
    output = parser.add_mutually_exclusive_group(required=True)
    output.add_argument("--write", type=Path)
    output.add_argument("--check", type=Path)
    args = parser.parse_args()
    path = args.write or args.check
    root = planner.study.ROOT
    if path.is_symlink() or path.resolve().is_relative_to(root.resolve()):
        parser.error("use a private path outside the repository")
    data = _encode(schedule(root, seed=args.seed))
    if args.write:
        descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, "wb") as target:
            target.write(data)
    elif not path.is_file() or path.stat().st_mode & 0o077 or path.read_bytes() != data:
        parser.error("private draft differs from the seed or current study inputs")
    print("Private unregistered draft order SHA-256", sha256(data).hexdigest())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
