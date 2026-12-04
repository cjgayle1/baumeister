import json
import sqlite3
from base64 import urlsafe_b64decode, urlsafe_b64encode
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from stat import S_ISREG
from urllib.parse import quote

from baumeister.lint import LINT_NAME
from baumeister.run import (
    BLUEPRINT_NAME,
    MANIFEST_NAME,
    RENDERS_NAME,
    SCHEMATIC_NAME,
    Iteration,
    Manifest,
    ManifestInvalid,
    read_manifest,
    read_manifest_snapshot,
    read_manifest_source,
)
from baumeister.studio.marks import MARKS_NAME, Marks, MarksInvalid, clean_tags, read_marks
from baumeister.studio.paths import confined_path
from baumeister.views import ISO_AZIMUTHS, CameraKind, FlatView, UnknownView, parse_view

FILTERS = {
    "collection": "runs.collection",
    "set": "collections.name",
    "arm": "runs.arm",
    "prompt_id": "runs.prompt_id",
    "style": "runs.style",
    "drop": "runs.drop_name",
    "harness": "runs.harness",
}
RUNS = """
SELECT runs.*, collections.name AS "set"
FROM runs LEFT JOIN collections ON collections.path = runs.collection
"""
ITERATION_FILES = (BLUEPRINT_NAME, LINT_NAME)
REMIX_COMMAND = (
    "Use the Baumeister skill to remix the run at {path}. Apply this change: <your change>"
)


@dataclass(frozen=True)
class RunSnapshot:
    manifest: Manifest
    manifest_fingerprint: str
    fingerprint: str


