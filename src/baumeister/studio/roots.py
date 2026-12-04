"""Where Studio keeps its own files, and the list of runs roots it indexes.

The data directory follows the rule `cache_root` follows for the asset cache: an override
variable, else the XDG base, else the home default. The list is `roots.txt`, one absolute path
per line, appended to rather than rewritten, so two builds registering at the same moment can at
worst write one line twice, which the reader drops, and never lose one (D2). The list is read
and written so that bytes that are not UTF-8 keep their value: a stray line from another tool
never makes the whole list unreadable.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Final

DATA_DIR_ENV: Final = "BAUMEISTER_DATA_DIR"
XDG_DATA_ENV: Final = "XDG_DATA_HOME"
DATA_DIR_NAME: Final = "baumeister"
ROOTS_NAME: Final = "roots.txt"

ENCODING: Final = "utf-8"
BYTES_ERROR: Final = "surrogateescape"


def data_dir() -> Path:
    """`BAUMEISTER_DATA_DIR`, else `$XDG_DATA_HOME/baumeister`, else `~/.local/share/baumeister`."""
    override = os.environ.get(DATA_DIR_ENV)
    if override:
        return Path(override).expanduser()
    xdg = os.environ.get(XDG_DATA_ENV)
    base = Path(xdg).expanduser() if xdg else Path.home() / ".local" / "share"
    return base / DATA_DIR_NAME


def roots_path() -> Path:
    return data_dir() / ROOTS_NAME


def read_roots(
    path: Path | None = None, *, on_error: Callable[[Path, Exception], None] | None = None
) -> tuple[Path, ...]:
    """Every listed root, resolved, in order of first appearance, blanks and repeats dropped.

    An absent list is empty. Entries that cannot be resolved are skipped and passed to
    `on_error` when supplied.
    """
    target = path or roots_path()
    try:
        text = target.read_text(encoding=ENCODING, errors=BYTES_ERROR)
    except FileNotFoundError:
        return ()
    return resolve_roots(
        (Path(entry) for line in text.splitlines() if (entry := line.strip())), on_error=on_error
    )


def resolve_roots(
    roots: Iterable[Path], *, on_error: Callable[[Path, Exception], None] | None = None
) -> tuple[Path, ...]:
    seen: dict[Path, None] = {}
    for root in dict.fromkeys(roots):
        try:
            seen[resolve_root(root)] = None
        except (OSError, RuntimeError, ValueError) as error:
            if on_error is not None:
                on_error(root, error)
    return tuple(seen)


def resolve_root(root: Path) -> Path:
    expanded = root.expanduser()
    try:
        return expanded.resolve(strict=True)
    except (FileNotFoundError, NotADirectoryError):
        return expanded.resolve()


def register_root(root: Path, path: Path | None = None) -> bool:
    """Adds `root` to the list and says whether it did.

    A root already listed leaves the file untouched, bytes and mtime, because every build calls
    this and nearly every build goes into a root that is listed already. A line is read as
    written, so a root whose name ends in a space still matches its own line.
    """
    target = path or roots_path()
    resolved = root.expanduser().resolve()
    try:
        text = target.read_text(encoding=ENCODING, errors=BYTES_ERROR)
    except FileNotFoundError:
        text = ""
    if any(line == str(resolved) or line.strip() == str(resolved) for line in text.splitlines()):
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    prefix = ""
    if target.is_file():
        existing = target.read_bytes()
        if existing and not existing.endswith(b"\n"):
            prefix = "\n"
    with target.open("a", encoding=ENCODING, errors=BYTES_ERROR) as handle:
        handle.write(f"{prefix}{resolved}\n")
    return True
