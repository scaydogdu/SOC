import json
import sys

import pytest

from scripts import study_snapshot as study


def test_digest_covers_contents_new_files_and_rejects_links_or_private_inputs(tmp_path):
    for tree in study.TREES:
        (tmp_path / tree).mkdir(parents=True)
    for name in study.FILES:
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text("original")
    original = study.inventory(tmp_path)
    config = tmp_path / "config/experiment.yaml"
    config.write_text("low")
    with_config = study.inventory(tmp_path)
    assert with_config != original
    config.write_text("high")
    assert study.inventory(tmp_path) != with_config
    link = tmp_path / "prompts/linked"
    link.symlink_to(config)
    with pytest.raises(ValueError, match="linked or private"):
        study.inventory(tmp_path)
    link.unlink()
    (tmp_path / "data/drafts/seeds.jsonl").write_text("private")
    with pytest.raises(ValueError, match="linked or private"):
        study.inventory(tmp_path)


def test_check_rejects_drift_and_write_preserves_existing_snapshot(
    tmp_path, monkeypatch
):
    path = tmp_path / "snapshot.json"
    data = {"registered": False, "authorizes_execution": False, "files": {"a": "123"}}
    monkeypatch.setattr(study, "snapshot", lambda _: data)
    monkeypatch.setattr(sys, "argv", ["snapshot", "--write", str(path)])
    assert study.main() == 0
    assert json.loads(path.read_text()) == data
    with pytest.raises(FileExistsError):
        study.main()
    monkeypatch.setattr(sys, "argv", ["snapshot", "--check", str(path)])
    assert study.main() == 0
    data["files"]["a"] = "changed"
    with pytest.raises(SystemExit):
        study.main()
