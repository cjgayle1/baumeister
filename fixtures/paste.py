"""The paste session: the one stateful object over the server console (ADR-022).

WorldEdit's console actor is shared by every RCON connection, and its state (world override,
placement mode, side effects, clipboard, positions) decides whether a command means what a test
thinks it means. So exactly one object owns it, sets that state explicitly in `open`, and offers
the two lanes as verbs in the relative frame the schematic reader speaks:

- `paste` is T1: our file through WorldEdit and back, which proves the writer.
- `paste_schematic` is T1 for a file already on disk, such as a run's `final.schem`.
- `place` is T2: each cell through vanilla `/setblock` with the finalizer-owned properties left
  out, so the game computes them, and back, which is what can prove the finalizer wrong.
- `settle` is T2 plus a neighbour update, which is what can prove the support rule wrong.
"""

import shutil
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Final, Protocol

from baumeister.block import BlockState
from baumeister.grid import Cell, Grid
from baumeister.registry import Registry, ShapeFamily, owned_properties
from baumeister.schematic import (
    MalformedSchematic,
    Schematic,
    Size,
    read_schematic,
    write_schematic,
)
from fixtures.rcon import FixtureError


class Console(Protocol):
    def command(self, text: str) -> str: ...


WORLD: Final = "world_minecraft:overworld"
GROUND_Y: Final = -60
LOAD_TIMEOUT: Final = 30.0
SAVE_TIMEOUT: Final = 30.0
POLL_INTERVAL: Final = 0.1

HANDSHAKE: Final[tuple[tuple[str, tuple[str, ...]], ...]] = (
    (f"//world {WORLD}", ("Set the world override",)),
    ("//placement pos1", ("Now placing at pos #1",)),
    (
        "//perf neighbors off",
        ('Side effect "Neighbors" set to Off', 'Side effect "Neighbors" is already Off'),
    ),
    (
        "//perf update off",
        ('Side effect "Update" set to Off', 'Side effect "Update" is already Off'),
    ),
)

CLIPBOARD_LOADED: Final = "Size:"
FORCELOADED: Final = ("Marked", "No chunks were marked")
SETBLOCK_DONE: Final = "Changed the block"
NUDGE: Final = "glass"
"""What a nudge cell is filled with before it is set back to what the grid says is there.

A block no probe places, so both halves of the nudge are always a real change: `/setblock` fails
when the state it is given is the one already there, and a nudge that failed would be a nudge
that never happened."""

CLEARED: Final = "air"
POSITION_UNCHANGED: Final = "Position already set"
SUFFIX: Final = ".schem"
BACK: Final = "-back"
UPPER: Final = "upper"


class PasteFailed(FixtureError):
    """The server answered a command with something other than success. Names the command,
    the answer, and what was expected."""


def placement_state(state: BlockState, registry: Registry) -> BlockState:
    """The state T2 hands `/setblock`: `state` without the properties its family's finalizer
    owns, so the game computes them from the neighbours (DV1). Every other property is kept,
    including ones the blueprint set to their default.

    Doors are the exception (step 7, DV1 and DV2). The game computes a hinge only for a player
    placing the door, never for `/setblock`: probed on 26.2, a bare lower half with stone on its
    hinge-deciding side came back `hinge=left`. So a lower half keeps every property, hinge
    included, and T2 proves what the game can compute: an upper half is sent as
    `<name>[half=upper]` alone, and the game copies facing, hinge, open and powered from the
    lower half below it."""
    family = registry.family(state.name)
    if family is ShapeFamily.DOOR:
        if state.get("half") == UPPER:
            return BlockState(name=state.name, properties=(("half", UPPER),))
        return state
    owned = owned_properties(family)
    kept = tuple((key, value) for key, value in state.properties if key not in owned)
    return BlockState(name=state.name, properties=kept)


