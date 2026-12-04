"""The finalized grid, as a file a player can paste.

The grid is sparse and the file is dense, so the three hard parts of the format all live here:
the palette, the block array that has to have an entry for every cell in the bounding box, and
the offset that says where that box lands when somebody pastes it.

What the grid holds is written verbatim, including a state the pinned drop has never heard of
(D-P3). Completing a state is `Registry.state`'s job at the API boundary and the finalizer's
afterwards, which are the two places a wrong state can still be fixed.

Nothing here reads the clock. The same grid written twice is byte-identical, and so are two
grids with the same cells written in a different order, because the palette is sorted rather
than first-seen (D-P5).
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Final

from baumeister.block import BlockState
from baumeister.drop import DATA_VERSION
from baumeister.grid import AIR, Bounds, Cell, Grid
from baumeister.schematic.errors import EmptySchematic, SchematicTooLarge
from baumeister.schematic.nbt import (
    ByteArray,
    Compound,
    Int,
    IntArray,
    Short,
    String,
    dump,
)
from baumeister.schematic.spec import (
    MAX_VOLUME,
    ROOT_KEY,
    SCHEMATIC_VERSION,
    Size,
    encode_varints,
    index_of,
    to_nbt_short,
)

SUFFIX: Final = ".schem"

SIGNED_BYTE_RANGE: Final = 1 << 8
SIGNED_BYTE_MAX: Final = (1 << 7) - 1


def relative_cells(grid: Grid) -> dict[Cell, BlockState]:
    """Every placed cell, keyed from the bounds' minimum corner, which is index (0, 0, 0).

    The frame both the round trip and step 6's paste comparison use, because a file WorldEdit
    copied out of a world carries an origin we did not choose and cannot reconstruct.
    """
    bounds = _bounds(grid)
    return {
        Cell(cell.x - bounds.min.x, cell.y - bounds.min.y, cell.z - bounds.min.z): state
        for cell, state in grid.blocks()
    }


def schematic_bytes(grid: Grid, *, name: str | None = None) -> bytes:
    """The finished `.schem` as bytes: gzipped NBT, Sponge v3, this drop's DataVersion.

    Reads the grid and nothing else (D4). Whatever state a cell holds is written verbatim,
    including one the pinned drop has never heard of; completing and validating is the
    registry's job at the API boundary and the finalizer's afterwards.

    Raises EmptySchematic when nothing is placed, and SchematicTooLarge when an axis is past
    65535 or the bounding volume is past MAX_VOLUME.
    """
    bounds = _bounds(grid)
    size = _checked_size(bounds)
    cells = relative_cells(grid)
    palette = _palette(cells, size)
    return dump(
        Compound(
            {
                ROOT_KEY: Compound(
                    {
                        "Version": Int(SCHEMATIC_VERSION),
                        "DataVersion": Int(DATA_VERSION),
                        "Metadata": _metadata(name),
                        "Width": Short(to_nbt_short(size.width, "width")),
                        "Height": Short(to_nbt_short(size.height, "height")),
                        "Length": Short(to_nbt_short(size.length, "length")),
                        "Offset": IntArray([bounds.min.x, bounds.min.y, bounds.min.z]),
                        "Blocks": Compound(
                            {
                                "Palette": Compound(
                                    {state: Int(index) for index, state in enumerate(palette)}
                                ),
                                "Data": _data(cells, palette, size),
                            }
                        ),
                    }
                )
            }
        )
    )


def write_schematic(path: Path, grid: Grid, *, name: str | None = None) -> Path:
    """`schematic_bytes` to disk in one write. Returns the path it wrote."""
    path.write_bytes(schematic_bytes(grid, name=name))
    return path


def _bounds(grid: Grid) -> Bounds:
    bounds = grid.bounds()
    if bounds is None:
        raise EmptySchematic(
            "nothing is placed, so there is no region to describe; a schematic is the bounding "
            "box of the placed cells, and air is absence, so a grid whose only writes were air "
            "is empty too"
        )
    return bounds


def _checked_size(bounds: Bounds) -> Size:
    width, height, length = bounds.size
    size = Size(width=width, height=height, length=length)
    to_nbt_short(size.width, "width")
    to_nbt_short(size.height, "height")
    to_nbt_short(size.length, "length")
    if size.volume > MAX_VOLUME:
        raise SchematicTooLarge(
            f"the placed cells run from ({bounds.min.x}, {bounds.min.y}, {bounds.min.z}) to "
            f"({bounds.max.x}, {bounds.max.y}, {bounds.max.z}), a bounding box of "
            f"{size.width} by {size.height} by {size.length} and {size.volume} cells against a "
            f"ceiling of {MAX_VOLUME}; a schematic holds its whole box, so one block far from "
            f"the rest costs every cell in between"
        )
    return size


def _palette(cells: Mapping[Cell, BlockState], size: Size) -> tuple[str, ...]:
    """Every distinct state in the box, sorted, index equal to position.

    Air earns an entry exactly when the box has a hole in it, and gets no special index.
    """
    used = {str(state) for state in cells.values()}
    if len(cells) < size.volume:
        used.add(str(AIR))
    return tuple(sorted(used))


def _data(cells: Mapping[Cell, BlockState], palette: tuple[str, ...], size: Size) -> ByteArray:
    index_of_state = {state: index for index, state in enumerate(palette)}
    indices = [index_of_state.get(str(AIR), 0)] * size.volume
    for cell, state in cells.items():
        indices[index_of(cell.x, cell.y, cell.z, size)] = index_of_state[str(state)]
    return ByteArray(
        [
            byte - SIGNED_BYTE_RANGE if byte > SIGNED_BYTE_MAX else byte
            for byte in encode_varints(indices)
        ]
    )


def _metadata(name: str | None) -> Compound:
    """`Name` when the caller gives one, and nothing else.

    In particular no `Date`: the spec has a field for it and writing it would read the clock,
    which would cost byte-determinism for nothing.
    """
    return Compound({"Name": String(name)} if name else {})
