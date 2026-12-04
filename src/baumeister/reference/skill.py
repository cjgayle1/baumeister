"""The skill directory: the files the package generates for it, and whether a directory holds them.

`skills/baumeister/` is what a plugin or `baumeister init` carries to a user, so the generated
reference and the styles live inside it. This module computes every file the package generates
for that directory, as bytes keyed by path relative to it, and compares a directory on disk with
that set. It reads and never writes: the CLI is the one place that touches disk.

The package `__init__` imports this module's constants before its own names exist, so the two
names this module needs back from the package, `render_reference` and `REGENERATE`, are imported
where they are used.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from importlib import resources
from importlib.resources.abc import Traversable
from pathlib import Path, PurePosixPath
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from baumeister.palette import PACKAGE, PaletteTiers
from baumeister.reference.errors import ReferenceStale
from baumeister.style import STYLES_PATH

if TYPE_CHECKING:
    from baumeister.reference import Reference

SKILL_DIR: Final = Path("skills/baumeister")
"""The product's home, relative to the repository root."""

REFERENCE_FILE: Final = PurePosixPath("reference/api.md")
"""The one file under `reference/` the generator owns; the rest of the directory is left alone."""

STYLES_DIR: Final = PurePosixPath("styles")
"""Wholly owned: every file under it comes from the package's styles directory."""

IGNORED: Final = frozenset({"__pycache__"})
"""Directory names skipped on both sides, with every name that starts with a dot."""


@dataclass(frozen=True)
class SkillCopy:
    """The reference rendered, and every generated file keyed relative to the skill directory."""

    reference: Reference
    files: Mapping[PurePosixPath, bytes]
    """Every generated file, keyed relative to the skill directory."""


@dataclass(frozen=True)
class SkillDrift:
    """What a directory on disk is missing, what differs, and what the package does not have."""

    missing: tuple[PurePosixPath, ...]
    differs: tuple[PurePosixPath, ...]
    stray: tuple[PurePosixPath, ...]
    """Files under `STYLES_DIR` in the skill directory that the package does not have."""

    @property
    def clean(self) -> bool:
        return not (self.missing or self.differs or self.stray)


def skill_copy(
    tiers: PaletteTiers | None = None, *, styles: Traversable | None = None
) -> SkillCopy:
    """The reference rendered, plus every file under the package's styles directory, walked
    recursively, dotfiles and `__pycache__` skipped. `styles` exists for tests.
    """
    from baumeister.reference import render_reference

    made = render_reference(tiers)
    files: dict[PurePosixPath, bytes] = {REFERENCE_FILE: made.markdown.encode("utf-8")}
    source = styles if styles is not None else resources.files(PACKAGE).joinpath(*STYLES_PATH)
    for path, item in walk_files(source, STYLES_DIR):
        files[path] = item.read_bytes()
    return SkillCopy(reference=made, files=MappingProxyType(files))


def skill_drift(root: Path, copy: SkillCopy) -> SkillDrift:
    """Compare a directory on disk with what the package generates, without touching it."""
    missing: list[PurePosixPath] = []
    differs: list[PurePosixPath] = []
    for path, expected in copy.files.items():
        try:
            found = (root / path).read_bytes()
        except OSError:
            missing.append(path)
            continue
        if found != expected:
            differs.append(path)
    strays: list[PurePosixPath] = []
    styles_root = root / STYLES_DIR
    if styles_root.is_dir():
        strays = [path for path, _ in walk_files(styles_root, STYLES_DIR) if path not in copy.files]
    return SkillDrift(
        missing=tuple(sorted(missing)),
        differs=tuple(sorted(differs)),
        stray=tuple(sorted(strays)),
    )


def check_skill(root: Path | None = None, *, styles: Traversable | None = None) -> SkillCopy:
    """Raises `ReferenceStale` when the directory is not what the package makes: one line naming
    the root, each drifted path with what is wrong with it, and `REGENERATE`.
    """
    from baumeister.reference import REGENERATE

    at = root or SKILL_DIR
    copy = skill_copy(styles=styles)
    drift = skill_drift(at, copy)
    if not drift.clean:
        verdicts = {
            **{path: "is missing" for path in drift.missing},
            **{path: "is out of date" for path in drift.differs},
            **{path: "is stray" for path in drift.stray},
        }
        detail = ", ".join(f"{path} {verdicts[path]}" for path in sorted(verdicts))
        raise ReferenceStale(f"{at} is not what the code makes: {detail}; run {REGENERATE}")
    return copy


def is_generated(path: PurePosixPath) -> bool:
    """Whether the generator owns this path of the skill directory: the reference file itself,
    or anything under `STYLES_DIR`. Everything else is read as hand-written data."""
    return path == REFERENCE_FILE or path.parts[: len(STYLES_DIR.parts)] == STYLES_DIR.parts


def walk_files(
    source: Traversable, prefix: PurePosixPath
) -> Iterator[tuple[PurePosixPath, Traversable]]:
    """Every file under `source`, keyed relative to `prefix`, dotfiles and `__pycache__`
    skipped, depth first in name order."""
    for entry in sorted(source.iterdir(), key=lambda item: item.name):
        if _skipped(entry.name):
            continue
        if entry.is_dir():
            yield from walk_files(entry, prefix / entry.name)
        else:
            yield prefix / entry.name, entry


def _skipped(name: str) -> bool:
    return name.startswith(".") or name in IGNORED
