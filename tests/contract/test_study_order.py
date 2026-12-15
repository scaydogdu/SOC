"""Private draft ordering against the same synthetic inventory as the matrix tests."""

import json
import sys
from collections import Counter
from hashlib import sha256

import pytest

from scripts import study_order as order
from tests.contract.test_study_matrix import draft as draft


def test_order_keeps_all_slots_and_matches_roles_within_each_episode(draft, tmp_path):
    source = order.planner.matrix(tmp_path)
    plan = order.schedule(tmp_path, seed=0)
    assert (
        plan["matrix_sha256"]
        == sha256(
            (json.dumps(source, indent=2, sort_keys=True) + "\n").encode()
        ).hexdigest()
    )
    assert plan["study_snapshot_sha256"] == source["study_snapshot_sha256"]
    assert (
        plan["planning_only"]
        and not plan["registered"]
        and not plan["authorizes_execution"]
    )
    assert plan["rotation"]["provisional"]
    assert "run_id" not in json.dumps(plan)
    for phase, runs, per_lane, refs in (("pilot_b", 36, 3, 9), ("main", 360, 36, 36)):
        stage = plan[phase]
        assert stage["counts"] == source[phase]["counts"]
        blocks = stage["blocks"]
        assert len(blocks) == 2 * per_lane
        assert len(stage["references"]) == refs
        assert all(
            s["block"] is None and s["effort"] is None for s in stage["references"]
        )
        slots = [s for b in blocks for s in b["slots"]] + stage["references"]
        assert len(slots) == runs
        assert Counter(json.dumps(s, sort_keys=True) for s in slots) == Counter(
            json.dumps(s, sort_keys=True) for s in source[phase]["slots"]
        )
        for index, block in enumerate(blocks):
            assert {row["block"] for row in block["slots"]} == {block["block"]}
            assert len(block["slots"]) == (4 if index < per_lane else 5)
        cycle = ["openai", "anthropic", "google"]
        for position, (name, assignment) in enumerate(stage["assignments"].items(), 1):
            assert int(name.split("-")[1]) == position
            assert [
                assignment[f"{role}_family"]
                for role in ("executor", "peer", "reviewer")
            ] == cycle
            tiers = source["model_tiers"]
            assert assignment["initial_model"] == tiers[cycle[0]]["member"]
            assert assignment["successor_model"] == tiers[cycle[0]]["successor"]
            assert assignment["peer_model"] == tiers[cycle[1]]["member"]
            assert assignment["reviewer_model"] == tiers[cycle[2]]["member"]
            cycle = cycle[1:] + cycle[:1]
            if phase == "pilot_b":
                assert assignment["align_episode_position"] is None
                assert assignment["align_successor_policy"] is None
            else:
                assert assignment["align_episode_position"] == position
                assert assignment["align_successor_policy"] == (
                    "inherit" if position <= 6 else "fresh"
                )


def test_ranks_reproduce_from_explicit_seed_and_ignore_input_array_order(
    draft, tmp_path, monkeypatch
):
    matrix = order.planner.matrix(tmp_path)
    monkeypatch.setattr(order.planner, "matrix", lambda root: matrix)
    first = order.schedule(tmp_path, seed=72)
    assert first == order.schedule(tmp_path, seed=72)
    second = order.schedule(tmp_path, seed=73)
    for phase in order.planner.EXPECTED:
        before, after = first[phase], second[phase]
        assert before["assignments"] == after["assignments"]
        layouts = [
            {b["block"]: b["slots"] for b in stage["blocks"]}
            for stage in (before, after)
        ]
        assert list(layouts[0]) != list(layouts[1])
        assert layouts[0] != layouts[1]
        assert before["references"] != after["references"]

        def rank(*args, phase=phase):
            return sha256(
                json.dumps([72, phase, *args], separators=(",", ":")).encode()
            ).digest()

        for lane in ("keep", "form-align"):
            keys = [k for k in layouts[0] if k.startswith(lane + "/")]
            assert keys == sorted(keys, key=lambda k: rank("block", k))
        for key, slots in layouts[0].items():
            assert slots == sorted(
                slots, key=lambda s: rank("condition", key, s["condition"])
            )
        matrix[phase]["slots"].reverse()
    reversed_input = order.schedule(tmp_path, seed=72)
    assert reversed_input["matrix_sha256"] != first["matrix_sha256"]
    for phase in order.planner.EXPECTED:
        assert reversed_input[phase] == first[phase]
    with pytest.raises(ValueError, match="integer seed"):
        order.schedule(tmp_path, seed=True)


def test_drift_checks_prevent_stale_private_order_or_overwrites(
    draft, tmp_path, monkeypatch, capsys
):
    def cli(*args):
        monkeypatch.setattr(sys, "argv", ["study_order", *map(str, args)])
        return order.main()

    private = tmp_path.parent / (tmp_path.name + "-private-order.json")
    with pytest.raises(SystemExit):
        cli("--write", private)
    with pytest.raises(SystemExit):
        cli("--seed", 11, "--write", tmp_path / "order.json")
    assert cli("--seed", 11, "--write", private) == 0
    assert private.stat().st_mode & 0o777 == 0o600
    assert sha256(private.read_bytes()).hexdigest() in capsys.readouterr().out
    with pytest.raises(FileExistsError):
        cli("--seed", 11, "--write", private)
    assert cli("--seed", 11, "--check", private) == 0
    with pytest.raises(SystemExit):
        cli("--seed", 12, "--check", private)
    link = private.with_suffix(".link")
    link.symlink_to(private)
    with pytest.raises(SystemExit):
        cli("--seed", 11, "--check", link)
    (tmp_path / "prompts" / "extra.txt").write_text("changed")
    with pytest.raises(SystemExit):
        cli("--seed", 11, "--check", private)


def test_order_fails_closed_on_invalid_bindings_or_duplicated_slots(
    draft, tmp_path, monkeypatch
):
    source = order.planner.matrix(tmp_path)
    monkeypatch.setattr(order.planner, "matrix", lambda root: source)
    slots = source["main"]["slots"]
    original = slots[0]
    for invalid in (
        slots[1],
        original | {"package_sha256": "0" * 64},
        original | {"block": "wrong"},
    ):
        slots[0] = invalid
        with pytest.raises(ValueError):
            order.schedule(tmp_path, seed=11)
    slots[0] = original
    source["registered"] = True
    with pytest.raises(ValueError, match="unregistered"):
        order.schedule(tmp_path, seed=11)
