"""No network, registration or Git tag is created by these synthetic checks."""

import asyncio
import json
from pathlib import Path

import pytest

from soc.episode import read_yaml
from soc.orchestrator import freeze, live
from soc.triad.agreement import AgreementRules

COMMIT = "a" * 40
EP = "eval-01-example"


@pytest.fixture
def release(tmp_path, monkeypatch):
    root = tmp_path.resolve()
    monkeypatch.setattr(freeze, "ROOT", root)
    monkeypatch.setattr(freeze, "_revision", lambda _: COMMIT)
    names = [f"eval-{n:02d}-example" for n in range(1, 13)]
    files = {}
    packages = {}
    for name in names:
        directory = root / "data/drafts" / name
        directory.mkdir(parents=True)
        for file in freeze.PUBLIC:
            (directory / file).write_text(name + file)
        manifest = {
            "sha256": {
                file: freeze.file_digest(directory / file) for file in freeze.PUBLIC
            }
        }
        packages[name] = freeze.fingerprint(manifest)
        (directory / "manifest.json").write_text(json.dumps(manifest))
        for path in directory.iterdir():
            files[path.relative_to(root).as_posix()] = freeze.file_digest(path)
    for folder in ("soc", "analysis", "eval", "prompts", "config"):
        path = root / folder / "settings"
        path.parent.mkdir()
        path.write_text("v1")
        files[path.relative_to(root).as_posix()] = freeze.file_digest(path)
    schedule, validation = root / "order", root / "evidence"
    schedule.write_text("synthetic order")
    validation.write_text("synthetic test only")
    cells = {}
    for name in names:
        for cond in freeze.KEEP + freeze.OTHER + freeze.REFERENCES:
            for i in range(1 if cond in freeze.REFERENCES else 3):
                cells[f"{name}-{cond}-{i}"] = dict(
                    episode=name,
                    condition=cond,
                    replicate=i,
                    settings_sha256=freeze.fingerprint({"effort": "low"}),
                )
    contents = dict(
        kind="soc-main-release-v1",
        scope="full",
        tag="example-v1",
        commit=COMMIT,
        files=files,
        packages=packages,
        schedule_sha256=freeze.file_digest(schedule),
        validation_sha256=freeze.file_digest(validation),
        cells=cells,
    )
    manifest = root / "release.json"
    manifest.write_text(json.dumps(contents))
    pin = freeze.Registration(
        manifest=manifest,
        manifest_sha256=freeze.file_digest(manifest),
        schedule=schedule,
        validation=validation,
        osf_registration="https://osf.io/example/",
    )
    kw = dict(
        episode_dir=root / "data/drafts" / EP,
        run_id=f"{EP}-soc-low-0",
        episode=EP,
        condition="soc-low",
        replicate=0,
        code_commit=COMMIT,
        settings={"effort": "low"},
    )
    return contents, pin, kw


def test_exact_cells_and_registered_digest(release):
    content, pin, kw = release
    pin.check(**kw)
    assert len(freeze.Release.model_validate(content).cells) == 360
    keep = {
        key: row
        for key, row in content["cells"].items()
        if row["condition"] in freeze.KEEP
    }
    assert (
        len(
            freeze.Release.model_validate(
                content | dict(scope="keep", cells=keep)
            ).cells
        )
        == 144
    )
    with pytest.raises(ValueError, match="cells"):
        freeze.Release.model_validate(content | dict(cells=keep))
    with pytest.raises(ValueError, match="cells"):
        freeze.Release.model_validate(
            content
            | dict(cells=content["cells"] | dict(copy=next(iter(keep.values()))))
        )
    with pytest.raises(ValueError):
        freeze.Release.model_validate(content | dict(registered=False))
    with pytest.raises(ValueError, match="registration digest"):
        pin.manifest.write_text(json.dumps(content, indent=2))
        pin.check(**kw)


@pytest.mark.parametrize(
    "key,value",
    [
        ("settings", {"effort": "high"}),
        ("replicate", 2),
        ("run_id", "other"),
        ("episode", "eval-02-example"),
        ("condition", "rag-low"),
        ("code_commit", "b" * 40),
    ],
)
def test_drift_in_run_rejected(release, key, value):
    _, pin, kw = release
    with pytest.raises(ValueError):
        pin.check(**(kw | {key: value}))


@pytest.mark.parametrize(
    "name",
    [
        "soc/settings",
        "analysis/settings",
        "config/settings",
        "prompts/settings",
        "order",
        "evidence",
        f"data/drafts/{EP}/source.jsonl",
        f"data/drafts/{EP}/manifest.json",
    ],
)
def test_stale_frozen_file_rejected(release, name):
    _, pin, kw = release
    (pin.manifest.parent / name).write_bytes(b"changed")
    with pytest.raises(ValueError):
        pin.check(**kw)


def test_retargeted_release_rejected(release, monkeypatch):
    _, pin, kw = release
    monkeypatch.setattr(
        freeze, "_revision", lambda ref: COMMIT if ref == "HEAD" else "b" * 40
    )
    with pytest.raises(ValueError, match="tag"):
        pin.check(**kw)


def test_live_evaluation_refused_before_probe_key_or_spend(tmp_path):
    cfg = read_yaml(Path("config/m3-live.yaml"), live.LiveConfig)
    cond = read_yaml(
        Path("config/m2-live/cross-examination-low.yaml"), live.SOCCondition
    )
    cond = cond.model_copy(
        update={"run": cond.run.model_copy(update={"episode_id": EP})}
    )
    agreement = read_yaml(Path("config/m2-agreement.yaml"), AgreementRules)
    with pytest.raises(ValueError, match="registration"):
        asyncio.run(
            live.run_live_soc(
                cfg,
                tmp_path / "campaign",
                Path("data/episodes/toy"),
                tmp_path / "run",
                condition=cond,
                answer_key=tmp_path / "absent",
                agreement=agreement,
                routes={},
            )
        )
    assert not (tmp_path / "campaign").exists() and not (tmp_path / "run").exists()
