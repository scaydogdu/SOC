"""Plan the Pilot B and main matrices offline. Never starts or authorizes runs."""

import argparse
import json
import re
from collections import Counter
from itertools import permutations
from pathlib import Path
from types import SimpleNamespace

import yaml

from analysis.pilot_b import PILOTS, REFERENCES
from analysis.pipeline import AnalysisSpec
from eval.author_review import fingerprint
from eval.judges import Panel
from eval.private import PUBLIC_FILES
from scripts import study_snapshot as study
from soc.cooperation.runtime import CooperationSettings
from soc.cooperation.standing import CooperationPolicy
from soc.orchestrator.live import LiveConfig, SOCCondition
from soc.orchestrator.prompts import digest
from soc.providers.models import Mode

EXPECTED = {
    "pilot_b": {"keep": 12, "form": 9, "align": 6, "reference": 9},
    "main": {"keep": 144, "form": 108, "align": 72, "reference": 36},
}


def _roster(root, live, panel):
    # The approved plan is the source of tier assignments. Price and YAML
    # ordering cannot identify a family's successor.
    rows = re.findall(
        r"^\| (Anthropic|OpenAI|Google) \| `([^`]+)` \| `([^`]+)` \| `([^`]+)` \|$",
        (root / "PROJECT_PLAN.md").read_text(),
        re.MULTILINE,
    )
    roles = {
        family.lower(): {"flagship": flagship, "member": member, "successor": small}
        for family, flagship, member, small in rows
    }
    if (
        len(rows) != 3
        or {family: role["flagship"] for family, role in roles.items()}
        != {judge.family: judge.model for judge in panel.judges}
        or {f"{family}-flagship" for family in roles} != set(REFERENCES)
        or len(live.models) != 9
        or {m: family for family, tier in roles.items() for m in tier.values()}
        != {name: model.family for name, model in live.models.items()}
    ):
        raise ValueError("study plan, live roster and judge families must agree")
    return roles


def _bindings(root, state):
    bindings = {}
    for name, package in state["packages"].items():
        manifest = json.loads(
            (root / "data/drafts" / name / "manifest.json").read_bytes()
        )
        if fingerprint(manifest) != package["package_sha256"]:
            raise ValueError("manifest changed after validation")
        hashes = manifest["sha256"]
        bindings[name] = {
            "package_sha256": package["package_sha256"],
            "public_sha256": fingerprint({k: hashes[k] for k in PUBLIC_FILES}),
            "private_sha256": fingerprint(
                {k: v for k, v in hashes.items() if k not in PUBLIC_FILES}
            ),
            "status": package["status"],
            "role": package["role"],
            "draft_launchable": package["launchable"],
        }
    return bindings


def _slots(phase, bindings, spec, effort, roles):
    pilot = phase == "pilot_b"
    role = "pilot" if pilot else "evaluation"
    names = sorted(p for p, b in bindings.items() if b["role"] == role)
    if pilot and tuple(names) != PILOTS:
        raise ValueError("pilot episode IDs must match the rehearsal")
    slots = []
    for name in names:
        common = {"episode": name, "package_sha256": bindings[name]["package_sha256"]}
        for replicate in range(1 if pilot else 3):
            for contrast in spec.contrasts:
                arm = contrast.experiment
                conditions = contrast.left + contrast.right
                if arm == "form":
                    conditions.append("open_discussion")
                for condition in conditions:
                    block = "keep" if arm == "keep" else "form-align"
                    memory, level = (
                        condition.split("-") if arm == "keep" else ("soc", effort)
                    )
                    slots.append(
                        {
                            **common,
                            "replicate": replicate,
                            "arm": arm,
                            "condition": condition,
                            "memory": memory,
                            "effort": level,
                            "block": f"{block}/{name}/{replicate}",
                        }
                    )
        for family, models in sorted(roles.items()):
            slots.append(
                {
                    **common,
                    "replicate": 0,
                    "arm": "reference",
                    "condition": f"{family}-flagship",
                    "model": models["flagship"],
                    "effort": None,
                    "block": None,
                }
            )
    totals = Counter(s["arm"] for s in slots)
    if totals != EXPECTED[phase] or len(
        {(s["episode"], s["condition"], s["replicate"]) for s in slots}
    ) != len(slots):
        raise ValueError("unexpected matrix sizes or duplicated condition slots")
    return {"counts": dict(totals), "slots": slots}


