"""The eight primitives that build the mass: solids, planes and members.

Each takes the build context first (D16), then where it builds and what out of, and hands back
the region it wrote (D8), so `deck = floor(b, room, "oak_planks")` gives the author the course to
stand the next thing on and a call chains into the next one. A bare block string, a `BlockState`
and a `MaterialSet` all arrive wherever materials are asked for (D7), and `role=` draws from
another role of the same set, which always answers because the set falls back.

Three rules hold across the whole family, and each of them is a test rather than a promise.

One pick and one write per cell, in `region.cells()` order, and never `b.fill` (DP2.6). `fill`
takes one state for the whole box, so a primitive built on it would spend no draws on a plain
palette and one per cell on a weighted one, and swapping a palette would reshuffle every later
draw in the build. A primitive that writes N cells spends N draws whatever the palette holds.

No primitive calls another primitive (DP2.2). A cell carries the name of the innermost registered
function (DP7), so a `hollow_box` that delegated to `box` would attribute every one of its cells
to `box` and lint's reading of what built what would be a lie. The eight share one unregistered
writer instead, and `carve` is that writer's ninth caller and, like the writer, unregistered: the
vocabulary's own cuts leave under the technique's name, so lint's carve share can tell them from
an author's `box(..., "air")`.

Massing overwrites, never skips, and never writes air (DP2.9). A primitive writes the cell it
owns whatever stood there, which is what makes composition predictable and what `fill` has always
done. The tools that respect what is already there are `replace` and `scatter`.

The geometry underneath is one algebra rather than eight loops (DP2.5). Every cell sits at some
depth from the nearer face on each axis, zero meaning on the face, and each primitive is a
predicate over those three depths. A thickness at or past the half-span leaves no cell deep
enough to skip, so the primitive degrades to solid, which is the honest geometric answer and is
said in each docstring rather than refused.

Refusals all raise `BadRegion`, which already means the shape asked for cannot be made: a
thickness below one, a pillar lying down, a beam standing up.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Final

from baumeister.api.errors import BadRegion
from baumeister.api.materials import Materials, MaterialSet, Role
from baumeister.api.region import Region
from baumeister.api.registration import primitive
from baumeister.blueprint import BuildContext
from baumeister.grid import Cell

MIN_THICKNESS: Final = 1
FRAME_AXES: Final = 2
"""How many axes a cell must be near a face on to belong to a frame rather than to a panel."""

Selector = Callable[[Region, Cell, int], bool]


@primitive
def box(
    b: BuildContext, region: Region, materials: Materials, *, role: Role = Role.PRIMARY
) -> Region:
    """Fills the region solid, every cell of it, overwriting whatever stood there.

    Writes nothing outside the region and leaves nothing inside it untouched. Returns the region,
    which is what it wrote.

    `"air"` is a material here like any other, and that is how you carve a hole in something
    already built: a flue up a chimney, a doorway, a stairwell through a deck.
    """
    return _written(b, region, materials, role, MIN_THICKNESS, _everything)


@primitive
def hollow_box(
    b: BuildContext,
    region: Region,
    materials: Materials,
    *,
    thickness: int = 1,
    role: Role = Role.PRIMARY,
) -> Region:
    """Fills all six faces of the region and leaves the inside alone: a sealed shell.

    Thickness is how far in from each face the shell reaches, so `thickness=2` writes every cell
    within two of any face and never touches `region.inset(2)`. A thickness at or past the
    half-span fills solid. Returns the region.
    """
    return _written(b, region, materials, role, _thickness("hollow_box", thickness), _shell)


@primitive
def walls(
    b: BuildContext,
    region: Region,
    materials: Materials,
    *,
    thickness: int = 1,
    role: Role = Role.PRIMARY,
) -> Region:
    """The four upright sides of the region at full height, leaving the interior air.

    Writes every cell within `thickness` of the north, south, east or west face, at every course
    from the region's lowest y to its highest, and leaves `region.inset(thickness, y=0)` alone.
    It writes no deck and no lid: those are `floor` and `ceiling`. A thickness at or past the
    half-span fills solid. Returns the region.

    On a region one course tall this draws that course's perimeter ring, which is how a drip
    course or a coping is laid.
    """
    return _written(b, region, materials, role, _thickness("walls", thickness), _upright)


@primitive
def floor(
    b: BuildContext,
    region: Region,
    materials: Materials,
    *,
    thickness: int = 1,
    role: Role = Role.PRIMARY,
) -> Region:
    """The bottom courses of the region, its deck, the full width and length of the box.

    Thickness is how many courses deep the deck goes, counted up from the region's lowest y, so
    `thickness=1` writes one course and leaves the course above it air. Returns the slab it
    wrote, the bottom `thickness` courses, which is what the next thing stands on.
    """
    return _written(b, region, materials, role, _thickness("floor", thickness), _bottom)


@primitive
def ceiling(
    b: BuildContext,
    region: Region,
    materials: Materials,
    *,
    thickness: int = 1,
    role: Role = Role.PRIMARY,
) -> Region:
    """The top courses of the region, its lid, the full width and length of the box.

    Thickness is how many courses deep the lid goes, counted down from the region's highest y, so
    `thickness=1` writes one course and leaves the course below it air. Returns the slab it
    wrote, the top `thickness` courses, which is what a roof sits on.
    """
    return _written(b, region, materials, role, _thickness("ceiling", thickness), _top)


@primitive
def pillar(
    b: BuildContext, region: Region, materials: Materials, *, role: Role = Role.PRIMARY
) -> Region:
    """One upright member, filled solid: the region read as a standing post.

    Refuses a region shorter than it is wide or long, because that is a box lying down, and the
    refusal catches a swapped argument on the author's line. A square post of any footprint is
    ordinary. Returns the region.
    """
    width, height, length = region.size
    if height < width or height < length:
        raise BadRegion(
            f"a pillar stands at least as tall as it is wide, and this region is {width} by "
            f"{height} by {length} (width, height, length); a squat box is a box, not a pillar"
        )
    return _written(b, region, materials, role, MIN_THICKNESS, _everything)


@primitive
def beam(
    b: BuildContext, region: Region, materials: Materials, *, role: Role = Role.PRIMARY
) -> Region:
    """One horizontal member, filled solid: a lintel, a joist, a rail or a roof edge.

    Refuses a region taller than its longest horizontal run, because that is a pillar, and the
    refusal catches a swapped argument on the author's line. A beam several cells deep is
    ordinary. Returns the region.
    """
    width, height, length = region.size
    if height > max(width, length):
        raise BadRegion(
            f"a beam runs at least as far as it stands, and this region is {width} by {height} "
            f"by {length} (width, height, length); a box taller than its longest horizontal run "
            f"is a pillar, not a beam"
        )
    return _written(b, region, materials, role, MIN_THICKNESS, _everything)


@primitive
def frame(
    b: BuildContext,
    region: Region,
    materials: Materials,
    *,
    thickness: int = 1,
    role: Role = Role.PRIMARY,
) -> Region:
    """The twelve edges of the region and nothing else: a skeleton with the panels left open.

    Writes a cell only where it is near the region on two of its three **axes**, within
    `thickness` of a face on that axis, so `thickness=1` is exactly `region.edges()` and
    `thickness=2` makes each edge two cells square. The middles of the six faces and the interior
    are left alone. A thickness at or past the half-span fills solid. Returns the region.

    Axes and not faces, which is the whole difference on a flat region: every cell of a
    one-course region is near on y, so it needs only one of x or z as well, and what you get is
    the perimeter ring `walls` draws and not a solid slab.
    """
    return _written(b, region, materials, role, _thickness("frame", thickness), _skeleton)


def carve(b: BuildContext, region: Region) -> Region:
    """Empties every cell of `region` through the writer `box` uses, under whatever label is on
    the stack.

    Same draws, same order, same events as `box(b, region, "air")` but for the label. It exists
    so a technique's opening does not carry `box`'s name: lint's carve share has to tell the
    technique's cut from an author's `box(..., "air")`. It is not exported from `baumeister.api`
    and is not in the catalog, so an author who imports it anyway writes with no label and the
    carve counts as raw.
    """
    return _written(b, region, "air", Role.PRIMARY, MIN_THICKNESS, _everything)


def _written(
    b: BuildContext,
    region: Region,
    materials: Materials,
    role: Role,
    thickness: int,
    selector: Selector,
) -> Region:
    """Every cell the selector keeps, in `region.cells()` order, one pick and one write each.

    Returns the box the written cells occupy, which is what the primitive hands back (D8). Every
    selector here keeps at least the region's corners, so there is always something written.
    """
    palette = MaterialSet.of(materials)
    kept = [cell for cell in region.cells() if selector(region, cell, thickness)]
    for cell in kept:
        b.set_block(cell.x, cell.y, cell.z, palette.pick(b.rng, role))
    return _bounding(kept)


def _bounding(cells: list[Cell]) -> Region:
    columns = list(zip(*cells, strict=True))
    return Region(
        min=Cell(*(min(column) for column in columns)),
        max=Cell(*(max(column) for column in columns)),
    )


def _depths(region: Region, cell: Cell) -> tuple[int, ...]:
    """How far the cell sits from the nearer face on each axis. Zero means on the face."""
    return tuple(
        min(value - low, high - value)
        for value, low, high in zip(cell, region.min, region.max, strict=True)
    )


def _everything(region: Region, cell: Cell, thickness: int) -> bool:
    return True


def _shell(region: Region, cell: Cell, thickness: int) -> bool:
    return any(depth < thickness for depth in _depths(region, cell))


def _skeleton(region: Region, cell: Cell, thickness: int) -> bool:
    near = sum(1 for depth in _depths(region, cell) if depth < thickness)
    return near >= FRAME_AXES


def _upright(region: Region, cell: Cell, thickness: int) -> bool:
    across, _, along = _depths(region, cell)
    return across < thickness or along < thickness


def _bottom(region: Region, cell: Cell, thickness: int) -> bool:
    return cell.y - region.min.y < thickness


def _top(region: Region, cell: Cell, thickness: int) -> bool:
    return region.max.y - cell.y < thickness


def _thickness(name: str, thickness: int) -> int:
    if thickness < MIN_THICKNESS:
        raise BadRegion(
            f"{name} builds at least one block thick, and thickness is {thickness}; a thickness "
            f"is a block count measured in from the face, so the thinnest {name} is "
            f"{MIN_THICKNESS}"
        )
    return thickness