class PasteSession:
    def __init__(
        self, console: Console, schematics: Path, registry: Registry, logs: Callable[[], str]
    ) -> None:
        self._console = console
        self._schematics = schematics
        self._registry = registry
        self._logs = logs

    def open(self) -> None:
        """Sends HANDSHAKE in order and raises PasteFailed at the first answer that contains none
        of its expected texts. Must run before any other verb and after every server start: the
        world override does not survive a restart (P8), and without the two side effects off a
        paste repairs connection states and T1 stops testing the writer (DV2). The side effects
        do survive between sessions on a running server, which WorldEdit reports as already
        Off."""
        for command, expected in HANDSHAKE:
            self._expect(command, *expected)

    def paste(self, grid: Grid, corner: Cell, name: str) -> Schematic:
        """T1 for our own writer: writes `grid` to `<name>.schem` in `schematics` with
        write_schematic, then pastes that file as `paste_schematic` does."""
        _extent(grid)
        self._schematics.mkdir(parents=True, exist_ok=True)
        path = self._schematics / f"{name}{SUFFIX}"
        write_schematic(path, grid)
        return self._paste_file(path, corner, name)

    def paste_schematic(self, source: Path, corner: Cell, name: str) -> Schematic:
        """T1 for a file somebody else wrote. Copies `source` byte for byte to `<name>.schem` in
        `schematics` and pastes it: prepares the area, `/clearclipboard`, `//schem load`, polls
        `//size -c` until the clipboard is loaded, sets pos1 to `corner - offset` (so the file's
        minimum corner lands on `corner`), `//paste`, then `readback`. Raises PasteFailed when
        `source` already is that destination."""
        self._schematics.mkdir(parents=True, exist_ok=True)
        path = self._schematics / f"{name}{SUFFIX}"
        if source.resolve() == path.resolve():
            raise PasteFailed(
                f"{source} is the file paste_schematic would copy it to; paste it under "
                f"another name"
            )
        shutil.copyfile(source, path)
        return self._paste_file(path, corner, name)

    def place(self, grid: Grid, corner: Cell, name: str) -> Schematic:
        """T2. Prepares the area, then `setblock x y z <placement_state>` for each cell in
        `grid.blocks()` order translated so the minimum corner is `corner`; every answer must
        start with "Changed the block". Then `readback`."""
        size, minimum = _extent(grid)
        self._prepare(corner, size)
        self._setblocks(grid, corner, minimum)
        return self.readback(corner, size, name)

    def settle(self, grid: Grid, corner: Cell, name: str, nudges: frozenset[Cell]) -> Schematic:
        """T2 plus a neighbour update: every cell through `/setblock` as `place` does, then each
        cell of `nudges` filled with NUDGE and set straight back to what `grid` says is there, so
        the cells around it are asked again whether they can survive, then `readback`. `nudges`
        are in the grid's own frame and the grid is left saying what it said.

        The nudge is what gives a support probe teeth. `/setblock` notifies a cell's neighbours
        and never the cell itself, so a block the game would refuse to keep survives until
        something beside it changes, and a probe without a nudge would report that the game keeps
        everything. Nudge the cell the block is held by, not one off to the side: a lantern is
        asked whether it can survive when the cell it hangs on changes and not when its
        neighbour does.
        """
        size, minimum = _extent(grid)
        self._prepare(corner, size)
        self._setblocks(grid, corner, minimum)
        for cell in sorted(nudges, key=lambda one: (one.y, one.z, one.x)):
            at = _translated(cell, corner, minimum)
            self._setblock(at, NUDGE)
            self._setblock(at, self._written(grid, cell))
        return self.readback(corner, size, name)

    def readback(self, corner: Cell, size: Size, name: str) -> Schematic:
        """pos1 `corner`, pos2 `corner + size - 1`, `//copy`, delete `<name>-back.schem` if
        present, `//schem save <name>-back.schem -f`, poll until the file exists, its size is the
        same across two polls, and read_schematic succeeds; returns that Schematic."""
        far = Cell(
            corner.x + size.width - 1, corner.y + size.height - 1, corner.z + size.length - 1
        )
        self._position(1, corner)
        self._position(2, far)
        self._expect("//copy", "blocks affected")
        self._schematics.mkdir(parents=True, exist_ok=True)
        filename = f"{name}{BACK}{SUFFIX}"
        path = self._schematics / filename
        path.unlink(missing_ok=True)
        self._console.command(f"//schem save {filename} -f")
        return self._wait_for_save(path)

    def _setblocks(self, grid: Grid, corner: Cell, minimum: Cell) -> None:
        for cell, state in grid.blocks():
            self._setblock(
                _translated(cell, corner, minimum), str(placement_state(state, self._registry))
            )

    def _written(self, grid: Grid, cell: Cell) -> str:
        """What the grid says stands in one of its own cells, as `/setblock` takes it."""
        if cell not in grid:
            return CLEARED
        return str(placement_state(grid.get_block(*cell), self._registry))

    def _setblock(self, at: Cell, state: str) -> None:
        command = f"setblock {at.x} {at.y} {at.z} {state}"
        answer = self._console.command(command)
        if not answer.startswith(SETBLOCK_DONE):
            raise self._failed(command, answer, f"an answer starting {SETBLOCK_DONE!r}")

    def _paste_file(self, path: Path, corner: Cell, name: str) -> Schematic:
        written = read_schematic(path)
        self._prepare(corner, written.size)
        self._expect("/clearclipboard", "Clipboard cleared")
        self._console.command(f"//schem load {path.name}")
        self._wait_for_clipboard(path.name)
        offset = written.offset
        self._position(1, Cell(corner.x - offset.x, corner.y - offset.y, corner.z - offset.z))
        self._expect("//paste", "has been pasted")
        return self.readback(corner, written.size, name)

    def _prepare(self, corner: Cell, size: Size) -> None:
        """`forceload add` and then `//set air` over the box grown by one cell on x and z and one
        cell up, never below `corner.y`, so no leftover can survive in the box or sit beside it
        (D-P7)."""
        low = Cell(corner.x - 1, corner.y, corner.z - 1)
        high = Cell(corner.x + size.width, corner.y + size.height, corner.z + size.length)
        command = f"forceload add {low.x} {low.z} {high.x} {high.z}"
        answer = self._console.command(command)
        if not answer.startswith(FORCELOADED):
            raise self._failed(command, answer, f"an answer starting with one of {FORCELOADED}")
        self._position(1, low)
        self._position(2, high)
        self._expect("//set air", "Operation completed")

    def _position(self, which: int, cell: Cell) -> None:
        """`//pos1` or `//pos2`. WorldEdit answers differently when the position is unchanged."""
        ordinal = "First" if which == 1 else "Second"
        self._expect(
            f"//pos{which} {cell.x},{cell.y},{cell.z}",
            f"{ordinal} position set",
            POSITION_UNCHANGED,
        )

    def _expect(self, command: str, *expected: str) -> None:
        answer = self._console.command(command)
        if not any(text in answer for text in expected):
            raise self._failed(command, answer, " or ".join(repr(text) for text in expected))

    def _wait_for_clipboard(self, filename: str) -> None:
        deadline = time.monotonic() + LOAD_TIMEOUT
        while True:
            answer = self._console.command("//size -c")
            if CLIPBOARD_LOADED in answer:
                return
            if time.monotonic() >= deadline:
                raise PasteFailed(
                    f"WorldEdit had not loaded {filename} after {LOAD_TIMEOUT:.0f} s: "
                    f"//size -c still answers {answer!r}. WorldEdit reports load failures only "
                    f"in the server log:\n{self._logs()}"
                )
            time.sleep(POLL_INTERVAL)

    def _wait_for_save(self, path: Path) -> Schematic:
        deadline = time.monotonic() + SAVE_TIMEOUT
        last_size: int | None = None
        problem = "the file never appeared"
        while True:
            if path.is_file():
                current = path.stat().st_size
                if current == last_size:
                    try:
                        return read_schematic(path)
                    except MalformedSchematic as error:
                        problem = f"the file does not read yet ({error})"
                else:
                    problem = "its size was still changing"
                last_size = current
            if time.monotonic() >= deadline:
                raise PasteFailed(
                    f"WorldEdit had not saved {path.name} after {SAVE_TIMEOUT:.0f} s: {problem}. "
                    f"WorldEdit reports save failures only in the server log:\n{self._logs()}"
                )
            time.sleep(POLL_INTERVAL)

    def _failed(self, command: str, answer: str, expected: str) -> PasteFailed:
        return PasteFailed(f"the server answered {command!r} with {answer!r}; expected {expected}")


