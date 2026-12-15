"""Exercise the offline inventory without requiring the author's private store."""

import json
import shutil
import sys
from collections import Counter
from hashlib import sha256

import pytest

from scripts import study_matrix as planner


@pytest.fixture
def draft(tmp_path, monkeypatch):
    source = planner.study.ROOT
    shutil.copytree(source / "config", tmp_path / "config")
    shutil.copyfile(source / "PROJECT_PLAN.md", tmp_path / "PROJECT_PLAN.md")
    for tree in planner.study.TREES:
        (tmp_path / tree).mkdir(exist_ok=True, parents=True)
    for name in planner.study.FILES:
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.touch()
    packages = {}
    for name in (*planner.PILOTS, *(f"eval-{i:02d}-fake" for i in range(1, 13))):
        folder = tmp_path / "data/drafts" / name
        folder.mkdir()
        manifest = {
            "sha256": {
                file: sha256((name + file).encode()).hexdigest()
                for file in (
                    *planner.PUBLIC_FILES,
                    "affected.jsonl",
                    "seeds.jsonl",
                    "hidden.yaml",
                )
            }
        }
        (folder / "manifest.json").write_text(json.dumps(manifest))
        packages[name] = {
            "role": "pilot" if name in planner.PILOTS else "evaluation",
            "package_sha256": planner.fingerprint(manifest),
            "status": "draft",
            "launchable": False,
        }

    # The production snapshot validates all package bytes before returning seals.
    monkeypatch.setattr(planner.study, "ROOT", tmp_path)
    monkeypatch.setattr(
        planner.study,
        "snapshot",
        lambda root: {"packages": packages, "files": planner.study.inventory(root)},
    )
    return packages


def test_inventory_has_all_bound_paired_cells_and_no_assigned_schedule(draft, tmp_path):
    report = planner.matrix(tmp_path)
    assert report["planning_only"] and not report["authorizes_execution"]
    assert not report["registered"]
    assert report["pilot_schema_checks"]["triad_slots"] == 27
    assert report["pilot_schema_checks"]["family_assignments_checked"] == 162
    assert not report["pilot_schema_checks"]["align_prompt_settings_present"]
    assert "single-model launcher" in report["unverified_requirements"]["reference"]
    assert len(report["packages"]) == 15
    assert "seeds.jsonl" not in json.dumps(report)
    for phase, n, blocks, refs in (("pilot_b", 36, 3, 9), ("main", 360, 36, 36)):
        slots = report[phase]["slots"]
        assert len(slots) == n
        assert len({(s["episode"], s["condition"], s["replicate"]) for s in slots}) == n
        groups = Counter(s["block"] for s in slots)
        assert groups.pop(None) == refs
        assert Counter(groups.values()) == {4: blocks, 5: blocks}
        for row in slots:
            assert (row["episode"] in planner.PILOTS) == (phase == "pilot_b")
            assert row["package_sha256"] == draft[row["episode"]]["package_sha256"]
            assert "run_id" not in row
            if row["arm"] == "reference":
                assert row["effort"] is None and row["replicate"] == 0
                assert (
                    row["model"]
                    == report["model_tiers"][row["condition"].split("-")[0]]["flagship"]
                )
            elif row["arm"] == "keep":
                assert row["condition"] == f"{row['memory']}-{row['effort']}"
            else:
                assert row["effort"] == "low"
    assert planner.matrix(tmp_path) == report


@pytest.mark.parametrize(
    "filename,changed",
    [("seeds.jsonl", "private_sha256"), ("events.yaml", "public_sha256")],
)
def test_resealing_rebinds_all_slots_and_stale_metadata_is_rejected(
    draft, tmp_path, filename, changed
):
    episode = planner.PILOTS[-1]
    original = planner.matrix(tmp_path)["packages"][episode]
    path = tmp_path / "data/drafts" / episode / "manifest.json"
    manifest = json.loads(path.read_bytes())
    manifest["sha256"][filename] = "a" * 64
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="manifest changed"):
        planner.matrix(tmp_path)
    draft[episode]["package_sha256"] = planner.fingerprint(manifest)
    report = planner.matrix(tmp_path)
    revised = report["packages"][episode]
    assert {k for k in original if original[k] != revised[k]} == {
        changed,
        "package_sha256",
    }
    assert {
        s["package_sha256"]
        for s in report["pilot_b"]["slots"]
        if s["episode"] == episode
    } == {revised["package_sha256"]}


@pytest.mark.parametrize(
    "name,old,new,message",
    [
        ("PROJECT_PLAN.md", "gpt-6-luna", "absent-successor", "roster"),
        (
            "config/m3-judges.example.yaml",
            "gemini-4-carbon",
            "gemini-3.8-flash",
            "roster",
        ),
        (
            "config/m3-runtime.example.yaml",
            "review_recovery_attempts: 1",
            "review_recovery_attempts: 0",
            "approved design",
        ),
        (
            "config/analysis.draft.json",
            '"exploratory": false',
            '"exploratory": true',
            "approved design",
        ),
        (
            "config/m3-cooperation.yaml",
            "minimum_checks: 5",
            "minimum_checks: 6",
            "approved design",
        ),
    ],
)
def test_inventory_refuses_unapproved_settings(
    draft, tmp_path, name, old, new, message
):
    path = tmp_path / name
    path.write_text(path.read_text().replace(old, new))
    with pytest.raises(ValueError, match=message):
        planner.matrix(tmp_path)


def test_inventory_write_and_check_detect_drift_without_overwrite(
    draft, tmp_path, monkeypatch, capsys
):
    path = tmp_path / "matrix.json"
    monkeypatch.setattr(sys, "argv", ["study-matrix", "--write", str(path)])
    assert planner.main() == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["sha256"] == sha256(path.read_bytes()).hexdigest()
    with pytest.raises(FileExistsError):
        planner.main()
    monkeypatch.setattr(sys, "argv", ["study-matrix", "--check", str(path)])
    assert planner.main() == 0
    (tmp_path / "prompts" / "extra.txt").write_text("changed")
    with pytest.raises(SystemExit):
        planner.main()
    monkeypatch.setattr(
        sys,
        "argv",
        ["study-matrix", "--write", str(tmp_path / "config" / "extra.json")],
    )
    with pytest.raises(SystemExit):
        planner.main()


def test_missing_or_unexpected_pilot_is_never_silently_substituted(draft, tmp_path):
    draft[planner.PILOTS[0]]["role"] = "evaluation"
    with pytest.raises(ValueError, match="pilot episode IDs"):
        planner.matrix(tmp_path)


def test_inventory_refuses_input_drift_during_role_checks(draft, tmp_path, monkeypatch):
    check = planner._check_triads

    def concurrent_edit(*args):
        result = check(*args)
        (tmp_path / "prompts" / "extra.txt").write_text("drift")
        return result

    monkeypatch.setattr(planner, "_check_triads", concurrent_edit)
    with pytest.raises(ValueError, match="changed while building"):
        planner.matrix(tmp_path)
