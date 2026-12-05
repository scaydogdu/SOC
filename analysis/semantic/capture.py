"""Opt-in pytest plugin capturing read-only copies of scripted scenario ledgers.

Usage: pytest tests/scenario -p analysis.semantic.capture --semantic-corpus DIR
Only verified, public-episode-bound ledgers are captured. Rejections are recorded
in capture-skipped.json; intentional corruption fixtures are not called valid.
"""

import hashlib
import json
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from analysis.semantic.data import load, unchanged
from analysis.semantic.fixtures import TOY
from soc.episode import load_runtime
from soc.ledger.read_only import read_events


def pytest_addoption(parser):
    parser.addoption(
        "--semantic-corpus",
        type=Path,
        help="Capture verified scripted ledgers in this directory",
    )


def capture_tree(source, output, label):
    entries = []
    skipped = []
    for path in sorted(source.rglob("*.sqlite")):
        if path.name.startswith("cooperation"):
            continue
        candidates = [TOY, *[p.parent for p in source.rglob("source.jsonl")]]
        recorded = None
        episode = None
        errors = []
        for candidate in candidates:
            try:
                recorded = read_events(path, load_runtime(candidate))
                episode = candidate
                break
            except (ValueError, sqlite3.Error) as error:
                errors.append(str(error))
        if recorded is None:
            skipped.append(
                {
                    "test": label,
                    "path": str(path.relative_to(source)),
                    "reason": errors[0] if errors else "No public episode",
                }
            )
            continue
        suffix = hashlib.sha256(
            (label + str(path.relative_to(source))).encode()
        ).hexdigest()[:16]
        destination = output / suffix
        if destination.exists():
            raise FileExistsError(destination)
        destination.mkdir(parents=True)
        paths = [path, path.with_name(path.name + "-wal")]
        with unchanged(paths):
            with (
                closing(
                    sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
                ) as src,
                closing(sqlite3.connect(destination / "ledger.sqlite")) as target,
            ):
                src.backup(target)
        public = destination / "episode"
        public.mkdir()
        for name in ("source.jsonl", "brief.yaml", "events.yaml"):
            shutil.copyfile(episode / name, public / name)
        for name in ("cooperation.sqlite", "final_findings.jsonl", "unknowns.json"):
            optional = path.parent / name
            if optional.exists() and optional != path:
                with unchanged([optional, optional.with_name(optional.name + "-wal")]):
                    if optional.suffix == ".sqlite":
                        with (
                            closing(
                                sqlite3.connect(
                                    optional.resolve().as_uri() + "?mode=ro", uri=True
                                )
                            ) as src,
                            closing(sqlite3.connect(destination / name)) as target,
                        ):
                            src.backup(target)
                    else:
                        shutil.copyfile(optional, destination / name)
        metadata = {
            "run": str(destination.resolve()),
            "episode": str(public.resolve()),
            "source": "scripted",
            "test": label,
            "original": str(path),
        }
        (destination / "semantic_source.json").write_text(
            json.dumps(metadata, sort_keys=True) + "\n"
        )
        try:
            load(destination, public)
        except (ValueError, sqlite3.Error) as error:
            skipped.append(
                {
                    "test": label,
                    "path": str(path.relative_to(source)),
                    "reason": "Copied artifact could not be audited: " + str(error),
                }
            )
            continue
        entries.append(metadata)
    return entries, skipped


@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_teardown(item):
    output = item.config.getoption("--semantic-corpus")
    source = item.funcargs.get("tmp_path")
    yield
    if output is None or source is None or "test_semantic_layer.py" in item.nodeid:
        return
    output.mkdir(parents=True, exist_ok=True)
    entries, skipped = capture_tree(source, output, item.nodeid)
    for name, records in (
        ("manifest.json", entries),
        ("capture-skipped.json", skipped),
    ):
        path = output / name
        previous = json.loads(path.read_text()) if path.exists() else []
        path.write_text(json.dumps(previous + records, sort_keys=True, indent=2) + "\n")
