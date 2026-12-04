"""Studio: a window onto the run directories that already exist on this machine.

It generates nothing. Every `build` adds its runs root to a per-user list, `ui import` adds a
root that already holds runs or benchmark sets, and the index is rebuilt from those roots and
never trusted on its own (ADR-018, D2). The server keeps the owner's marks beside each run in
`marks.json` (D5) and comparisons in the Studio data directory (D8).
"""

from baumeister.studio.index import (
    INDEX_NAME,
    INDEX_SCHEMA,
    IndexUnwritable,
    RebuildReport,
    RootContents,
    RootKind,
    dump,
    index_path,
    rebuild,
    survey,
)
from baumeister.studio.marks import MARKS_NAME, Marks, MarksInvalid, read_marks, write_marks
from baumeister.studio.roots import (
    DATA_DIR_ENV,
    ROOTS_NAME,
    data_dir,
    read_roots,
    register_root,
    roots_path,
)
from baumeister.studio.sets import LineScore, Problem, ResultUnreadable, SetResult

__all__ = [
    "DATA_DIR_ENV",
    "INDEX_NAME",
    "INDEX_SCHEMA",
    "MARKS_NAME",
    "ROOTS_NAME",
    "IndexUnwritable",
    "LineScore",
    "Marks",
    "MarksInvalid",
    "Problem",
    "RebuildReport",
    "ResultUnreadable",
    "RootContents",
    "RootKind",
    "SetResult",
    "data_dir",
    "dump",
    "index_path",
    "read_marks",
    "read_roots",
    "rebuild",
    "register_root",
    "roots_path",
    "survey",
    "write_marks",
]
