"""What `reserve` means, stated once for the five techniques that run along a face.

A technique that runs along a face runs across whatever is already in that face. A plinth ring
crosses the front threshold and the door opens into stone; a band of relief crosses an opening; a
row of windows walks over the door. `reserve` is the author's answer: the bays to keep clear,
one `Region` or several, named at the call that would otherwise have to be undone afterwards.

One rule, honoured three ways, because the five techniques do three different things with a face.
`quoins` writes cells that stand in the wall, so for it the rule is literal: no cell inside a bay.
`plinth` and `apron` never write in the wall at all, so for them the rule is the ground in front
of a bay, every column between the bay and the open air at every course they write, which is what
`shadow` computes. `window_row` and `wall_relief` lay things out along a run, so for them the rule
is the run cut at every bay and each stretch laid out on its own, which is what `stretches`
computes.

A bay must stand in a wall the call is dressing or it is refused, which is `in_walls`. The check
is the bay's span on a wall's thin axis containing that wall's plane: one wall for a face, any of
four for a building. A bay that stands in a wall and touches nothing the technique would have
written is not refused, because nothing was in the way.

A ring with a notch in it is not a thing `walls` draws, so `ring` draws it here. It walks the
one-course ring in `region.cells()` order and spends one pick on each cell it writes, which is
exactly what `walls` does, so a call with no bays lays the same blocks in the same order from the
same generator as before and a building that never asks for a bay is unchanged to the byte. What
does change is the label those cells carry: the technique's own name, because the technique wrote
them.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from baumeister.api.errors import ApiError
from baumeister.api.materials import MaterialSet, Role
from baumeister.api.region import HORIZONTAL, Direction, Region
from baumeister.blueprint import BuildContext

ACROSS_X: Final = "x"
ACROSS_Z: Final = "z"

Column = tuple[int, int]


def bays(reserve: Region | Sequence[Region] | None) -> tuple[Region, ...]:
    """One bay, several, or none, as a tuple; a single `Region` is the one-bay spelling."""
    if reserve is None:
        return ()
    if isinstance(reserve, Region):
        return (reserve,)
    return tuple(reserve)


def sides_of(region: Region, bay: Region) -> tuple[Direction, ...]:
    """The horizontal faces of `region` whose plane the bay stands in, clockwise from north.

    Empty when the bay stands in none of them. A wall one cell long is an edge rather than a
    wall, so a face region has one wall to answer with and not four.
    """
    found: list[Direction] = []
    for side in HORIZONTAL:
        thin = _thin(side)
        if _run_of(region, _along(thin)) < 2:
            continue
        near, far = _span_of(bay, thin)
        if near <= _plane_of(region, side) <= far:
            found.append(side)
    return tuple(found)


def in_walls(region: Region, bay: Region, refuse: type[ApiError]) -> None:
    """Refuses a bay standing in none of the region's walls, naming the bay, those walls and the
    fix: reserve the opening's own cells in the wall being dressed."""
    if sides_of(region, bay):
        return
    planes = _planes_of(region)
    one = len(planes) == 1
    raise refuse(
        f"the bay {bay.size} at {tuple(bay.min)} is not in "
        f"{'this wall' if one else 'any of these walls'}: "
        f"{'the wall sits' if one else 'they sit'} at {_listed(planes)}, and the bay runs from "
        f"{_reach_of(bay)}; reserve the opening's own cells in the wall being dressed"
    )


def stretches(
    low: int, high: int, along: str, reserved: Sequence[Region]
) -> tuple[tuple[int, int], ...]:
    """The maximal runs of positions between `low` and `high` covered by no bay, low to high.

    `along` is the axis the run follows. Bays may overlap or touch and the run is cut wherever
    any of them stands, so a bay grown to the wall's end leaves no stretch on that side.
    """
    covered: set[int] = set()
    for bay in reserved:
        near, far = _span_of(bay, along)
        covered.update(range(max(low, near), min(high, far) + 1))
    runs: list[tuple[int, int]] = []
    start: int | None = None
    for position in range(low, high + 1):
        if position in covered:
            if start is not None:
                runs.append((start, position - 1))
                start = None
        elif start is None:
            start = position
    if start is not None:
        runs.append((start, high))
    return tuple(runs)