def with_finalized_doors(placed: Grid, finalized: Grid, registry: Registry) -> Grid:
    """A new grid holding `placed`'s cells, with every door cell's state taken from `finalized`
    (DV1: the game computes a hinge only for a player, so T2 sends the finalizer's door). Raises
    PasteFailed when `finalized` has no state at a door cell of `placed`."""
    swapped = Grid()
    for cell, state in placed.blocks():
        if registry.family(state.name) is ShapeFamily.DOOR:
            if cell not in finalized:
                raise PasteFailed(
                    f"the finalized grid has nothing at {tuple(cell)}, where {state} was placed; "
                    f"a door's finalized state cannot be taken from it"
                )
            state = finalized.get_block(*cell)
        swapped.set_block(cell.x, cell.y, cell.z, state)
    return swapped


def mismatches(
    game: Mapping[Cell, BlockState], ours: Mapping[Cell, BlockState]
) -> list[tuple[Cell, str, str]]:
    """Every cell where the game and the finalizer disagree: relative position, the game's state,
    the finalizer's state. A list, so a failing T2 prints all of them at once."""
    return [
        (cell, str(game.get(cell)), str(ours.get(cell)))
        for cell in sorted(set(game) | set(ours))
        if game.get(cell) != ours.get(cell)
    ]


def _translated(cell: Cell, corner: Cell, minimum: Cell) -> Cell:
    """A cell of the grid's own frame in the world, with the grid's minimum corner at `corner`."""
    return Cell(
        corner.x + cell.x - minimum.x, corner.y + cell.y - minimum.y, corner.z + cell.z - minimum.z
    )


def _extent(grid: Grid) -> tuple[Size, Cell]:
    bounds = grid.bounds()
    if bounds is None:
        raise PasteFailed("nothing is placed in the grid, so there is nothing to paste or place")
    return Size(*bounds.size), bounds.min
