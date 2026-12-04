"""One write to the grid, and the file a run's writes are kept in.

An event is history: it is recorded when a blueprint places a block, before the finalizer runs,
and it is never rewritten (D4). The grid is the truth for what a cell holds; the log is the truth
for the order it got that way, which is what live mode and the show writer walk in a later phase.

The file is JSON Lines: one compact object per line, so a hundred thousand writes stream out
without holding a second copy in memory, and a person can `head` it and read what happened.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Final, cast

from baumeister.block import BlockState, MalformedState
from baumeister.errors import BaumeisterError

EVENT_KEYS: Final = ("x", "y", "z", "state", "label")

SEPARATORS: Final = (",", ":")
ENCODING: Final = "utf-8"


class MalformedEvent(BaumeisterError):
    """A line in an events file is not a placement event."""


@dataclass(frozen=True)
class PlacementEvent:
    """One write to the grid, recorded before the finalizer runs and never rewritten (D4)."""

    x: int
    y: int
    z: int
    state: BlockState
    label: str | None = None

    def as_dict(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "x": self.x,
            "y": self.y,
            "z": self.z,
            "state": str(self.state),
        }
        if self.label is not None:
            payload["label"] = self.label
        return payload


def write_events(path: Path, events: Iterable[PlacementEvent]) -> int:
    """One compact JSON object per line. Byte-deterministic for a given sequence.

    Returns the number of lines written.
    """
    written = 0
    with path.open("w", encoding=ENCODING, newline="\n") as handle:
        for event in events:
            handle.write(json.dumps(event.as_dict(), separators=SEPARATORS, ensure_ascii=False))
            handle.write("\n")
            written += 1
    return written


def read_events(path: Path) -> tuple[PlacementEvent, ...]:
    """The inverse of `write_events`.

    Strict, because these files are machine-written: a lenient reader would only hide the bug
    that produced a bad line. Raises MalformedEvent naming the file and the 1-based line number.
    Lines are split on `\n` alone, because the writer puts one JSON object per `\n` and a label
    may carry a Unicode line separator, which `str.splitlines` would treat as a line break.
    """
    raw = path.read_text(encoding=ENCODING)
    lines = raw.split("\n")
    if lines and not lines[-1]:
        lines.pop()
    return tuple(_event(line, path, number) for number, line in enumerate(lines, start=1))


def _event(line: str, path: Path, number: int) -> PlacementEvent:
    payload = _object(line, path, number)
    return PlacementEvent(
        x=_integer(payload, "x", path, number),
        y=_integer(payload, "y", path, number),
        z=_integer(payload, "z", path, number),
        state=_state(payload, path, number),
        label=_label(payload, path, number),
    )


def _object(line: str, path: Path, number: int) -> dict[str, object]:
    if not line.strip():
        raise MalformedEvent(_problem(path, number, "a blank line"))
    try:
        parsed = json.loads(line)
    except ValueError as error:
        raise MalformedEvent(_problem(path, number, f"text that is not JSON ({error})")) from error
    if not isinstance(parsed, dict):
        raise MalformedEvent(_problem(path, number, f"a {type(parsed).__name__}, not an object"))
    return cast(dict[str, object], parsed)


def _integer(payload: dict[str, object], key: str, path: Path, number: int) -> int:
    value = payload.get(key)
    if value is None:
        raise MalformedEvent(_problem(path, number, f"no {key}"))
    if not isinstance(value, int) or isinstance(value, bool):
        raise MalformedEvent(
            _problem(path, number, f"{key} {value!r}, which is not a whole number")
        )
    return value


def _state(payload: dict[str, object], path: Path, number: int) -> BlockState:
    value = payload.get("state")
    if not isinstance(value, str):
        raise MalformedEvent(_problem(path, number, f"state {value!r}, which is not a string"))
    try:
        return BlockState.parse(value)
    except MalformedState as error:
        raise MalformedEvent(_problem(path, number, f"state {value!r} ({error})")) from error


def _label(payload: dict[str, object], path: Path, number: int) -> str | None:
    value = payload.get("label")
    if value is None or isinstance(value, str):
        return value
    raise MalformedEvent(_problem(path, number, f"label {value!r}, which is not a string"))


def _problem(path: Path, number: int, found: str) -> str:
    return (
        f"{path}, line {number}: the events file carries {found}. "
        f"Every line is one JSON object with the keys {', '.join(EVENT_KEYS)}, "
        f"and label may be left out"
    )
