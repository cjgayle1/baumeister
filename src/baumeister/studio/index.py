"""The index: one SQLite file of every run under every listed root, rebuilt whole each time.

It is a disposable copy (ADR-018, D2). The run directories are the source of truth and the
owner's marks live beside them, so deleting the index and rebuilding gives the same content.
"The same" is logical, not byte for byte: two rebuilds over one tree give equal
`iterdump()` text, because rows go in sorted order and nothing stored depends on the clock,
on modification times or on the order the roots were listed in.

What a root holds is read from its contents, never recorded. A child whose manifest is a
benchmark result makes the root a set; any other child with a manifest is a run; a child some of
whose own children are results is a set inside a results tree. A problem with one run, one
sidecar or one judgement is a line in the report and never stops the rebuild.
"""

from __future__ import annotations

import json
import os
import sqlite3
import tempfile
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from threading import Event
from typing import Final, cast

from baumeister.errors import BaumeisterError
from baumeister.lint import LINT_NAME
from baumeister.run import (
    MANIFEST_NAME,
    SCHEMATIC_NAME,
    Manifest,
    ManifestInvalid,
    read_manifest_snapshot,
)
from baumeister.studio.locks import exclusive_lock
from baumeister.studio.marks import MARKS_NAME, Marks, MarksInvalid, clean_tags, read_marks
from baumeister.studio.paths import confined_path
from baumeister.studio.roots import ROOTS_NAME, data_dir, read_roots, resolve_root, resolve_roots
from baumeister.studio.sets import (
    LineScore,
    Problem,
    ResultUnreadable,
    SetResult,
    is_result,
    read_line_scores,
    read_result,
)

INDEX_SCHEMA: Final = 3
INDEX_NAME: Final = "index.sqlite"
ENCODING: Final = "utf-8"

ROOT_GONE: Final = "the listed root is gone, so nothing under it is indexed"
ROOT_UNREADABLE: Final = "the listed root cannot be read ({error}); nothing under it is indexed"
ROOT_UNRESOLVED: Final = "the listed root cannot be resolved ({error}); nothing under it is indexed"

SCHEMA: Final = (
    "CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
    """CREATE TABLE roots (
  path TEXT PRIMARY KEY,
  kind TEXT NOT NULL CHECK (kind IN ('runs', 'set', 'results'))
)""",
    """CREATE TABLE collections (
  path TEXT PRIMARY KEY,
  root TEXT NOT NULL REFERENCES roots (path),
  name TEXT NOT NULL
)""",
    """CREATE TABLE runs (
  path TEXT PRIMARY KEY,
  fingerprint TEXT NOT NULL,
  root TEXT NOT NULL REFERENCES roots (path),
  name TEXT NOT NULL,
  prompt TEXT NOT NULL,
  style TEXT,
  seed INTEGER NOT NULL,
  drop_name TEXT NOT NULL,
  data_version INTEGER NOT NULL,
  api_version INTEGER NOT NULL,
  baumeister_version TEXT NOT NULL,
  created_at TEXT NOT NULL,
  harness TEXT NOT NULL,
  parent TEXT,
  parent_fingerprint TEXT,
  iteration_count INTEGER NOT NULL,
  latest_iteration TEXT,
  has_schematic INTEGER NOT NULL,
  lint_clean INTEGER,
  lint_total INTEGER,
  lint_findings INTEGER,
  lint_raw_share REAL,
  lint_carve_share REAL,
  favorite INTEGER NOT NULL,
  note TEXT NOT NULL,
  collection TEXT REFERENCES collections (path),
  result_schema INTEGER,
  prompt_id TEXT,
  prompt_index INTEGER,
  arm TEXT,
  result_status TEXT,
  started_at TEXT,
  finished_at TEXT
)""",
    "CREATE INDEX runs_fingerprint ON runs (fingerprint)",
    "CREATE INDEX runs_parent ON runs (parent)",
    "CREATE INDEX runs_parent_fingerprint ON runs (parent_fingerprint)",
    """CREATE TABLE run_tags (
  run TEXT NOT NULL REFERENCES runs (path),
  position INTEGER NOT NULL,
  tag TEXT NOT NULL,
  PRIMARY KEY (run, tag)
)""",
    """CREATE TABLE judge_scores (
  run TEXT NOT NULL REFERENCES runs (path),
  label TEXT NOT NULL,
  position INTEGER NOT NULL,
  line TEXT NOT NULL,
  score INTEGER NOT NULL,
  reason TEXT NOT NULL,
  PRIMARY KEY (run, label, line)
)""",
)

