"""Check a main run against a manifest pinned independently at registration.

The operator obtains the SHA-256 from the public registration. This module
verifies local integrity. It never registers a study or fetches an OSF record.
"""

import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from soc.episode import NonBlank, Record

ROOT = Path(__file__).resolve().parents[2]
type Sha256 = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
PUBLIC = ("source.jsonl", "events.yaml", "brief.yaml")
KEEP = ("soc-low", "soc-high", "rag-low", "rag-high")
OTHER = (
    "cross_examination",
    "principal_only",
    "open_discussion",
    "announced",
    "hidden",
)
REFERENCES = ("openai-flagship", "anthropic-flagship", "google-flagship")


def fingerprint(value: object) -> str:
    data = json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(data.encode()).hexdigest()


def file_digest(path: Path) -> str:
    if not path.is_file() or path.resolve() != path.absolute():
        raise ValueError("missing or linked frozen input")
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Cell(Record):
    episode: NonBlank
    condition: NonBlank
    replicate: int = Field(ge=0, le=2)
    settings_sha256: Sha256


class Release(Record):
    kind: Literal["soc-main-release-v1"]
    scope: Literal["keep", "full"]
    tag: Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")]
    commit: Annotated[str, Field(pattern=r"^[a-f0-9]{40}$")]
    files: dict[NonBlank, Sha256]
    packages: dict[NonBlank, Sha256]
    schedule_sha256: Sha256
    validation_sha256: Sha256
    cells: dict[NonBlank, Cell]

    @model_validator(mode="after")
    def require_exact_matrix(self) -> Self:
        names = sorted(self.packages)
        if len(names) != 12 or any(
            not re.fullmatch(rf"eval-{n:02d}-[a-zA-Z0-9_-]+", name)
            for n, name in enumerate(names, 1)
        ):
            raise ValueError("expected twelve distinct evaluation episodes")
        conditions = KEEP if self.scope == "keep" else KEEP + OTHER + REFERENCES
        expected = {
            (episode, condition, replicate)
            for episode in names
            for condition in conditions
            for replicate in range(1 if condition in REFERENCES else 3)
        }
        actual = {(c.episode, c.condition, c.replicate) for c in self.cells.values()}
        if len(self.cells) != len(expected) or actual != expected:
            raise ValueError("incorrect or repeated main cells")
        if any(
            Path(f).is_absolute() or ".." in Path(f).parts or Path(f).as_posix() != f
            for f in self.files
        ):
            raise ValueError("invalid release path")
        required = {
            f"data/drafts/{name}/{file}"
            for name in names
            for file in (*PUBLIC, "manifest.json")
        }
        if not required.issubset(self.files) or any(
            not any(f.startswith(prefix) for f in self.files)
            for prefix in ("soc/", "eval/", "analysis/", "prompts/", "config/")
        ):
            raise ValueError("incomplete frozen file inventory")
        return self


def _revision(ref: str) -> str:
    return subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", ref + "^{commit}"],
        cwd=ROOT,
        text=True,
        stderr=subprocess.DEVNULL,
    ).strip()


class Registration(Record):
    """Local paths and the externally pinned release digest. Keep outside prompts."""

    manifest: Path
    manifest_sha256: Sha256
    schedule: Path
    validation: Path
    osf_registration: Annotated[str, Field(pattern=r"^https://osf\.io/[a-z0-9]+/?$")]

    def check(
        self,
        episode_dir: Path,
        *,
        run_id: str,
        episode: str,
        condition: str,
        replicate: int,
        code_commit: str,
        settings: object,
    ) -> None:
        if self.manifest.is_symlink() or not self.manifest.is_file():
            raise ValueError("missing or linked registration manifest")
        raw = self.manifest.read_bytes()
        if hashlib.sha256(raw).hexdigest() != self.manifest_sha256:
            raise ValueError("release differs from the registration digest")
        release = Release.model_validate_json(raw)
        cell = release.cells.get(run_id)
        if cell != Cell(
            episode=episode,
            condition=condition,
            replicate=replicate,
            settings_sha256=fingerprint(settings),
        ):
            raise ValueError("run or settings differ from the registered cell")
        if (
            release.commit != code_commit
            or _revision("HEAD") != release.commit
            or _revision("refs/tags/" + release.tag) != release.commit
        ):
            raise ValueError("checkout differs from the frozen release tag")
        if (
            file_digest(self.schedule) != release.schedule_sha256
            or file_digest(self.validation) != release.validation_sha256
        ):
            raise ValueError("schedule or validation evidence differs from the release")
        for name, expected in release.files.items():
            if file_digest(ROOT / name) != expected:
                raise ValueError("study file differs from the registered manifest")
        for name, package in release.packages.items():
            p = ROOT / "data/drafts" / name / "manifest.json"
            if fingerprint(json.loads(p.read_bytes())) != package:
                raise ValueError("package differs from the registered manifest")
        for name in PUBLIC:
            if (
                file_digest(episode_dir / name)
                != release.files[f"data/drafts/{episode}/{name}"]
            ):
                raise ValueError(
                    "runtime episode differs from registered public inputs"
                )


def require_registration(registration: Registration | None) -> Registration:
    if registration is None:
        raise ValueError(
            "live evaluation requires the public registration and frozen inputs"
        )
    return registration