@contextmanager
def connect(index: Path) -> Generator[sqlite3.Connection]:
    db = sqlite3.connect(f"{index.as_uri()}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
        yield db
    finally:
        db.close()


def collections(db: sqlite3.Connection) -> list[dict[str, object]]:
    rows = db.execute(
        """
        SELECT collections.*, count(runs.path) AS run_count
        FROM collections LEFT JOIN runs ON runs.collection = collections.path
        GROUP BY collections.path ORDER BY collections.name, collections.path
        """
    )
    return [dict(row) for row in rows]


def gallery(db: sqlite3.Connection, filters: dict[str, str]) -> list[dict[str, object]]:
    columns = [(FILTERS[key], value) for key, value in filters.items() if key in FILTERS]
    where = " AND ".join(f"{column} = ?" for column, _ in columns)
    query = RUNS + (f"WHERE {where}" if where else "") + " ORDER BY created_at DESC, runs.path"
    runs: list[dict[str, object]] = []
    for row in db.execute(query, [value for _, value in columns]):
        path = run_path(row)
        if path is None:
            continue
        marks = _marks(path)
        if "favorite" in filters and marks.favorite != (filters["favorite"] == "true"):
            continue
        if "tag" in filters and filters["tag"] not in marks.tags:
            continue
        snapshot = run_snapshot(path)
        if snapshot is not None:
            runs.append(
                _summary(row, path, marks, _latest(path, snapshot.manifest), snapshot.fingerprint)
            )
    return runs


def run_id(path: str) -> str:
    return urlsafe_b64encode(path.encode()).decode("ascii").rstrip("=")


def find_run(db: sqlite3.Connection, token: str) -> sqlite3.Row | None:
    try:
        path = urlsafe_b64decode(token + "=" * (-len(token) % 4)).decode()
    except ValueError:
        return None
    if run_id(path) != token:
        return None
    return db.execute(RUNS + "WHERE runs.path = ?", (path,)).fetchone()


def run_path(row: sqlite3.Row) -> Path | None:
    root = Path(row["root"])
    path = Path(row["path"])
    if path == root or not path.is_relative_to(root):
        return None
    manifest = _file(root, *path.relative_to(root).parts, MANIFEST_NAME)
    return manifest.parent if manifest is not None else None


def run_snapshot(run: Path) -> RunSnapshot | None:
    try:
        path = _file(run, MANIFEST_NAME)
        if path is not None:
            manifest, raw = read_manifest_source(path)
            digest = sha256(raw)
            manifest_fingerprint = digest.hexdigest()
            renders = _render_metadata(run, manifest.iterations)
            digest.update(b"\x00")
            digest.update(json.dumps(renders, separators=(",", ":")).encode())
            return RunSnapshot(manifest, manifest_fingerprint, digest.hexdigest())
    except (ManifestInvalid, OSError):
        pass
    return None


def _render_metadata(run: Path, iterations: tuple[Iteration, ...]) -> list[tuple[str, int, int]]:
    renders: list[tuple[str, int, int]] = []
    for directory in {iteration.directory for iteration in iterations}:
        folder = confined_path(run, directory, RENDERS_NAME)
        if folder is None:
            continue
        for name in _render_names(folder):
            file = folder / name
            try:
                stat = file.stat(follow_symlinks=False)
            except (FileNotFoundError, NotADirectoryError):
                continue
            if S_ISREG(stat.st_mode):
                renders.append((file.relative_to(run).as_posix(), stat.st_size, stat.st_mtime_ns))
    return sorted(renders)


def _manifest_snapshot(run: Path) -> tuple[Manifest, str] | None:
    try:
        manifest = _file(run, MANIFEST_NAME)
        if manifest is not None:
            return read_manifest_snapshot(manifest)
    except (ManifestInvalid, OSError):
        pass
    return None


def identity(row: sqlite3.Row, fingerprint: str) -> dict[str, object]:
    return {
        **{key: row[key] for key in ("path", "set", "arm", "prompt_id")},
        "fingerprint": fingerprint,
    }


def detail(db: sqlite3.Connection, row: sqlite3.Row, path: Path) -> dict[str, object] | None:
    snapshot = run_snapshot(path)
    if snapshot is None:
        return None
    manifest, fingerprint = snapshot.manifest, snapshot.fingerprint
    iterations = sorted(manifest.iterations, key=lambda iteration: iteration.index)
    latest = _latest(path, manifest)
    can_remix = _has_saved_blueprint(path, latest)
    token = run_id(str(path))
    return {
        **_summary(row, path, _marks(path), latest, fingerprint),
        "drop_name": manifest.drop,
        "seed_text": str(manifest.seed),
        "parent": manifest.parent,
        "parent_run": _parent_run(db, str(path), manifest),
        "children": _children(db, str(path), snapshot.manifest_fingerprint),
        "remix_command": (
            REMIX_COMMAND.format(path=json.dumps(str(path), ensure_ascii=False))
            if can_remix
            else None
        ),
        "remix_unavailable": None
        if can_remix
        else "No readable blueprint in the latest iteration.",
        "iteration_count": len(iterations),
        "iterations": [_iteration(path, token, fingerprint, iteration) for iteration in iterations],
        "schematic": _file_url(path, token, fingerprint, SCHEMATIC_NAME),
        "judge_scores": [
            dict(score)
            for score in db.execute(
                "SELECT label, line, score, reason FROM judge_scores "
                "WHERE run = ? ORDER BY label, position",
                (row["path"],),
            )
        ],
    }


def _latest(run: Path, manifest: Manifest) -> str | None:
    iteration = max(manifest.iterations, key=lambda iteration: iteration.index, default=None)
    if iteration is not None:
        path = confined_path(run, iteration.directory)
        if path is not None and path.is_dir():
            return iteration.directory
    return None


def _parent_run(
    db: sqlite3.Connection, child_path: str, manifest: Manifest
) -> dict[str, object] | None:
    if manifest.parent is None:
        return None
    found = _resolve_parent(db, manifest.parent, manifest.parent_fingerprint)
    if found is None:
        if manifest.parent == child_path:
            return None
        return {"id": run_id(manifest.parent), "prompt": manifest.parent_prompt, "exists": False}

    visited: set[str] = set()
    ancestor = found
    while ancestor is not None:
        path, parent = ancestor
        if path == child_path:
            return None
        if path in visited or parent.parent is None:
            break
        visited.add(path)
        ancestor = _resolve_parent(db, parent.parent, parent.parent_fingerprint)

    path, parent = found
    return {"id": run_id(path), "prompt": parent.prompt, "exists": True}


def _resolve_parent(
    db: sqlite3.Connection, path: str, fingerprint: str | None
) -> tuple[str, Manifest] | None:
    original = db.execute("SELECT path, root FROM runs WHERE path = ?", (path,)).fetchone()
    if original is not None and (original_path := run_path(original)) is not None:
        snapshot = _manifest_snapshot(original_path)
        if snapshot is not None and (fingerprint is None or snapshot[1] == fingerprint):
            return path, snapshot[0]
    if fingerprint is None:
        return None
    match = None
    for row in db.execute(
        "SELECT path, root FROM runs WHERE fingerprint = ? AND path != ?", (fingerprint, path)
    ):
        location = run_path(row)
        snapshot = _manifest_snapshot(location) if location is not None else None
        if snapshot is not None and snapshot[1] == fingerprint:
            if match is not None:
                return None
            match = (row["path"], snapshot[0])
    return match


def _children(db: sqlite3.Connection, path: str, fingerprint: str) -> list[dict[str, str]]:
    children: list[dict[str, str]] = []
    token = run_id(path)
    for row in db.execute(
        "SELECT path, root FROM runs WHERE path != ? AND (parent = ? OR parent_fingerprint = ?) "
        "ORDER BY created_at DESC, path",
        (path, path, fingerprint),
    ):
        location = run_path(row)
        snapshot = _manifest_snapshot(location) if location is not None else None
        if snapshot is None:
            continue
        child = snapshot[0]
        parent = _parent_run(db, row["path"], child)
        if parent is not None and parent["exists"] and parent["id"] == token:
            children.append({"id": run_id(row["path"]), "prompt": child.prompt})
    return children


def _has_saved_blueprint(run: Path, latest: str | None) -> bool:
    if latest is None:
        return False
    try:
        blueprint = _file(run, latest, BLUEPRINT_NAME)
        if blueprint is not None:
            with blueprint.open("rb") as source:
                source.read(1)
            return True
    except OSError:
        pass
    return False


def artifact(run: Path, parts: list[str]) -> Path | None:
    if parts == [SCHEMATIC_NAME]:
        return _file(run, *parts)
    iteration_file = len(parts) == 2 and parts[1] in ITERATION_FILES
    render_file = len(parts) == 3 and parts[1] == RENDERS_NAME and parts[2].endswith(".png")
    if (iteration_file or render_file) and any(
        row.directory == parts[0] for row in _iterations(run)
    ):
        target = _file(run, *parts)
        if target is not None and (not render_file or target.name in _render_names(target.parent)):
            return target
    return None


def _marks(path: Path) -> Marks:
    if _file(path, MARKS_NAME) is not None:
        try:
            marks = read_marks(path)
            return Marks(marks.favorite, clean_tags(marks.tags), marks.note)
        except MarksInvalid:
            pass
    return Marks()


def _summary(
    row: sqlite3.Row, path: Path, marks: Marks, latest: str | None, fingerprint: str
) -> dict[str, object]:
    token = run_id(str(path))
    rotations, cover = _gallery_images(path, token, fingerprint, latest)
    indexed = dict(row)
    del indexed["parent_fingerprint"]
    return {
        **indexed,
        "id": token,
        "fingerprint": fingerprint,
        "latest_iteration": latest,
        "favorite": marks.favorite,
        "tags": list(marks.tags),
        "note": marks.note,
        "has_schematic": _file(path, SCHEMATIC_NAME) is not None,
        "preview": rotations.get(ISO_AZIMUTHS[0]),
        "rotations": list(rotations.values()),
        "cover": cover,
    }


def _gallery_images(
    run: Path, token: str, fingerprint: str, latest: str | None
) -> tuple[dict[int, str], str | None]:
    if latest is None:
        return {}, None
    folder = confined_path(run, latest, RENDERS_NAME)
    if folder is None:
        return {}, None
    available = _render_names(folder)
    rotations: dict[int, str] = {}
    for angle in ISO_AZIMUTHS:
        name = f"iso_{angle:03}.png"
        if name in available and (
            url := _file_url(run, token, fingerprint, latest, RENDERS_NAME, name)
        ):
            rotations[angle] = url
    if rotations:
        return rotations, next(iter(rotations.values()))
    return rotations, _cover_url(run, token, fingerprint, latest, available)


def _cover_url(
    run: Path, token: str, fingerprint: str, directory: str, names: set[str]
) -> str | None:
    for name in sorted(names, key=_view_order):
        if url := _file_url(run, token, fingerprint, directory, RENDERS_NAME, name):
            return url
    return None


def _view_order(filename: str) -> tuple[int, str, int, str]:
    try:
        view = parse_view(Path(filename).stem)
    except UnknownView:
        return 6, filename, 0, ""
    if isinstance(view, FlatView):
        return 5, "y" if view.y is not None else "", view.y or 0, view.side or ""
    if view.clip is not None:
        return (
            3 if view.clip.side is None else 4,
            view.clip.axis,
            view.clip.coordinate,
            (view.clip.side or ""),
        )
    if view.camera.kind == CameraKind.ISO:
        angle = view.camera.azimuth
        return (0 if angle in ISO_AZIMUTHS else 1), "", angle, ""
    return 2, "", 0, ""


def _render_names(folder: Path) -> set[str]:
    try:
        return {entry.name for entry in folder.iterdir() if entry.name.endswith(".png")}
    except (FileNotFoundError, NotADirectoryError, PermissionError):
        return set()


def _iterations(run: Path) -> tuple[Iteration, ...]:
    manifest = _file(run, MANIFEST_NAME)
    if manifest is not None:
        try:
            return tuple(sorted(read_manifest(manifest).iterations, key=lambda row: row.index))
        except ManifestInvalid:
            pass
    return ()


def _iteration(run: Path, token: str, fingerprint: str, row: Iteration) -> dict[str, object]:
    renders: list[dict[str, str]] = []
    folder = confined_path(run, row.directory, RENDERS_NAME)
    if folder is not None:
        for name in sorted(_render_names(folder)):
            url = _file_url(run, token, fingerprint, row.directory, RENDERS_NAME, name)
            if url is not None:
                renders.append({"name": name, "url": url})
    return {
        **row.as_dict(),
        "renders": renders,
        "cover": min(renders, key=lambda render: _view_order(render["name"]))["url"]
        if renders
        else None,
        "blueprint": _file_url(run, token, fingerprint, row.directory, BLUEPRINT_NAME),
        "lint": _file_url(run, token, fingerprint, row.directory, LINT_NAME),
    }


def _file_url(run: Path, token: str, fingerprint: str, *parts: str) -> str | None:
    if _file(run, *parts) is None:
        return None
    tail = "/".join(quote(part, safe="") for part in parts)
    return f"/api/runs/{token}/files/{tail}?v={fingerprint}"


def _file(root: Path, *parts: str) -> Path | None:
    target = confined_path(root, *parts)
    return target if target is not None and target.is_file() else None
