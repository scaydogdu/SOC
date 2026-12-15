"""Fingerprint a draft study for offline review. This command cannot authorize runs."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from analysis.pipeline import AnalysisSpec
from eval.author_review import package_fingerprint
from eval.episode import validate
from eval.precheck import seed_prompts
from eval.private import private_name
from soc.enforce.configuration import validate_checkability

ROOT = Path(__file__).resolve().parents[1]
TREES = ("soc", "eval", "analysis", "prompts", "config", "data/sources", "data/drafts")
FILES = (
    "pyproject.toml",
    "uv.lock",
    "PROJECT_PLAN.md",
    "docs/preregistration-draft.md",
    "scripts/study_snapshot.py",
)


def checksum(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise ValueError("study inputs must be regular files")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory(root: Path) -> dict[str, str]:
    result = {name: checksum(root / name) for name in FILES}
    for name in TREES:
        folder = root / name
        if folder.is_symlink() or not folder.is_dir():
            raise ValueError("missing or linked study input directory")
        for path in sorted(folder.rglob("*")):
            relative = path.relative_to(root)
            if "__pycache__" in relative.parts or path.name in {
                ".DS_Store",
                ".gitkeep",
            }:
                continue
            if path.is_symlink() or private_name(path.name):
                raise ValueError("linked or private input inside public study tree")
            if not path.is_dir():
                result[relative.as_posix()] = checksum(path)
    return result


def snapshot(root: Path) -> dict[str, object]:
    hashes = inventory(root)
    AnalysisSpec.model_validate_json((root / "config/analysis.draft.json").read_bytes())
    drafts = root / "data/drafts"
    entries = json.loads((drafts / "catalogue.json").read_bytes())["entries"]
    roles = Counter(e["role"] for e in entries)
    if roles != {"evaluation": 12, "pilot": 3}:
        raise ValueError("expected 12 evaluation and 3 pilot packages")
    packages = {}
    sentences: set[str] = set()
    requests: set[str] = set()
    for entry in entries:
        name = entry["id"]
        folder = drafts / name
        role = entry["role"]
        if (
            name in packages
            or Path(name).name != name
            or not name.startswith("eval-" if role == "evaluation" else "pilot-")
        ):
            raise ValueError("invalid draft identity or role")
        if json.loads((folder / "DRAFT_STATUS.json").read_bytes()) != entry:
            raise ValueError("draft catalogue differs from package status")
        if hashes.get(entry["source"]) != entry["source_sha256"]:
            raise ValueError("archived source differs from draft")
        episode = validate(folder)
        validate_checkability(episode.runtime)
        seal = package_fingerprint(episode)
        if (
            entry["author_review_complete"]
            and entry.get("author_review_package_sha256") != seal
        ):
            raise ValueError("stale author review")
        ids = {s.id for s in episode.runtime.source}
        if sentences & ids:
            raise ValueError("overlapping sentences across drafts")
        sentences.update(ids)
        if role == "evaluation":
            requests.update(
                hashlib.sha256(s.encode()).hexdigest() for s in seed_prompts(episode)
            )
        packages[name] = {
            "package_sha256": seal,
            "role": role,
            "seeds": len(episode.seeds),
            "source_targets": sum(s.target is not None for s in episode.seeds),
            "status": entry["status"],
            "launchable": entry["launchable"],
        }
    if hashes != inventory(root):
        raise ValueError("study changed during snapshot")
    return {
        "schema_version": 1,
        "purpose": "Draft integrity check only",
        "registered": False,
        "authorizes_execution": False,
        "distinct_evaluation_prompts": len(requests),
        "distinct_sentences": len(sentences),
        "packages": packages,
        "files": hashes,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", type=Path)
    group.add_argument("--check", type=Path)
    args = parser.parse_args()
    payload = (json.dumps(snapshot(ROOT), indent=2, sort_keys=True) + "\n").encode()
    if args.check:
        if args.check.read_bytes() != payload:
            parser.error("snapshot differs from the current study inputs")
    else:
        if any(args.write.resolve().is_relative_to(ROOT / name) for name in TREES):
            parser.error("choose a destination outside the input trees")
        with args.write.open("xb") as output:
            output.write(payload)
    print("Unregistered draft SHA-256", hashlib.sha256(payload).hexdigest())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
