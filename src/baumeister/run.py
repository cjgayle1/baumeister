"""What a finished run leaves on disk.

A run directory is the archival artifact of one build: `manifest.json` says what was asked for
and what produced it, `prompt.txt` holds the words a person typed, `events.jsonl` holds every
write in order, and `final.schem` holds the finalized build, written by a Delivery rather than
here (ADR-003). Beside them sits `iter_01/`, one pass of the agent loop: the blueprint that was
run, the pictures of it and the sidecar that says what they are (D10). The layout is
`docs/03-architecture.md`'s, not a new one.

The clock is read exactly once per run, in `new_manifest`. `write_run` takes the stamp for the
directory name off `created_at` rather than asking the clock again, so the name and the manifest
cannot disagree and the writer is a pure function of its arguments: the same manifest and the
same build give the same directory name and the same bytes.

`MANIFEST_SCHEMA` is versioned from the first manifest. A field added with a safe default does
not bump it; a field removed, renamed or given a new meaning does, and the reader grows a branch
or refuses the number by name. A reader that silently misreads an old run is worse than one that
refuses it.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from typing import Final, cast

from baumeister import __version__
from baumeister.build import Build
from baumeister.drop import DATA_VERSION, DROP
from baumeister.errors import BaumeisterError
from baumeister.events import write_events

MANIFEST_SCHEMA: Final = 1
MANIFEST_NAME: Final = "manifest.json"
PROMPT_NAME: Final = "prompt.txt"
EVENTS_NAME: Final = "events.jsonl"
SCHEMATIC_NAME: Final = "final.schem"

ITERATION_PREFIX: Final = "iter_"
ITERATION_PAD: Final = 2
RENDERS_NAME: Final = "renders"
BLUEPRINT_NAME: Final = "blueprint.py"
FIRST_ITERATION: Final = 1

RUNS_DIR_ENV: Final = "BAUMEISTER_RUNS_DIR"
RUNS_DIR_NAME: Final = "runs"

HARNESS_ENV: Final = "BAUMEISTER_HARNESS"
CLAUDE_CODE_ENV: Final = "CLAUDECODE"
OPENCODE_ENV: Final = "OPENCODE_PID"
CLAUDE_CODE_HARNESS: Final = "claude-code"
OPENCODE_HARNESS: Final = "opencode"
UNKNOWN_HARNESS: Final = "unknown"

STAMP_FORMAT: Final = "%Y%m%d-%H%M%S"
SLUG_LIMIT: Final = 48
DEFAULT_SLUG: Final = "build"
SLUG_SEPARATOR: Final = "-"

ENCODING: Final = "utf-8"
INDENT: Final = 2


class ManifestInvalid(BaumeisterError):
    """A manifest is missing, unreadable, or not schema 1."""


class NoRun(BaumeisterError):
    """No run directory was found where one was expected."""


class NoIteration(BaumeisterError):
    """A run holds no iteration directory to render into."""


@dataclass(frozen=True)
class Iteration:
    """One pass of the agent loop, as the manifest lists it.

    `build` writes one row, `iter_01` (D10). The list exists so the arrival of the loop in P4
    appends rows to a list the schema already has, rather than a schema version.
    """

    index: int
    directory: str

    def as_dict(self) -> dict[str, object]:
        return {"index": self.index, "directory": self.directory}


@dataclass(frozen=True)
class Manifest:
    """Manifest schema 1: what was asked for, and what produced it."""

    schema: int
    baumeister_version: str
    created_at: str
    prompt: str
    style: str | None
    seed: int
    api_version: int
    drop: str
    data_version: int
    harness: str
    parent: str | None
    iterations: tuple[Iteration, ...]
    parent_fingerprint: str | None = None
    parent_prompt: str | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "schema": self.schema,
            "baumeister_version": self.baumeister_version,
            "created_at": self.created_at,
            "prompt": self.prompt,
            "style": self.style,
            "seed": self.seed,
            "api_version": self.api_version,
            "drop": self.drop,
            "data_version": self.data_version,
            "harness": self.harness,
            "parent": self.parent,
            **(
                {"parent_fingerprint": self.parent_fingerprint}
                if self.parent_fingerprint is not None
                else {}
            ),
            **({"parent_prompt": self.parent_prompt} if self.parent_prompt is not None else {}),
            "iterations": [iteration.as_dict() for iteration in self.iterations],
        }


@dataclass(frozen=True)
class RunDirectory:
    """The files a run leaves. `write_run` writes the first three, a Delivery the schematic."""

    path: Path

    @property
    def manifest_path(self) -> Path:
        return self.path / MANIFEST_NAME

    @property
    def prompt_path(self) -> Path:
        return self.path / PROMPT_NAME

    @property
    def events_path(self) -> Path:
        return self.path / EVENTS_NAME

    @property
    def schematic_path(self) -> Path:
        return self.path / SCHEMATIC_NAME


def iteration_name(index: int) -> str:
    """`iter_01`.

    Zero-padded to ITERATION_PAD digits and wider when it must be, the same rule
    `views/space.label` states for a view name: the padding is a minimum, not a width.
    """
    return f"{ITERATION_PREFIX}{index:0{ITERATION_PAD}d}"


@dataclass(frozen=True)
class IterationDirectory:
    """One pass of the agent loop on disk (D10): the blueprint that made it, the pictures, and
    the sidecar that says what they are.

    The sidecar's own file name is not here. `render/sidecar.py` owns it, and this module learns
    nothing about pictures: it makes the directories and copies the source, and whoever renders
    fills `renders/`.
    """

    path: Path
    index: int

    @property
    def blueprint_path(self) -> Path:
        return self.path / BLUEPRINT_NAME

    @property
    def renders_path(self) -> Path:
        return self.path / RENDERS_NAME

    def row(self) -> Iteration:
        """The manifest row for this iteration: its index and its directory name."""
        return Iteration(index=self.index, directory=self.path.name)


def write_iteration(run: RunDirectory, index: int, blueprint: Path) -> IterationDirectory:
    """Creates `<run>/iter_NN/renders/` and copies the blueprint in verbatim.

    The copy is the source that produced this iteration, byte for byte, because a run is
    archival and a blueprint that has been edited since is no longer what was built.
    """
    iteration = IterationDirectory(path=run.path / iteration_name(index), index=index)
    iteration.renders_path.mkdir(parents=True)
    shutil.copyfile(blueprint, iteration.blueprint_path)
    return iteration


def detect_harness() -> str:
    """Which coding agent ran this build.

    Ordered, not a set of independent checks: a Claude Code session on a machine where OpenCode
    runs further up the process tree carries both markers, while the reverse does not happen.
    `BAUMEISTER_HARNESS` overrides everything, so a harness we have never heard of can name
    itself.
    """
    override = os.environ.get(HARNESS_ENV, "").strip()
    if override:
        return override
    if os.environ.get(CLAUDE_CODE_ENV):
        return CLAUDE_CODE_HARNESS
    if os.environ.get(OPENCODE_ENV):
        return OPENCODE_HARNESS
    return UNKNOWN_HARNESS


def run_slug(text: str) -> str:
    """The prompt as one path component: lowercase, hyphenated, capped, never empty."""
    collapsed = re.sub(r"[^a-z0-9]+", SLUG_SEPARATOR, text.lower()).strip(SLUG_SEPARATOR)
    return collapsed[:SLUG_LIMIT].strip(SLUG_SEPARATOR) or DEFAULT_SLUG


def default_runs_root() -> Path:
    """Where run directories go: `BAUMEISTER_RUNS_DIR`, else `runs/` under the current directory."""
    override = os.environ.get(RUNS_DIR_ENV)
    if override:
        return Path(override).expanduser()
    return Path.cwd() / RUNS_DIR_NAME


def latest_run(root: Path) -> RunDirectory:
    """The newest run under `root`: the greatest directory name holding a MANIFEST_NAME.

    By name rather than by modification time, because the name carries the stamp the manifest was
    written with (`_stamp`) and a same-second collision gains `-2`, so the names sort in creation
    order; copying a runs tree rewrites every mtime and would silently reorder it. A directory
    with no manifest is not a run and is passed over. Raises NoRun when nothing qualifies.
    """
    try:
        entries = sorted(root.iterdir(), key=lambda path: path.name, reverse=True)
    except OSError:
        entries = []
    for candidate in entries:
        if (candidate / MANIFEST_NAME).is_file():
            return RunDirectory(path=candidate)
    raise NoRun(
        f"there is no run under {root}; build something first, or name a run directory. "
        f"A run is a directory holding a {MANIFEST_NAME}"
    )


def latest_iteration(run: RunDirectory) -> IterationDirectory:
    """The newest iteration the run's manifest lists, as a directory that exists.

    By the manifest rather than by a scan for `iter_*`: the manifest is the record of what a run
    holds, and a directory nobody wrote a row for is not an iteration. Raises NoIteration when the
    list is empty or the directory its greatest row names is not there, and ManifestInvalid when
    the manifest cannot be read.
    """
    manifest = read_manifest(run.manifest_path)
    if not manifest.iterations:
        raise NoIteration(
            f"{run.path} lists no iteration in its {MANIFEST_NAME}, so there is no "
            f"{ITERATION_PREFIX}NN directory to draw into; a run written before iterations "
            f"existed has to be built again"
        )
    row = max(manifest.iterations, key=lambda iteration: iteration.index)
    path = run.path / row.directory
    if not path.is_dir():
        raise NoIteration(
            f"{run.path}'s {MANIFEST_NAME} lists iteration {row.index} as {row.directory}, and "
            f"{path} is not there"
        )
    return IterationDirectory(path=path, index=row.index)


def new_manifest(
    *,
    prompt: str,
    seed: int,
    api_version: int,
    style: str | None = None,
    parent: str | None = None,
    parent_fingerprint: str | None = None,
    parent_prompt: str | None = None,
    iterations: Sequence[Iteration] = (),
) -> Manifest:
    """The only place in a run that reads the clock.

    `drop` and `data_version` come from `baumeister.drop` and are never arguments: there is one
    pinned drop at a time (ADR-015), and a run that claims a different one would be a lie.
    """
    return Manifest(
        schema=MANIFEST_SCHEMA,
        baumeister_version=__version__,
        created_at=datetime.now().astimezone().isoformat(timespec="seconds"),
        prompt=prompt,
        style=style,
        seed=seed,
        api_version=api_version,
        drop=DROP,
        data_version=DATA_VERSION,
        harness=detect_harness(),
        parent=parent,
        iterations=tuple(iterations),
        parent_fingerprint=parent_fingerprint,
        parent_prompt=parent_prompt,
    )


def write_run(
    root: Path, slug: str, manifest: Manifest, build: Build, *, grandparent: str | None = None
) -> RunDirectory:
    """Creates `<root>/<stamp>-<slug>/` and writes the three files into it.

    The stamp is `manifest.created_at`, so the name and the manifest cannot disagree. The slug
    is made safe on the way in, because it becomes a path component. A name already taken gains
    `-2`, `-3`, and so on, so two runs of the same prompt in the same second neither merge nor
    fail. When supplied, `grandparent` is the parent run's own recorded parent path.
    """
    directory = _free_path(root, f"{_stamp(manifest)}{SLUG_SEPARATOR}{run_slug(slug)}")
    if grandparent is not None and str(directory.resolve()) == grandparent:
        raise ManifestInvalid(
            f"parent run {manifest.parent} already names {directory} as its parent"
        )
    directory.mkdir(parents=True)
    run = RunDirectory(path=directory)
    run.manifest_path.write_text(
        json.dumps(manifest.as_dict(), indent=INDENT, ensure_ascii=False) + "\n",
        encoding=ENCODING,
    )
    run.prompt_path.write_text(manifest.prompt, encoding=ENCODING)
    write_events(run.events_path, build.events)
    return run


def read_manifest(path: Path) -> Manifest:
    """The inverse of the manifest `write_run` writes.

    Strict: run directories are archival, so a reader that guesses at a field it does not
    recognise only hides the drift.
    """
    return read_manifest_source(path)[0]


def read_manifest_snapshot(path: Path) -> tuple[Manifest, str]:
    manifest, raw = read_manifest_source(path)
    return manifest, sha256(raw).hexdigest()


def read_manifest_source(path: Path) -> tuple[Manifest, bytes]:
    raw = _read_manifest_bytes(path)
    return _parse_manifest(raw, path), raw


def _parse_manifest(raw: bytes, path: Path) -> Manifest:
    payload = _payload(raw, path)
    _check_schema(payload, path)
    return Manifest(
        schema=MANIFEST_SCHEMA,
        baumeister_version=_string(payload, "baumeister_version", path),
        created_at=_string(payload, "created_at", path),
        prompt=_string(payload, "prompt", path),
        style=_optional_string(payload, "style", path),
        seed=_integer(payload, "seed", path),
        api_version=_integer(payload, "api_version", path),
        drop=_string(payload, "drop", path),
        data_version=_integer(payload, "data_version", path),
        harness=_string(payload, "harness", path),
        parent=_optional_string(payload, "parent", path),
        iterations=_iterations(payload, path),
        parent_fingerprint=_optional_string(payload, "parent_fingerprint", path),
        parent_prompt=_optional_string(payload, "parent_prompt", path),
    )


def _stamp(manifest: Manifest) -> str:
    try:
        return datetime.fromisoformat(manifest.created_at).strftime(STAMP_FORMAT)
    except ValueError as error:
        raise ManifestInvalid(
            f"the manifest carries created_at {manifest.created_at!r}, "
            f"which is not an ISO-8601 timestamp ({error})"
        ) from error


def _free_path(root: Path, name: str) -> Path:
    candidate = root / name
    attempt = 1
    while candidate.exists():
        attempt += 1
        candidate = root / f"{name}{SLUG_SEPARATOR}{attempt}"
    return candidate


def _read_manifest_bytes(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError as error:
        raise ManifestInvalid(f"the run manifest {path} cannot be read ({error})") from error


def _payload(raw: bytes, path: Path) -> dict[str, object]:
    try:
        text = raw.decode(ENCODING)
    except UnicodeDecodeError as error:
        raise ManifestInvalid(f"the run manifest {path} is not UTF-8 text ({error})") from error
    try:
        parsed = json.loads(text)
    except ValueError as error:
        raise ManifestInvalid(f"the run manifest {path} is not readable JSON ({error})") from error
    if not isinstance(parsed, dict):
        raise ManifestInvalid(
            f"the run manifest {path} holds a {type(parsed).__name__}, not an object"
        )
    return cast(dict[str, object], parsed)


def _check_schema(payload: dict[str, object], path: Path) -> None:
    found = payload.get("schema")
    if isinstance(found, bool) or not isinstance(found, int) or found != MANIFEST_SCHEMA:
        raise ManifestInvalid(
            f"the run manifest {path} carries schema {found!r}, but this build of baumeister "
            f"reads schema {MANIFEST_SCHEMA}"
        )


def _string(payload: dict[str, object], key: str, path: Path) -> str:
    value = payload.get(key)
    if not isinstance(value, str):
        raise ManifestInvalid(_problem(path, key, value, "a string"))
    return value


def _optional_string(payload: dict[str, object], key: str, path: Path) -> str | None:
    value = payload.get(key)
    if value is None or isinstance(value, str):
        return value
    raise ManifestInvalid(_problem(path, key, value, "a string or null"))


def _integer(payload: dict[str, object], key: str, path: Path) -> int:
    value = payload.get(key)
    if not isinstance(value, int) or isinstance(value, bool):
        raise ManifestInvalid(_problem(path, key, value, "a whole number"))
    return value


def _iterations(payload: dict[str, object], path: Path) -> tuple[Iteration, ...]:
    rows = payload.get("iterations")
    if not isinstance(rows, list):
        raise ManifestInvalid(_problem(path, "iterations", rows, "a list"))
    return tuple(_iteration(row, path) for row in cast(list[object], rows))


def _iteration(row: object, path: Path) -> Iteration:
    if not isinstance(row, dict):
        raise ManifestInvalid(_problem(path, "iterations", row, "a list of objects"))
    fields = cast(dict[str, object], row)
    return Iteration(
        index=_integer(fields, "index", path),
        directory=_string(fields, "directory", path),
    )


def _problem(path: Path, key: str, found: object, wanted: str) -> str:
    missing = "nothing" if found is None else repr(found)
    return f"the run manifest {path} carries {key} {missing}, where {wanted} belongs"
