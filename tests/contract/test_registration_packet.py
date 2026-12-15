import io
import sys
from types import SimpleNamespace
from zipfile import ZipFile

import pytest

from scripts import registration_packet as packet


@pytest.fixture
def draft(tmp_path):
    for name in (*packet.EXTRA, "prompts/test.txt"):
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"sample")
    snapshot = {
        "registered": False,
        "authorizes_execution": False,
        "files": {"prompts/test.txt": packet.sha(b"sample")},
    }
    plan = {
        "registered": False,
        "authorizes_execution": False,
        "planning_only": True,
        "study_snapshot_sha256": packet.sha(packet.encode(snapshot)),
        "planner_sha256": packet.sha(b"sample"),
    }
    return snapshot, plan


def test_private_draft_is_reproducible_and_rejects_drift(tmp_path, draft):
    snapshot, plan = draft
    data = packet.assemble(tmp_path, snapshot, plan, {})
    assert data == packet.assemble(tmp_path, snapshot, plan, {})
    with ZipFile(io.BytesIO(data)) as archive:
        assert archive.testzip() is None
        for line in archive.read("SHA256SUMS").decode().splitlines():
            checksum, name = line.split("  ", 1)
            assert packet.sha(archive.read(name)) == checksum
    with pytest.raises(ValueError, match="unregistered"):
        packet.assemble(tmp_path, snapshot, plan | {"registered": True}, {})
    with pytest.raises(ValueError, match="another snapshot"):
        packet.assemble(tmp_path, snapshot, plan | {"study_snapshot_sha256": ""}, {})
    (tmp_path / "prompts/test.txt").write_bytes(b"modified")
    with pytest.raises(ValueError, match="study changed"):
        packet.assemble(tmp_path, snapshot, plan, {})


@pytest.mark.parametrize("name", ["../outside", "data/seeds.jsonl", "hidden.yaml"])
def test_private_inputs_are_rejected_even_with_matching_snapshot(tmp_path, draft, name):
    snapshot, plan = draft
    snapshot["files"][name] = packet.sha(b"sample")
    plan["study_snapshot_sha256"] = packet.sha(packet.encode(snapshot))
    with pytest.raises(ValueError, match="unsafe or private"):
        packet.assemble(tmp_path, snapshot, plan, {})


def test_planned_counts_use_decision_site_identity(monkeypatch, tmp_path):
    site = SimpleNamespace(chunk=1, sentence_id="s1")
    episode = SimpleNamespace(
        seeds=[SimpleNamespace(correctness="source_fidelity")],
        affected=[
            SimpleNamespace(decision_id=d, repair=[site], apply=[]) for d in ("a", "b")
        ],
    )
    monkeypatch.setattr(packet, "validate", lambda p: episode)
    monkeypatch.setattr(packet, "package_fingerprint", lambda e: "seal")
    pkg = {"role": "evaluation", "package_sha256": "seal"}
    state = {"packages": {"e": pkg}}
    slots = [dict(episode="e", package_sha256="seal", arm="keep") for _ in range(12)]
    plan = {"pilot_b": {"slots": []}, "main": {"slots": slots}}
    counts = packet.design_counts(tmp_path, state, plan)["e"]
    assert counts["sites_per_run"] == 2 and counts["planned_site_assessments"] == 24
    episode.affected[1].decision_id = "a"
    with pytest.raises(ValueError, match="duplicated"):
        packet.design_counts(tmp_path, state, plan)
    slots.pop()
    with pytest.raises(ValueError, match="incomplete"):
        packet.design_counts(tmp_path, state, plan)
    slots[0]["package_sha256"] = "other"
    with pytest.raises(ValueError, match="bound"):
        packet.design_counts(tmp_path, state, plan)


def test_never_overwrites_archive_or_writes_in_repo(tmp_path, monkeypatch):
    monkeypatch.setattr(packet.study, "ROOT", tmp_path / "repo")
    monkeypatch.setattr(packet, "packet", lambda root: b"draft")
    archive = tmp_path / "review.zip"
    monkeypatch.setattr(sys, "argv", ["packet", "--write", str(archive)])
    assert packet.main() == 0
    assert archive.stat().st_mode & 0o777 == 0o600
    with pytest.raises(FileExistsError):
        packet.main()
    monkeypatch.setattr(sys, "argv", ["packet", "--check", str(archive)])
    assert packet.main() == 0
    archive.write_bytes(b"changed")
    with pytest.raises(SystemExit):
        packet.main()
    monkeypatch.setattr(
        sys, "argv", ["packet", "--write", str(tmp_path / "repo/a.zip")]
    )
    with pytest.raises(SystemExit):
        packet.main()
