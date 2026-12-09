import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from eval.authoring import publish_private, seal
from eval.episode import EpisodeError, validate
from eval.private import PRIVATE_FILES, PUBLIC_FILES, private_directory, private_root
from scripts.check_private_content import leaks
from soc.episode import load_runtime

TOY = Path("data/episodes/toy")


@pytest.fixture
def private_package(tmp_path, monkeypatch):
    monkeypatch.setenv("SOC_PRIVATE_EPISODES_ROOT", str(tmp_path / "private"))
    public = tmp_path / "episode-a"
    shutil.copytree(TOY, public)
    brief = yaml.safe_load((public / "brief.yaml").read_text())
    brief["fixture"] = False
    brief["normative"] = [
        {"keyword": "MUST", "value": "zorunludur", "brief_clause_id": "B1"},
        {"keyword": "SHOULD", "value": "önerilir", "brief_clause_id": "B1"},
        {"keyword": "MAY", "value": "yapabilir", "brief_clause_id": "B1"},
    ]
    (public / "brief.yaml").write_text(yaml.safe_dump(brief))
    private = private_directory(public)
    private.mkdir(parents=True)
    for name in PRIVATE_FILES:
        shutil.move(public / name, private / name)
    (private / "author-labels.json").write_text('{"private": "CANARY_LABEL"}')
    seal(public)
    return public, private


def test_external_private_files_validate_and_missing_changed_or_malformed_files_fail_safely(
    private_package,
):
    public, private = private_package
    assert validate(public).seeds
    manifest = json.loads((public / "manifest.json").read_text())["sha256"]
    assert "author-labels.json" in manifest
    for name in PRIVATE_FILES | {"author-labels.json"}:
        path = private / name
        original = path.read_bytes()
        moved = private.parent / (name + ".moved")
        path.rename(moved)
        with pytest.raises(EpisodeError, match=f"episode-a.*{name}"):
            validate(public)
        moved.rename(path)
        path.write_bytes(original + b"CANARY_PRIVATE")
        with pytest.raises(EpisodeError, match=f"episode-a.*{name}") as error:
            validate(public)
        assert "CANARY_PRIVATE" not in str(error.value)
        path.write_bytes(original)
    (private / "hidden.yaml").write_text("CANARY_PRIVATE: [")
    manifest["hidden.yaml"] = hashlib.sha256(
        (private / "hidden.yaml").read_bytes()
    ).hexdigest()
    (public / "manifest.json").write_text(json.dumps({"sha256": manifest}))
    with pytest.raises(EpisodeError, match="episode-a.*hidden.yaml") as error:
        validate(public)
    assert "CANARY_PRIVATE" not in str(error.value)


def test_private_root_never_enters_worker_inputs_or_runtime_reads(private_package):
    public, private = private_package
    assert str(private_root()) not in load_runtime(public).model_dump_json()
    script = """
import sys
from pathlib import Path
from soc.episode import load_runtime
root = Path(sys.argv[2]).resolve()
def audit(event, args):
    if event == "open" and isinstance(args[0], str):
        assert not Path(args[0]).resolve().is_relative_to(root), "private root read"
sys.addaudithook(audit)
load_runtime(Path(sys.argv[1]))
"""
    subprocess.run(
        [sys.executable, "-c", script, str(public), str(private.parent)], check=True
    )
    assert {p.name for p in public.iterdir()} == PUBLIC_FILES | {"manifest.json"}


def test_publish_private_checks_frozen_hashes_before_copying_anything(
    private_package, tmp_path
):
    public, private = private_package
    frozen = tmp_path / "frozen.json"
    shutil.copyfile(public / "manifest.json", frozen)
    original = (private / "seeds.jsonl").read_bytes()
    (private / "seeds.jsonl").write_bytes(original.replace(b" ", b"  "))
    with pytest.raises(EpisodeError, match="seeds.jsonl"):
        publish_private(public, frozen)
    assert not (public / "hidden.yaml").exists()
    # Resealing an edited package does not evade the independently frozen hashes.
    seal(public)
    with pytest.raises(EpisodeError, match="frozen manifest differs"):
        publish_private(public, frozen)
    (private / "seeds.jsonl").write_bytes(original)
    seal(public)
    publish_private(public, frozen)
    for name in PRIVATE_FILES | {"author-labels.json"}:
        assert (public / name).read_bytes() == (private / name).read_bytes()


def test_tracked_private_leak_check_rejects_every_location_except_toy(tmp_path):
    assert leaks(["data/episodes/toy/hidden.yaml", "docs/readme.md"]) == []
    for name in (
        *PRIVATE_FILES,
        "planted-error-plan.json",
        "author_labels.yaml",
        "author-labels.csv",
        "planted-plan.txt",
    ):
        assert leaks([f"anywhere/{name}"]) == [f"anywhere/{name}"]
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    hidden = tmp_path / "hidden.yaml"
    hidden.write_text("CANARY_NOT_PRINTED")
    subprocess.run(["git", "-C", str(tmp_path), "add", "hidden.yaml"], check=True)
    script = Path("scripts/check_private_content.py").resolve()
    result = subprocess.run(
        [sys.executable, "-m", "scripts.check_private_content"],
        cwd=tmp_path,
        env={**__import__("os").environ, "PYTHONPATH": str(script.parents[1])},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
    assert "hidden.yaml" in result.stderr and "CANARY_NOT_PRINTED" not in result.stderr


def test_private_root_cannot_be_configured_inside_public_repository(monkeypatch):
    monkeypatch.setenv("SOC_PRIVATE_EPISODES_ROOT", str(Path.cwd() / "private"))
    with pytest.raises(EpisodeError, match="outside the repository"):
        private_root()


def test_private_reference_errors_and_unsealed_labels_do_not_echo_content(
    private_package,
):
    public, private = private_package
    path = private / "seeds.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    rows[0]["sentence_ids"] = ["CANARY_PRIVATE_SENTENCE"]
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    manifest = json.loads((public / "manifest.json").read_text())
    manifest["sha256"]["seeds.jsonl"] = hashlib.sha256(path.read_bytes()).hexdigest()
    (public / "manifest.json").write_text(json.dumps(manifest))
    for operation in (validate, seal):
        with pytest.raises(EpisodeError, match="episode-a.*seeds.jsonl") as error:
            operation(public)
        assert "CANARY_PRIVATE_SENTENCE" not in str(error.value)
    (private / "author-labels-extra.yaml").write_text("CANARY_PRIVATE_LABEL")
    with pytest.raises(
        EpisodeError, match="episode-a.*author-labels-extra.yaml"
    ) as error:
        validate(public)
    assert "CANARY_PRIVATE_LABEL" not in str(error.value)
