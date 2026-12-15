"""Preserve the current study inputs for private review without registering a study."""

import argparse
import hashlib
import io
import json
import os
from collections import Counter
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

from eval.author_review import package_fingerprint
from eval.episode import validate
from eval.private import private_name
from scripts import study_snapshot as study
from scripts.study_matrix import matrix

EXTRA = (
    "scripts/study_matrix.py",
    "scripts/study_order.py",
    "scripts/pilot_operations.py",
    "scripts/import_pilot_a.py",
    "scripts/pilot_a_predictions.py",
    "scripts/score_pilot_a.py",
    "scripts/registration_packet.py",
    "docs/analysis-counts.md",
    "docs/release-integrity.md",
    "NOTICE.md",
)


def encode(record):
    return (json.dumps(record, indent=2, sort_keys=True) + "\n").encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def design_counts(root, snapshot, plan):
    """Derive the planned continuity denominators without exposing any private text."""
    slots = Counter()
    for phase in ("pilot_b", "main"):
        for slot in plan[phase]["slots"]:
            name = slot["episode"]
            package = snapshot["packages"][name]
            pilot = package["role"] == "pilot"
            if package["package_sha256"] != slot["package_sha256"] or pilot != (
                phase == "pilot_b"
            ):
                raise ValueError("slot is bound to a different package or phase")
            if slot["arm"] == "keep":
                slots[name] += 1

    result = {}
    for name, package in sorted(snapshot["packages"].items()):
        episode = validate(root / "data/drafts" / name)
        if package_fingerprint(episode) != package["package_sha256"]:
            raise ValueError("package changed while preparing registration materials")
        if slots[name] != (4 if package["role"] == "pilot" else 12):
            raise ValueError("incomplete Keep plan")
        # Same use identity as eval.scoring.prepare. A sentence can test two decisions.
        sites = [
            (decision.decision_id, site.chunk, site.sentence_id)
            for decision in episode.affected
            for site in decision.repair + decision.apply
        ]
        if not sites or len(sites) != len(set(sites)):
            raise ValueError("missing or duplicated continuity use site")
        result[name] = {
            "role": package["role"],
            "package_sha256": package["package_sha256"],
            "keep_slots": slots[name],
            "repair_sites": sum(len(row.repair) for row in episode.affected),
            "apply_sites": sum(len(row.apply) for row in episode.affected),
            "sites_per_run": len(sites),
            "planned_site_assessments": len(sites) * slots[name],
            "seeds_by_category": dict(
                Counter(row.correctness for row in episode.seeds)
            ),
        }
    return result


def assemble(root, snapshot, plan, counts):
    """Build a byte-reproducible local archive, retaining only the public package files."""
    if (
        any(
            value[key] is not False
            for key in ("registered", "authorizes_execution")
            for value in (snapshot, plan)
        )
        or plan["planning_only"] is not True
    ):
        raise ValueError("expected an unregistered planning inventory")
    if plan["study_snapshot_sha256"] != sha(encode(snapshot)):
        raise ValueError("inventory belongs to another snapshot")

    items = {}
    for name, expected in snapshot["files"].items():
        path = root / name
        if (
            Path(name).is_absolute()
            or ".." in Path(name).parts
            or path.resolve() != path.absolute()
            or private_name(path.name)
        ):
            raise ValueError("unsafe or private path in study snapshot")
        data = path.read_bytes()
        if sha(data) != expected:
            raise ValueError("study changed before archiving")
        items["study/" + name] = data
    for name in EXTRA:
        path = root / name
        if path.resolve() != path.absolute():
            raise ValueError("linked supplemental file")
        items["study/" + name] = path.read_bytes()
    if sha(items["study/scripts/study_matrix.py"]) != plan["planner_sha256"]:
        raise ValueError("planner changed before archiving")

    items["study-snapshot.json"] = encode(snapshot)
    items["study-matrix.json"] = encode(plan)
    items["planned-counts.json"] = encode(counts)
    items["README.md"] = (
        b"# SOC registration review\n\n"
        b"**Private draft. No release tag, registration or run authorization.**\n\n"
        b"Read study/docs/preregistration-draft.md for the proposed protocol. "
        b"The snapshot identifies the inputs. The matrix lists planned cells without assigning execution order. "
        b"The counts describe planned assessments only. They contain no results.\n\n"
        b"Complete author checks, instrument calibration and all ten validation requirements "
        b"in study/PROJECT_PLAN.md before the release. Record the tag and public OSF receipt before main collection. "
        b"Keep condition comparisons closed until the registered matrix is accounted for.\n\n"
        b"The answer files are excluded. Verification against the live workspace requires the author's private store. "
        b"Use python -m scripts.registration_packet --check FILE from the original checkout.\n"
    )
    items["SHA256SUMS"] = "".join(
        f"{sha(data)}  {name}\n" for name, data in sorted(items.items())
    ).encode()

    buf = io.BytesIO()
    with ZipFile(buf, "w", compression=ZIP_STORED) as archive:
        for name, data in sorted(items.items()):
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100400 << 16
            archive.writestr(info, data)
    return buf.getvalue()


def packet(root):
    snapshot = study.snapshot(root)
    plan = matrix(root)
    counts = design_counts(root, snapshot, plan)
    payload = assemble(root, snapshot, plan, counts)
    if study.inventory(root) != snapshot["files"]:
        raise ValueError("inputs changed during preparation")
    return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", type=Path)
    group.add_argument("--check", type=Path)
    args = parser.parse_args()
    payload = packet(study.ROOT)
    if args.write:
        if args.write.resolve().is_relative_to(study.ROOT.resolve()):
            parser.error("keep the private review archive outside the repository")
        descriptor = os.open(args.write, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, "wb") as target:
            target.write(payload)
    elif args.check.is_symlink() or args.check.read_bytes() != payload:
        parser.error("review archive differs from the current study")
    print("Private unregistered review archive SHA-256", sha(payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