RUN_COLUMNS: Final = (
    "path",
    "fingerprint",
    "root",
    "name",
    "prompt",
    "style",
    "seed",
    "drop_name",
    "data_version",
    "api_version",
    "baumeister_version",
    "created_at",
    "harness",
    "parent",
    "parent_fingerprint",
    "iteration_count",
    "latest_iteration",
    "has_schematic",
    "lint_clean",
    "lint_total",
    "lint_findings",
    "lint_raw_share",
    "lint_carve_share",
    "favorite",
    "note",
    "collection",
    "result_schema",
    "prompt_id",
    "prompt_index",
    "arm",
    "result_status",
    "started_at",
    "finished_at",
)


class IndexUnwritable(BaumeisterError):
    """The index file or its directory cannot be written."""


class RootKind(StrEnum):
    RUNS = "runs"
    SET = "set"
    RESULTS = "results"


@dataclass(frozen=True)
class FoundRun:
    """A run directory and its manifest, and the result it was delivered for when in a set."""

    path: Path
    manifest: Manifest
    fingerprint: str
    result: SetResult | None = None
    collection: Path | None = None


@dataclass(frozen=True)
class FoundSet:
    path: Path
    results: tuple[SetResult, ...]

    @property
    def name(self) -> str:
        return self.path.name


@dataclass(frozen=True)
class RootContents:
    path: Path
    kind: RootKind
    runs: tuple[FoundRun, ...]
    sets: tuple[FoundSet, ...]
    problems: tuple[Problem, ...]

    @property
    def found(self) -> bool:
        return bool(self.runs or self.sets)


@dataclass(frozen=True)
class RebuildReport:
    roots: int
    runs: int
    collections: int
    problems: tuple[Problem, ...]


@dataclass
class _Survey:
    runs: list[FoundRun] = field(default_factory=lambda: [])
    sets: list[FoundSet] = field(default_factory=lambda: [])
    problems: list[Problem] = field(default_factory=lambda: [])


@dataclass(frozen=True)
class _Lint:
    clean: int | None = None
    total: int | None = None
    findings: int | None = None
    raw_share: float | None = None
    carve_share: float | None = None


def index_path() -> Path:
    return data_dir() / INDEX_NAME


def survey(root: Path) -> RootContents:
    """What `root` holds, by the rule in the module docstring. Reads and never writes.

    A root that is gone, or that cannot be read, holds nothing and says so as its one problem.
    """
    try:
        resolved = resolve_root(root)
    except (OSError, RuntimeError, ValueError) as error:
        return RootContents(
            root, RootKind.RUNS, (), (), (Problem(root, ROOT_UNRESOLVED.format(error=error)),)
        )
    found = _Survey()
    try:
        listed = resolved.is_dir()
        children = list(_children(resolved)) if listed else []
    except OSError as error:
        return RootContents(
            resolved,
            RootKind.RUNS,
            (),
            (),
            (Problem(resolved, ROOT_UNREADABLE.format(error=error)),),
        )
    if not listed:
        return RootContents(resolved, RootKind.RUNS, (), (), (Problem(resolved, ROOT_GONE),))
    results: list[Path] = []
    for child in children:
        try:
            if is_result(child):
                results.append(child)
            elif (
                manifest := confined_path(child, MANIFEST_NAME, strict=True)
            ) is not None and manifest.is_file():
                _plain_run(child, found)
            else:
                grandchildren = list(_children(child))
                if any(is_result(grandchild) for grandchild in grandchildren):
                    _set(child, grandchildren, found)
                else:
                    _unreadable_results(grandchildren, found)
        except OSError as error:
            found.problems.append(Problem(child, f"cannot be read ({error}); it is left out"))
    if results:
        _set(resolved, results, found)
    sets = sorted(found.sets, key=lambda entry: entry.path)
    if any(entry.path != resolved for entry in sets):
        kind = RootKind.RESULTS
    elif sets:
        kind = RootKind.SET
    else:
        kind = RootKind.RUNS
    return RootContents(
        path=resolved,
        kind=kind,
        runs=tuple(sorted(found.runs, key=lambda run: run.path)),
        sets=tuple(sets),
        problems=tuple(found.problems),
    )


