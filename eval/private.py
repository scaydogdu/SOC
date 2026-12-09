"""Author-side private episode storage. Never imported by runtime workers."""

import hashlib
import os
import re
from pathlib import Path
from typing import Literal, overload

import yaml

from soc.episode import EpisodeError, Record, read_lines, read_yaml

PRIVATE_FILES = frozenset({"hidden.yaml", "seeds.jsonl", "affected.jsonl"})
PUBLIC_FILES = frozenset({"source.jsonl", "brief.yaml", "events.yaml"})
REPOSITORY = Path(__file__).resolve().parents[1]
EXTRA_PRIVATE = re.compile(
    r"(?:planted[-_]errors?|planted[-_](?:error[-_])?plans?|author[-_]labels?)"
    r"(?:[-_][A-Za-z0-9-]+)?\.[A-Za-z0-9.]+"
)


def private_name(name: str) -> bool:
    return name in PRIVATE_FILES or EXTRA_PRIVATE.fullmatch(name) is not None


def private_root() -> Path:
    root = (
        Path(
            os.environ.get(
                "SOC_PRIVATE_EPISODES_ROOT",
                str(Path.home() / "Library/Application Support/SOC/private/episodes"),
            )
        )
        .expanduser()
        .resolve()
    )
    if root.is_relative_to(REPOSITORY):
        raise EpisodeError("private episode root must be outside the repository")
    return root


def fixture(directory: Path) -> bool:
    # Copied toy packages remain usable in isolated tests; production packages
    # under data/ cannot opt into colocated private storage with a metadata flag.
    resolved = directory.resolve()
    if resolved.is_relative_to(REPOSITORY / "data"):
        return resolved == REPOSITORY / "data/episodes/toy"
    from soc.episode import Brief

    return read_yaml(directory / "brief.yaml", Brief).fixture


def private_directory(directory: Path) -> Path:
    if fixture(directory):
        return directory
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", directory.name):
        raise EpisodeError("invalid episode package identifier")
    path = private_root() / directory.name
    if path.is_symlink():
        raise EpisodeError(
            f"package {directory.name}: private directory must not be a symlink"
        )
    return path


def content_path(directory: Path, name: str) -> Path:
    if name in PUBLIC_FILES:
        return directory / name
    if not private_name(name):
        raise EpisodeError(f"package {directory.name}: invalid manifest file name")
    return private_directory(directory) / name


def fingerprint(directory: Path, name: str) -> str:
    path = content_path(directory, name)
    if not path.is_file() or path.is_symlink():
        raise EpisodeError(f"package {directory.name}: missing regular file {name}")
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        raise EpisodeError(
            f"package {directory.name}: unreadable file {name}"
        ) from None


@overload
def read_private[T: Record](
    directory: Path, name: str, record: type[T], *, lines: Literal[True]
) -> list[T]: ...


@overload
def read_private[T: Record](
    directory: Path, name: str, record: type[T], *, lines: Literal[False] = False
) -> T: ...


def read_private[T: Record](
    directory: Path, name: str, record: type[T], *, lines: bool = False
) -> T | list[T]:
    # Pydantic/YAML errors can echo authored answers. Keep those diagnostics
    # outside public output, including malformed JSON/YAML and missing files.
    path = content_path(directory, name)
    try:
        return read_lines(path, record) if lines else read_yaml(path, record)
    except (ValueError, OSError, yaml.YAMLError):
        raise EpisodeError(
            f"package {directory.name}: invalid private file {name}"
        ) from None
