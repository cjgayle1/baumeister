"""`marks.json`: the owner's marks on one run, kept beside the run and not in the index (D5).

Studio reads marks from the sidecar so they survive a rebuild of the index and remain available
to P6. A run with no file has no marks. The reader is strict on the schema number and on the
three keys it knows and ignores any other key, the posture `read_manifest` takes.
"""

from __future__ import annotations

import json
import os
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from stat import S_ISREG
from typing import Final, cast
from uuid import uuid4

from baumeister.errors import BaumeisterError

MARKS_NAME: Final = "marks.json"
MARKS_SCHEMA: Final = 1

ENCODING: Final = "utf-8"
INDENT: Final = 2
FILE_MODE: Final = 0o644


class MarksInvalid(BaumeisterError):
    """A marks.json is unreadable, not schema 1, or carries a known key of the wrong type."""


@dataclass(frozen=True)
class Marks:
    favorite: bool = False
    tags: tuple[str, ...] = ()
    note: str = ""

    def as_dict(self) -> dict[str, object]:
        return {
            "schema": MARKS_SCHEMA,
            "favorite": self.favorite,
            "tags": list(self.tags),
            "note": self.note,
        }


def marks_path(run: Path) -> Path:
    return run / MARKS_NAME


def read_marks(run: Path, *, dir_fd: int | None = None) -> Marks:
    """The marks on `run`, or no marks when it has no sidecar. Raises MarksInvalid naming the
    file when the sidecar is there and cannot be read as schema 1."""
    path = marks_path(run)
    target = path if dir_fd is None else Path(MARKS_NAME)

    def opener(name: str, flags: int) -> int:
        return os.open(name, flags | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dir_fd)

    try:
        with open(target, encoding=ENCODING, opener=opener) as stream:
            if not S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise MarksInvalid(f"the marks file {path} is not a regular file")
            raw = stream.read()
    except FileNotFoundError:
        return Marks()
    except OSError as error:
        raise MarksInvalid(f"the marks file {path} cannot be read ({error})") from error
    except UnicodeDecodeError as error:
        raise MarksInvalid(f"the marks file {path} is not UTF-8 text ({error})") from error
    try:
        parsed: object = json.loads(raw)
    except ValueError as error:
        raise MarksInvalid(f"the marks file {path} is not readable JSON ({error})") from error
    if not isinstance(parsed, dict):
        raise MarksInvalid(f"the marks file {path} holds a {type(parsed).__name__}, not an object")
    payload = cast(dict[str, object], parsed)
    schema = payload.get("schema")
    if isinstance(schema, bool) or not isinstance(schema, int) or schema != MARKS_SCHEMA:
        raise MarksInvalid(
            f"the marks file {path} carries schema {schema!r}, but this build of baumeister "
            f"reads schema {MARKS_SCHEMA}"
        )
    favorite = payload.get("favorite", False)
    if not isinstance(favorite, bool):
        raise MarksInvalid(_problem(path, "favorite", favorite, "true or false"))
    tags: object = payload.get("tags", [])
    if not isinstance(tags, list) or not all(
        isinstance(tag, str) for tag in cast(list[object], tags)
    ):
        raise MarksInvalid(_problem(path, "tags", cast(object, tags), "a list of strings"))
    note = payload.get("note", "")
    if not isinstance(note, str):
        raise MarksInvalid(_problem(path, "note", note, "a string"))
    return Marks(favorite=favorite, tags=tuple(cast(list[str], tags)), note=note)


def write_marks(run: Path, marks: Marks, *, dir_fd: int | None = None) -> Path:
    """Writes the sidecar whole, through a temporary file moved into place, so a reader never
    sees half of one. Tags are trimmed, empty ones dropped and the first of any repeat kept."""
    path = marks_path(run)
    target = path if dir_fd is None else Path(MARKS_NAME)
    cleaned = Marks(favorite=marks.favorite, tags=clean_tags(marks.tags), note=marks.note)
    text = json.dumps(cleaned.as_dict(), indent=INDENT, ensure_ascii=False) + "\n"
    temporary = target.with_name(f".{MARKS_NAME}.{uuid4().hex}")
    handle = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=dir_fd)
    try:
        with os.fdopen(handle, "w", encoding=ENCODING) as stream:
            stream.write(text)
            os.fchmod(stream.fileno(), FILE_MODE)
        os.replace(temporary, target, src_dir_fd=dir_fd, dst_dir_fd=dir_fd)
    except BaseException:
        with suppress(FileNotFoundError):
            os.unlink(temporary, dir_fd=dir_fd)
        raise
    return path


def clean_tags(tags: tuple[str, ...] | list[str]) -> tuple[str, ...]:
    seen: dict[str, None] = {}
    for tag in tags:
        trimmed = tag.strip()
        if trimmed:
            seen.setdefault(trimmed, None)
    return tuple(seen)


def _problem(path: Path, key: str, found: object, wanted: str) -> str:
    return f"the marks file {path} carries {key} {found!r}, where {wanted} belongs"