def rebuild(
    roots: Sequence[Path] | None, path: Path, *, stopped: Event | None = None
) -> RebuildReport:
    """Writes a fresh index of `roots` to `path` and reports what went in and what could not.

    With no explicit roots, reads the roots list beside the index under the rebuild lock.
    The new index is filled in a temporary file beside `path` and moved onto it, so a reader sees
    the old index or the new one. An existing index is never opened. Raises IndexUnwritable when
    the file cannot be written; nothing about a root or a run raises.
    """
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with exclusive_lock(path.with_suffix(path.suffix + ".lock"), stopped=stopped):
            return _rebuild(roots, path)
    except (OSError, sqlite3.Error) as error:
        raise IndexUnwritable(f"the index {path} cannot be rebuilt ({error})") from error


def _rebuild(roots: Sequence[Path] | None, path: Path) -> RebuildReport:
    problems: list[Problem] = []

    def unresolved(root: Path, error: Exception) -> None:
        problems.append(Problem(root, ROOT_UNRESOLVED.format(error=error)))

    listed = (
        read_roots(path.with_name(ROOTS_NAME), on_error=unresolved)
        if roots is None
        else resolve_roots(roots, on_error=unresolved)
    )
    surveyed: list[RootContents] = []
    for root in sorted(listed):
        contents = survey(root)
        problems.extend(contents.problems)
        try:
            there = root.is_dir()
        except OSError:
            there = False
        if there:
            surveyed.append(contents)
    handle, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    os.close(handle)
    try:
        counts = _fill(Path(temporary), surveyed, problems)
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
    return RebuildReport(
        roots=len(surveyed), runs=counts[0], collections=counts[1], problems=tuple(problems)
    )


def dump(path: Path) -> str:
    """The index as SQL text, which is what "the same index" means (PD5)."""
    connection = sqlite3.connect(path)
    try:
        return "\n".join(connection.iterdump())
    finally:
        connection.close()


def _fill(
    target: Path, surveyed: Sequence[RootContents], problems: list[Problem]
) -> tuple[int, int]:
    connection = sqlite3.connect(target, isolation_level=None)
    try:
        connection.execute("BEGIN")
        for statement in SCHEMA:
            connection.execute(statement)
        connection.execute("INSERT INTO meta VALUES ('schema', ?)", (str(INDEX_SCHEMA),))
        runs: dict[Path, tuple[Path, FoundRun]] = {}
        collections: dict[Path, Path] = {}
        for contents in surveyed:
            connection.execute(
                "INSERT INTO roots VALUES (?, ?)", (str(contents.path), contents.kind.value)
            )
            for entry in contents.sets:
                collections.setdefault(entry.path, contents.path)
            for run in contents.runs:
                runs.setdefault(run.path, (contents.path, run))
        for collection, root in sorted(collections.items()):
            connection.execute(
                "INSERT INTO collections VALUES (?, ?, ?)",
                (str(collection), str(root), collection.name),
            )
        placeholders = ", ".join("?" for _ in RUN_COLUMNS)
        insert_run = f"INSERT INTO runs ({', '.join(RUN_COLUMNS)}) VALUES ({placeholders})"
        inserted = 0
        for run_path, (root, run) in sorted(runs.items()):
            connection.execute("SAVEPOINT run")
            try:
                _insert_run(connection, insert_run, run, root, problems)
            except OSError as error:
                reason = f"cannot be read ({error})"
            except OverflowError as error:
                reason = f"holds a number beyond what the index stores ({error})"
            except UnicodeEncodeError as error:
                reason = f"contains text the index cannot store ({error})"
            else:
                reason = None
                inserted += 1
            if reason is not None:
                connection.execute("ROLLBACK TO run")
                problems.append(Problem(run_path, f"{reason}; the run is left out"))
            connection.execute("RELEASE run")
        connection.execute("COMMIT")
        return inserted, len(collections)
    finally:
        connection.close()


