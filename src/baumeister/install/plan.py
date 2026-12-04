"""What a user's directory must hold, and how to get there from what is on disk.

`plan_install` reads the target and computes every change before anything is touched, so a
refusal or an unparsable file writes nothing; `apply_install` is the one function that writes,
and the CLI prints. Idempotence is a property of the plan: a directory that already holds the
install plans nothing.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path, PurePosixPath
from typing import Final, cast

from baumeister.install.bundle import Bundle
from baumeister.install.errors import InitRefused
from baumeister.reference import walk_files

CLAUDE_LABEL: Final = "Claude Code"
OPENCODE_LABEL: Final = "OpenCode"

SKILL_TAIL: Final = ("skills", "baumeister")
CLAUDE_DIR: Final = PurePosixPath(".claude")
OPENCODE_DIR: Final = PurePosixPath(".opencode")
AGENTS_DIR: Final = PurePosixPath(".claude/agents")
BLUEPRINTS: Final = PurePosixPath("blueprints")
GITIGNORE: Final = PurePosixPath(".gitignore")
AGENTS_MD: Final = PurePosixPath("AGENTS.md")
OPENCODE_JSON: Final = PurePosixPath("opencode.json")
OPENCODE_JSONC: Final = PurePosixPath("opencode.jsonc")
SKILL_FILE: Final = "SKILL.md"

RUNS_IGNORE: Final = "runs/\n"
RUNS_SPELLINGS: Final = frozenset({"runs", "runs/", "/runs", "/runs/"})

PATTERN: Final = "baumeister *"
ALLOW: Final = "allow"
OPENCODE_SCHEMA: Final = "https://opencode.ai/config.json"
SNIPPET: Final = '{"permission": {"bash": {"baumeister *": "allow"}}}'

AGENTS_LINE: Final = (
    "Minecraft builds here use the baumeister skill in `{path}`: blueprints go in "
    "`blueprints/` and every build lands in `runs/`."
)

_ALONE: Final = (
    "opencode.json is not plain JSON, so nothing was merged; add this by hand: " + SNIPPET
)
_JSONC: Final = (
    "an opencode.jsonc is not read, so no opencode.json was written; create one holding: " + SNIPPET
)
_LEFT: Final = 'opencode.json already sets "baumeister *"; left as you set it'


def _shape(key: str) -> str:
    return (
        f"opencode.json sets {key} in a form that cannot be merged, so nothing was written; add "
        f"this by hand: {SNIPPET}"
    )


class Harness(StrEnum):
    """The one harness an `init` invocation installs for."""

    CLAUDE = "claude"
    OPENCODE = "opencode"

    @property
    def label(self) -> str:
        """The name a person knows this harness by."""
        return CLAUDE_LABEL if self is Harness.CLAUDE else OPENCODE_LABEL

    @property
    def skill_dir(self) -> PurePosixPath:
        """Where the skill goes, relative to the target directory."""
        base = CLAUDE_DIR if self is Harness.CLAUDE else OPENCODE_DIR
        return base.joinpath(*SKILL_TAIL)


class Action(StrEnum):
    """What `apply_install` does with one path, in the word the CLI prints."""

    WRITE = "wrote"
    REMOVE = "removed"
    MAKE_DIR = "made"


@dataclass(frozen=True)
class Change:
    """One path to write, remove or make, relative to the target directory."""

    path: PurePosixPath
    action: Action
    content: bytes | None = None
    """The bytes for a WRITE and nothing for the others."""


@dataclass(frozen=True)
class InstallPlan:
    """Every change `init` would make, and the notes it would carry to stderr."""

    harness: Harness
    changes: tuple[Change, ...]
    notes: tuple[str, ...]
    """A permission entry left as the user set it, or a snippet to add by hand."""

    @property
    def empty(self) -> bool:
        return not self.changes


def plan_install(root: Path, harness: Harness, bundle: Bundle) -> InstallPlan:
    """Read `root` and compute every change; write nothing.

    Raises `InitRefused` when the target cannot take the scaffold as it stands: `blueprints` is
    a file, or the target is the checkout the bundle's hand-written files came from.
    """
    at = root.resolve()
    if bundle.origin is not None and at == bundle.origin:
        raise InitRefused(
            f"{at} is the baumeister checkout the skill comes from; run init in the directory "
            f"that should hold the installed skill"
        )
    if (at / BLUEPRINTS).is_file():
        raise InitRefused(
            f"{at / BLUEPRINTS} is a file, so the blueprints directory cannot be made; move or "
            f"remove it and run init again"
        )
    changes: list[Change] = []
    notes: list[str] = []
    changes.extend(_skill_changes(at, harness, bundle))
    if harness is Harness.CLAUDE:
        changes.extend(_agents_changes(at, bundle))
    if not (at / BLUEPRINTS).is_dir():
        changes.append(Change(BLUEPRINTS, Action.MAKE_DIR))
    changes.extend(_scaffold_changes(at, harness))
    if harness is Harness.OPENCODE:
        changes.extend(_permission_changes(at, notes))
    ordered = sorted(changes, key=lambda change: (change.path.as_posix(), change.action))
    return InstallPlan(harness=harness, changes=tuple(ordered), notes=tuple(notes))


def apply_install(root: Path, plan: InstallPlan) -> None:
    """Make the plan so: write bytes with parents made, remove, mkdir. Nothing else."""
    for change in plan.changes:
        target = root / change.path
        if change.action is Action.WRITE:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(change.content if change.content is not None else b"")
        elif change.action is Action.REMOVE:
            target.unlink()
        else:
            target.mkdir(parents=True, exist_ok=True)


def _skill_changes(root: Path, harness: Harness, bundle: Bundle) -> list[Change]:
    """The installed skill directory is owned wholly: missing and changed files written, files
    the composed skill lacks removed."""
    directory = root / harness.skill_dir
    if directory.exists() and not directory.is_dir():
        raise InitRefused(
            f"{directory} is a file, so the skill directory cannot be written there; move or "
            f"remove it and run init again"
        )
    existing: dict[PurePosixPath, bytes] = {}
    if directory.is_dir():
        for path, item in walk_files(directory, PurePosixPath()):
            try:
                existing[path] = item.read_bytes()
            except OSError:
                existing[path] = b""
    changes = [
        Change(harness.skill_dir / path, Action.WRITE, body)
        for path, body in bundle.skill.items()
        if existing.get(path) != body
    ]
    changes.extend(
        Change(harness.skill_dir / path, Action.REMOVE)
        for path in existing
        if path not in bundle.skill
    )
    return changes


def _agents_changes(root: Path, bundle: Bundle) -> list[Change]:
    """Only the files the bundle's `agents/` holds; anything else there is the user's."""
    changes: list[Change] = []
    for name, body in bundle.agents.items():
        target = AGENTS_DIR / name
        try:
            if (root / target).read_bytes() == body:
                continue
        except OSError:
            pass
        changes.append(Change(target, Action.WRITE, body))
    return changes


def _scaffold_changes(root: Path, harness: Harness) -> list[Change]:
    """`blueprints/` aside, one appended line each in `.gitignore` and `AGENTS.md` when no line
    already covers it; a file that does not end in a newline gains one first."""
    skill_path = f"{harness.skill_dir.as_posix()}/{SKILL_FILE}"
    gitignore = _line_change(
        root,
        GITIGNORE,
        RUNS_IGNORE,
        lambda line: line.strip() in RUNS_SPELLINGS,
    )
    agents_md = _line_change(
        root,
        AGENTS_MD,
        AGENTS_LINE.format(path=skill_path) + "\n",
        lambda line: skill_path in line,
    )
    return [change for change in (gitignore, agents_md) if change is not None]


def _line_change(
    root: Path, path: PurePosixPath, line: str, present: Callable[[str], bool]
) -> Change | None:
    target = root / path
    if target.exists() and not target.is_file():
        raise InitRefused(
            f"{target} is not a file, so a line cannot be added to it; move or remove it and "
            f"run init again"
        )
    try:
        kept = target.read_bytes()
    except OSError:
        return Change(path, Action.WRITE, line.encode("utf-8"))
    text = kept.decode("utf-8", errors="surrogateescape")
    if any(present(each) for each in text.splitlines()):
        return None
    if kept and not kept.endswith(b"\n"):
        kept += b"\n"
    return Change(path, Action.WRITE, kept + line.encode("utf-8"))


def _permission_changes(root: Path, notes: list[str]) -> list[Change]:
    """`permission.bash["baumeister *"] = "allow"`, merged into an existing `opencode.json`
    with every other key and its order kept. A file that is not plain JSON, or a bare
    `opencode.jsonc`, is never written: one note carries the snippet instead."""
    target = root / OPENCODE_JSON
    if target.exists() and not target.is_file():
        raise InitRefused(
            f"{target} is not a file, so the permission cannot be written; move or remove it "
            f"and run init again"
        )
    try:
        text = target.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        notes.append(_ALONE)
        return []
    except OSError:
        if (root / OPENCODE_JSONC).is_file():
            notes.append(_JSONC)
            return []
        return [Change(OPENCODE_JSON, Action.WRITE, _fresh_config())]
    try:
        parsed = json.loads(text)
    except ValueError:
        notes.append(_ALONE)
        return []
    if not isinstance(parsed, dict):
        notes.append(_ALONE)
        return []
    settings = cast(dict[str, object], parsed)
    permission = settings.setdefault("permission", {})
    if not isinstance(permission, dict):
        notes.append(_shape("permission"))
        return []
    rules = cast(dict[str, object], permission)
    bash = rules.setdefault("bash", {})
    if not isinstance(bash, dict):
        notes.append(_shape("permission.bash"))
        return []
    patterns = cast(dict[str, object], bash)
    if PATTERN in patterns:
        notes.append(_LEFT)
        return []
    patterns[PATTERN] = ALLOW
    return [Change(OPENCODE_JSON, Action.WRITE, _dump(settings))]


def _fresh_config() -> bytes:
    config: dict[str, object] = {
        "$schema": OPENCODE_SCHEMA,
        "permission": {"bash": {PATTERN: ALLOW}},
    }
    return _dump(config)


def _dump(config: object) -> bytes:
    return (json.dumps(config, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
