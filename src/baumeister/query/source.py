"""A finished run, opened: where it is, and the build read back out of it.

The one module in the package that touches the disk. It reads `final.schem` through the Sponge v3
reader (D16), because the schematic is the finalized truth and replaying the events would be a
second copy of the pipeline.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from baumeister.grid import Cell, Grid
from baumeister.query.errors import RunUnreadable
from baumeister.run import SCHEMATIC_NAME, NoRun, RunDirectory, default_runs_root, latest_run
from baumeister.schematic import read_schematic


@dataclass(frozen=True)
class RunSource:
    """A finished run, opened: where it is, and the finalized build read back out of it.

    The grid's minimum corner is (0, 0, 0), because the Sponge reader keys blocks from the file's
    own minimum corner and that is the frame a view name is written in (D8). So build space and
    this grid's coordinates are the same numbers and nothing here converts between them. The
    blueprint's own frame is carried as one fact, `origin`, and the grid is still never converted.
    """

    path: Path
    grid: Grid
    origin: Cell
    """The blueprint coordinate of build-space (0, 0, 0): the schematic's Offset. Reported, never
    converted with; the grid is already build space."""


def read_run(run: Path | None = None, *, root: Path | None = None) -> RunSource:
    """The run to answer questions about: the one named, or the newest under `root` (D16).

    `root` defaults to `default_runs_root()`. Reads `final.schem` through the Sponge v3 reader
    and rebuilds the grid from `Schematic.blocks`, the file's own frame, never from `placed()`,
    which would apply the paste offset and put the build back into a world frame. Raises
    RunUnreadable when there is no run to read or no schematic in it.
    """
    directory = _directory(run, root)
    schematic_path = directory.schematic_path
    if not schematic_path.is_file():
        raise RunUnreadable(
            f"{directory.path} holds no {SCHEMATIC_NAME}, so there is no build to read; "
            f"a run is only queryable once it has been delivered"
        )
    schematic = read_schematic(schematic_path)
    grid = Grid()
    for cell, state in schematic.blocks.items():
        grid.set_block(cell.x, cell.y, cell.z, state)
    return RunSource(path=directory.path, grid=grid, origin=schematic.offset)


def _directory(run: Path | None, root: Path | None) -> RunDirectory:
    if run is not None:
        if not run.is_dir():
            raise RunUnreadable(f"{run} is not a run directory")
        return RunDirectory(path=run)
    try:
        return latest_run(root if root is not None else default_runs_root())
    except NoRun as missing:
        raise RunUnreadable(str(missing)) from missing