def _insert_run(
    connection: sqlite3.Connection,
    statement: str,
    run: FoundRun,
    root: Path,
    problems: list[Problem],
) -> None:
    marks = _marks(run.path, problems)
    connection.execute(statement, _run_row(run, root, marks, problems))
    path = str(run.path)
    for position, tag in enumerate(clean_tags(marks.tags)):
        connection.execute("INSERT INTO run_tags VALUES (?, ?, ?)", (path, position, tag))
    try:
        scores = _scores(run, problems)
    except OSError as error:
        problems.append(Problem(run.path, f"its judgements cannot be read ({error})"))
        return
    for score in scores:
        try:
            connection.execute(
                "INSERT INTO judge_scores VALUES (?, ?, ?, ?, ?, ?)",
                (path, score.label, score.position, score.line, score.score, score.reason),
            )
        except OverflowError as error:
            problems.append(
                Problem(
                    run.path,
                    f"the {score.label} score for line {score.line} is beyond what the "
                    f"index stores ({error}); the line is left out",
                )
            )


def _run_row(
    run: FoundRun, root: Path, marks: Marks, problems: list[Problem]
) -> tuple[object, ...]:
    manifest = run.manifest
    iteration = _latest_iteration(run)
    lint_path = confined_path(iteration, LINT_NAME) if iteration is not None else None
    lint = _lint(lint_path, problems) if lint_path is not None else _Lint()
    schematic = confined_path(run.path, SCHEMATIC_NAME)
    result = run.result
    name = run.path.name
    if result is not None:
        name = result.delivered_run or result.id
    return (
        str(run.path),
        run.fingerprint,
        str(root),
        name,
        manifest.prompt,
        manifest.style,
        manifest.seed,
        manifest.drop,
        manifest.data_version,
        manifest.api_version,
        manifest.baumeister_version,
        manifest.created_at,
        manifest.harness,
        manifest.parent,
        manifest.parent_fingerprint,
        len(manifest.iterations),
        iteration.name if iteration is not None else None,
        int(schematic is not None and schematic.is_file()),
        lint.clean,
        lint.total,
        lint.findings,
        lint.raw_share,
        lint.carve_share,
        int(marks.favorite),
        marks.note,
        str(run.collection) if run.collection is not None else None,
        result.schema if result is not None else None,
        result.id if result is not None else None,
        result.index if result is not None else None,
        result.arm if result is not None else None,
        result.status if result is not None else None,
        result.started_at if result is not None else None,
        result.finished_at if result is not None else None,
    )


def _marks(run: Path, problems: list[Problem]) -> Marks:
    path = confined_path(run, MARKS_NAME)
    if path is None or (path.exists() and not path.is_file()):
        problems.append(Problem(run / MARKS_NAME, "the marks sidecar is not a regular file"))
        return Marks()
    try:
        return read_marks(run)
    except MarksInvalid as error:
        problems.append(Problem(run, f"{error}; the run is indexed with no marks"))
        return Marks()