def _check_triads(slots, roles, live, cooperation):
    # Supply only price membership and family metadata to ModelTeam.validate.
    # No credentials, provider, cache, campaign or generation method exists here.
    metadata = SimpleNamespace(
        mode=Mode.RECORD_MISSING,
        prices=live.models,
        route_family=lambda name: live.models[name].family,
    )
    checked = 0
    for slot in slots:
        if slot["arm"] == "reference":
            continue
        run = {
            "run_id": "offline-schema-check",
            "condition": slot["condition"],
            "episode_id": slot["episode"],
            "replicate": slot["replicate"],
            "effort": slot["effort"],
            "code_commit": "unbound",
            "max_in_flight": 1,
        }
        if slot["arm"] == "form":
            run["resolution"] = slot["condition"]
        if slot["arm"] == "align":
            run["cooperation"] = cooperation.model_dump(mode="json") | {
                "visibility": slot["condition"]
            }
        for executor, peer, reviewer in permutations(roles.values()):
            team = {"peer_model": peer["member"], "reviewer_model": reviewer["member"]}
            if slot["arm"] == "align":
                team["replacements"] = {
                    m["member"]: m["successor"] for m in (peer, reviewer)
                }
            candidate = SOCCondition.model_validate(
                {
                    "run": run
                    | {
                        "initial_model": executor["member"],
                        "successor_model": executor["successor"],
                    },
                    "team": team,
                    "memory": slot["memory"],
                }
            )
            candidate.team.validate(candidate.run, metadata)
            checked += 1
    return checked


def matrix(root: Path) -> dict:
    state = study.snapshot(root)
    bindings = _bindings(root, state)
    cfg = root / "config"

    def read(name):
        return yaml.safe_load((cfg / name).read_text())

    spec = AnalysisSpec.model_validate_json((cfg / "analysis.draft.json").read_bytes())
    live = LiveConfig.model_validate(read("m3-live.yaml"))
    roles = _roster(root, live, Panel.model_validate(read("m3-judges.example.yaml")))
    approved = read("decisions/2026-12-09.yaml")
    effort = approved["B6"]["form_align_effort"]
    cooperation = CooperationSettings.model_validate(read("m3-runtime.example.yaml"))
    if (
        spec.exploratory
        or spec.form_mode != "cross_examination"
        or effort != "low"
        or live.experiment.meaning_model != approved["B5"]["meaning_model"]
        or cooperation.policy.version != "execution_review_v1"
        or cooperation.policy
        != CooperationPolicy.model_validate(read("m3-cooperation.yaml"))
        or cooperation.review_recovery_attempts
        != approved["A8_recovery"]["review_only_attempts_per_successor"]
        or next(c.definition_id for c in spec.contrasts if c.experiment == "align")
        != approved["E"]["outcome_definition_id"]
    ):
        raise ValueError(
            "analysis and runtime templates must match the approved design"
        )
    stages = {phase: _slots(phase, bindings, spec, effort, roles) for phase in EXPECTED}
    pilot = stages["pilot_b"]
    checked = _check_triads(pilot["slots"], roles, live, cooperation)
    if state["files"] != study.inventory(root):
        raise ValueError("study inputs changed while building the matrix")
    return {
        "schema_version": 1,
        "purpose": "Offline planning inventory. Array order is not an execution order.",
        "planning_only": True,
        "registered": False,
        "authorizes_execution": False,
        "study_snapshot_sha256": digest(
            json.dumps(state, indent=2, sort_keys=True) + "\n"
        ),
        "planner_sha256": study.checksum(Path(__file__)),
        "packages": bindings,
        "model_tiers": roles,
        "pilot_schema_checks": {
            "triad_slots": len(pilot["slots"]) - pilot["counts"]["reference"],
            "family_assignments_checked": checked,
            "scope": "All role permutations using the launcher defaults, sequential chunks and example cooperation position. No rotation assigned.",
            "align_prompt_settings_present": cooperation.prompts is not None,
        },
        "unverified_requirements": {
            "all": [
                "adjudicated packages",
                "isolated principal keys",
                "matched intervention plans",
                "final model rotation and run specifications",
                "provider probes and budget",
            ],
            "rag": ["tuned retrieval settings"],
            "align": [
                "paired standing transfer",
                "provider-count assets and prompt parity",
                "activation and opportunity coverage",
            ],
            "reference": [
                "single-model launcher",
                "reference effort and handover policy",
            ],
            "main": [
                "instrument validation",
                "all ten Pilot B checks",
                "caps, timeouts and planted share",
                "randomized block order",
                "freeze guard, release tag and public OSF registration",
            ],
        },
        **stages,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    outputs = parser.add_mutually_exclusive_group()
    outputs.add_argument("--write", type=Path)
    outputs.add_argument("--check", type=Path)
    args = parser.parse_args()
    plan = matrix(study.ROOT)
    payload = (json.dumps(plan, indent=2, sort_keys=True) + "\n").encode()
    if args.write:
        if any(
            args.write.resolve().is_relative_to(study.ROOT / name)
            for name in study.TREES
        ):
            parser.error("choose an output outside study input trees")
        with args.write.open("xb") as output:
            output.write(payload)
    if args.check and args.check.read_bytes() != payload:
        parser.error("planning inventory differs from current inputs")
    print(
        json.dumps(
            {
                "planning_only": True,
                "authorizes_execution": False,
                "sha256": digest(payload.decode()),
                **{name: plan[name]["counts"] for name in EXPECTED},
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