def beside(along: str, start: int, end: int, reserved: Sequence[Region]) -> str:
    """Which bay a stretch borders and which side of that bay it lies on, or nothing at all.

    What a refusal says about where the stretch it is refusing came from, so the author reads
    which bay to move or grow rather than counting cells back off the call.
    """
    low_word, high_word = ("west", "east") if along == ACROSS_X else ("north", "south")
    for bay in reserved:
        if _span_of(bay, along)[0] == end + 1:
            return f", {low_word} of the bay {bay.size} at {tuple(bay.min)}"
    for bay in reserved:
        if _span_of(bay, along)[1] == start - 1:
            return f", {high_word} of the bay {bay.size} at {tuple(bay.min)}"
    return ""


def shadow(region: Region, reserved: Sequence[Region], reach: int) -> frozenset[Column]:
    """The ground columns in front of every bay, out to `reach` cells past the wall it stands in.

    A column is an `(x, z)` pair: outward of the bay's wall, across the bay's span along that
    wall. A bay in a corner stands in two walls and casts in both directions.
    """
    columns: set[Column] = set()
    for bay in reserved:
        for side in sides_of(region, bay):
            columns.update(_in_front(region, bay, side, reach))
    return frozenset(columns)


def ring(
    b: BuildContext,
    region: Region,
    wide: int,
    y: int,
    palette: MaterialSet,
    role: Role,
    shadowed: frozenset[Column],
) -> None:
    """A one-course ring `wide` cells outside `region` at `y`, leaving every shadowed column out.

    Walked in the order `walls` walks it, one pick per written cell, so a ring with nothing
    shadowed is the ring `walls` would have laid, block for block and draw for draw.
    """
    band = Region.corners(
        (region.min.x - wide, y, region.min.z - wide),
        (region.max.x + wide, y, region.max.z + wide),
    )
    for cell in band.cells():
        across = min(cell.x - band.min.x, band.max.x - cell.x)
        along = min(cell.z - band.min.z, band.max.z - cell.z)
        if across >= wide and along >= wide:
            continue
        if (cell.x, cell.z) in shadowed:
            continue
        b.set_block(cell.x, cell.y, cell.z, palette.pick(b.rng, role))


def course(
    b: BuildContext,
    region: Region,
    palette: MaterialSet,
    role: Role,
    shadowed: frozenset[Column],
) -> None:
    """Every cell of a one-course region but the shadowed columns, in the order `floor` walks it
    and with one pick each, so a course with nothing shadowed is the course `floor` would lay."""
    for cell in region.cells():
        if (cell.x, cell.z) in shadowed:
            continue
        b.set_block(cell.x, cell.y, cell.z, palette.pick(b.rng, role))


def _in_front(region: Region, bay: Region, side: Direction, reach: int) -> set[Column]:
    near, far = _span_of(bay, _along(_thin(side)))
    plane = _plane_of(region, side)
    step = side.step[0] if _thin(side) == ACROSS_X else side.step[2]
    out = [plane + step * amount for amount in range(1, reach + 1)]
    run = range(near, far + 1)
    if _thin(side) == ACROSS_X:
        return {(value, position) for value in out for position in run}
    return {(position, value) for value in out for position in run}


def _planes_of(region: Region) -> tuple[tuple[str, int], ...]:
    found: list[tuple[str, int]] = []
    for side in HORIZONTAL:
        thin = _thin(side)
        if _run_of(region, _along(thin)) < 2:
            continue
        plane = (thin, _plane_of(region, side))
        if plane not in found:
            found.append(plane)
    return tuple(found)


def _listed(planes: Sequence[tuple[str, int]]) -> str:
    said = [f"{axis} = {value}" for axis, value in planes]
    if len(said) < 2:
        return "".join(said)
    return f"{', '.join(said[:-1])} and {said[-1]}"


def _reach_of(bay: Region) -> str:
    return (
        f"x = {bay.min.x} to {bay.max.x} and z = {bay.min.z} to {bay.max.z}"
        if bay.width > 1 or bay.length > 1
        else f"x = {bay.min.x} and z = {bay.min.z}"
    )


def _plane_of(region: Region, side: Direction) -> int:
    if side is Direction.NORTH:
        return region.min.z
    if side is Direction.SOUTH:
        return region.max.z
    if side is Direction.WEST:
        return region.min.x
    return region.max.x


def _run_of(region: Region, axis: str) -> int:
    return region.width if axis == ACROSS_X else region.length


def _span_of(region: Region, axis: str) -> tuple[int, int]:
    if axis == ACROSS_X:
        return region.min.x, region.max.x
    return region.min.z, region.max.z


def _thin(side: Direction) -> str:
    return ACROSS_X if side in (Direction.EAST, Direction.WEST) else ACROSS_Z


def _along(thin: str) -> str:
    return ACROSS_Z if thin == ACROSS_X else ACROSS_X