def _scores(run: FoundRun, problems: list[Problem]) -> tuple[LineScore, ...]:
    if run.result is None or run.collection is None:
        return ()
    scores, found = read_line_scores(run.collection, run.result)
    problems.extend(found)
    return scores


def _latest_iteration(run: FoundRun) -> Path | None:
    if not run.manifest.iterations:
        return None
    latest = max(run.manifest.iterations, key=lambda iteration: iteration.index)
    path = confined_path(run.path, latest.directory)
    return path if path is not None and path.is_dir() else None


def _lint(path: Path, problems: list[Problem]) -> _Lint:
    try:
        there = path.is_file()
    except OSError as error:
        problems.append(Problem(path, f"the lint sidecar cannot be read ({error})"))
        return _Lint()
    if not there:
        return _Lint()
    try:
        loaded: object = json.loads(path.read_text(encoding=ENCODING))
    except (OSError, ValueError) as error:
        problems.append(Problem(path, f"the lint sidecar is not readable JSON ({error})"))
        return _Lint()
    if not isinstance(loaded, dict):
        problems.append(Problem(path, "the lint sidecar is not a JSON object"))
        return _Lint()
    payload = cast(dict[str, object], loaded)
    checks = payload.get("checks")
    return _Lint(
        clean=_integer(payload.get("clean")),
        total=len(cast(dict[str, object], checks)) if isinstance(checks, dict) else None,
        findings=_integer(payload.get("findings")),
        raw_share=_number(_section(payload, "raw").get("share")),
        carve_share=_number(_section(payload, "carve").get("share")),
    )


def _plain_run(child: Path, found: _Survey) -> None:
    try:
        manifest, fingerprint = read_manifest_snapshot(child / MANIFEST_NAME)
    except ManifestInvalid as error:
        found.problems.append(Problem(child, f"{error}; the run is left out"))
        return
    found.runs.append(FoundRun(path=child.resolve(), manifest=manifest, fingerprint=fingerprint))


def _set(set_dir: Path, members: Sequence[Path], found: _Survey) -> None:
    collection = set_dir.resolve()
    results: list[SetResult] = []
    for member in members:
        try:
            result = read_result(member)
        except ResultUnreadable as error:
            found.problems.append(Problem(member, f"{error}; the result is left out"))
            continue
        if result is None:
            continue
        try:
            results.append(result)
            run_manifest = confined_path(member, result.run_path.name, MANIFEST_NAME)
            if run_manifest is None or not run_manifest.is_file():
                continue
            manifest, fingerprint = read_manifest_snapshot(run_manifest)
        except ManifestInvalid as error:
            found.problems.append(Problem(result.run_path, f"{error}; the run is left out"))
            continue
        except OSError as error:
            found.problems.append(
                Problem(member, f"cannot be read ({error}); the result is left out")
            )
            continue
        found.runs.append(
            FoundRun(
                path=result.run_path.resolve(),
                manifest=manifest,
                fingerprint=fingerprint,
                result=result,
                collection=collection,
            )
        )
    found.sets.append(FoundSet(path=collection, results=tuple(results)))


def _unreadable_results(members: Sequence[Path], found: _Survey) -> None:
    """Reports a directory one level down whose manifest is there but is not a readable result.

    Only reached when no member of the directory is a result, so a set whose every result
    manifest is broken is never dropped in silence.
    """
    for member in members:
        try:
            read_result(member)
        except ResultUnreadable as error:
            found.problems.append(Problem(member, f"{error}; the result is left out"))


def _children(directory: Path) -> Iterator[Path]:
    for entry in sorted(directory.iterdir(), key=lambda path: path.name):
        try:
            if not entry.is_symlink() and entry.is_dir():
                yield entry
        except OSError:
            continue


def _section(payload: dict[str, object], key: str) -> dict[str, object]:
    value = payload.get(key)
    return cast(dict[str, object], value) if isinstance(value, dict) else {}


def _integer(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)
