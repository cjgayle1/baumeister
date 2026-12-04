"""What the roof-addition techniques guarantee about the grid they wrote.

The spread for `lean_to` is the four faces of a 13 by 5 by 7 shell under a gable, depths 2, 3 and
5, overhangs 0 and 1, with and without posts and ends, one face at negative coordinates and the
early cottage's woodstore face. For `roof_trim` it is a gable over an odd span, one over an even
span, a hip over a square, a shed, a flat roof and a gable with no overhang. For `chimney` it is a
3 by 3 stack straddling a wall with a firebox, a 2 by 2 free stack, a 4 by 3 stack, one at
negative coordinates and the cottage's own stack. For `dormer` it is widths 3 and 5 and heights
1 and 2 wherever the roof allows them, on both slopes of a gable, on a gable whose ridge runs the
other way, on one slope of a hip, at the eave and one course in, with and without glazing, and
one at negative coordinates. No property-testing library is installed and none is being added,
so a property here is a loop over that spread, as `tests/test_api_roofs.py` states its own.

The expected cells are computed here with the plan's own tables and a step on `outward`, never
through `Face` or `Skin`, so the geometry is held against an independent reading of the same
idea; the dormer's table reads the main skin's heights off a snapshot of the roofed grid. The
cottage cases go further and hold the technique against the longhand the author wrote.

The `paste`-marked pairs at the bottom are where the game is asked two things no earlier case
has pasted: whether a wall ring standing on a stone ring around an open flue connects as the
finalizer says, and whether a dormer's valley, two skins meeting at equal height with the main
stair kept, takes the inner shape the finalizer gives it. `lean_to` and `roof_trim` put slabs
beside and under stairs, which the stair shape rule ignores, so they are not in the lane, and
the reason is stated here rather than left to be wondered about.
"""

import random
from typing import Final, NamedTuple

import pytest

import baumeister.api as api
from baumeister.api.massing import floor, hollow_box
from baumeister.api.materials import MaterialSet, Role
from baumeister.api.region import HORIZONTAL, Direction, Region
from baumeister.api.roofs import BadRoof, flat_roof, gable_roof, hip_roof, shed_roof
from baumeister.api.techniques.roof import BadChimney, chimney, dormer, lean_to, roof_trim
from baumeister.block import BlockState
from baumeister.blueprint import BuildContext
from baumeister.drop import DATA_VERSION
from baumeister.finalize import finalize
from baumeister.grid import Cell, Grid
from baumeister.lint import CheckName, lint_build
from baumeister.registry import ShapeFamily, default_registry
from baumeister.schematic import Size, relative_cells
from fixtures import cottage_early
from fixtures.paste import GROUND_Y, PasteSession, mismatches

SHELL: Final = Region.sized((0, 0, 0), width=13, height=5, length=7)
NEGATIVE: Final = Region.corners((-20, -9, -30), (-8, -5, -24))
SQUARE: Final = Region.sized((0, 0, 0), width=7, height=4, length=7)
EVEN: Final = Region.sized((0, 0, 0), width=8, height=4, length=6)
WALL: Final = "cobblestone"
ROOF: Final = MaterialSet.of("oak_stairs", secondary="oak_planks", trim="oak_slab")
DECK: Final = "oak_planks"
LEAN: Final = MaterialSet.of("oak_stairs", secondary="oak_slab")
POST: Final = "stripped_oak_log"
END: Final = "spruce_planks"
TRIM: Final = MaterialSet.of("dark_oak_stairs", secondary="dark_oak_slab", trim="dark_oak_slab")
STACK: Final = MaterialSet.of(
    "bricks", secondary="mossy_stone_bricks", trim="smooth_stone_slab", accent="brick_wall"
)
FIRE: Final = "campfire"
SEED: Final = 1
DEPTHS: Final = (2, 3, 5)
OVERHANGS: Final = (0, 1)


class Built(NamedTuple):
    grid: Grid
    b: BuildContext
    prepared: int


def shelled(region: Region = SHELL, seed: int = SEED) -> Built:
    grid = Grid()
    b = BuildContext(grid, random.Random(seed), default_registry())
    hollow_box(b, region, WALL)
    return Built(grid, b, len(grid.events))


def placed(grid: Grid) -> dict[Cell, BlockState]:
    return dict(grid.blocks())


def written(place: Built) -> set[Cell]:
    return {Cell(event.x, event.y, event.z) for event in place.grid.events[place.prepared :]}


def labels(place: Built) -> dict[Cell, str | None]:
    return {
        Cell(event.x, event.y, event.z): event.label
        for event in place.grid.events[place.prepared :]
    }


def family(state: BlockState) -> ShapeFamily:
    return default_registry().family(state.name)


def out(cell: Cell, outward: Direction, steps: int) -> Cell:
    dx, _, dz = outward.step
    return Cell(cell.x + dx * steps, cell.y, cell.z + dz * steps)


class LeanParts(NamedTuple):
    stairs: set[Cell]
    slabs: set[Cell]
    posts: set[Cell]
    plate: set[Cell]
    ends: set[Cell]
    box: Region


def lean_parts(face: Region, outward: Direction, depth: int, overhang: int) -> LeanParts:
    """The plan's table, with a step on `outward`: course `(k - 1) // 2` below the head at `k`
    cells out, a stair on odd `k` and a slab on even, posts and a plate at `k = depth` one under
    the skin there, and ends filling under the skin at the two run ends."""
    ground, top = face.min.y, face.max.y
    run = [cell for cell in face.cells() if cell.y == ground]
    low, high = run[0], run[-1]
    stairs: set[Cell] = set()
    slabs: set[Cell] = set()
    for k in range(1, depth + overhang + 1):
        y = top - (k - 1) // 2
        for cell in run:
            (stairs if k % 2 else slabs).add(out(Cell(cell.x, y, cell.z), outward, k))
    plate_y = top - (depth - 1) // 2 - 1
    posts = {
        out(Cell(end.x, y, end.z), outward, depth)
        for end in (low, high)
        for y in range(ground, plate_y + 1)
    }
    plate = {out(Cell(cell.x, plate_y, cell.z), outward, depth) for cell in run}
    ends = {
        out(Cell(end.x, y, end.z), outward, k)
        for end in (low, high)
        for k in range(1, depth + 1)
        for y in range(ground, top - (k - 1) // 2)
    }
    box = Region.corners(
        out(low, outward, 1), out(Cell(high.x, top, high.z), outward, depth + overhang)
    )
    return LeanParts(stairs, slabs, posts, plate, ends, box)


def roofed(region: Region = SHELL) -> tuple[Built, Region]:
    """A shell under a gable, with the technique's own writes counted from after the roof."""
    place = shelled(region)
    roof = gable_roof(place.b, region, ROOF, ends=WALL)
    return Built(place.grid, place.b, len(place.grid.events)), roof


@pytest.mark.parametrize("outward", HORIZONTAL, ids=str)
@pytest.mark.parametrize("depth", DEPTHS)
@pytest.mark.parametrize("overhang", OVERHANGS)
def test_a_lean_to_lays_a_stair_then_a_slab_course_by_course_under_the_eave(
    outward: Direction, depth: int, overhang: int
) -> None:
    place, roof = roofed()
    before = placed(place.grid)
    face = SHELL.face(outward)
    expected = lean_parts(face, outward, depth, overhang)

    returned = lean_to(place.b, face, LEAN, outward=outward, depth=depth, overhang=overhang)

    cells = placed(place.grid)
    assert written(place) == expected.stairs | expected.slabs
    for cell in expected.stairs:
        assert family(cells[cell]) is ShapeFamily.STAIRS
        assert cells[cell].get("facing") == str(outward.opposite)
        assert cells[cell].get("half") == "bottom"
    for cell in expected.slabs:
        assert family(cells[cell]) is ShapeFamily.SLAB
        assert cells[cell].get("type") == "bottom"
    assert max(cell.y for cell in written(place)) == face.max.y == roof.min.y - 1
    assert all(cells[cell] == state for cell, state in before.items())
    assert returned == expected.box
    assert all(cell in returned for cell in written(place))


@pytest.mark.parametrize("outward", HORIZONTAL, ids=str)
@pytest.mark.parametrize("depth", DEPTHS)
def test_posts_and_a_plate_stand_at_the_outer_edge_only_when_asked(
    outward: Direction, depth: int
) -> None:
    face = SHELL.face(outward)
    expected = lean_parts(face, outward, depth, 1)
    bare, _ = roofed()
    posted, _ = roofed()

    lean_to(bare.b, face, LEAN, outward=outward, depth=depth)
    lean_to(posted.b, face, LEAN, outward=outward, depth=depth, posts=POST)

    assert not written(bare) & (expected.posts | expected.plate)
    assert written(posted) == expected.stairs | expected.slabs | expected.posts | expected.plate
    named = labels(posted)
    assert all(named[cell] == "beam" for cell in expected.plate)
    assert all(named[cell] == "pillar" for cell in expected.posts - expected.plate)
    cells = placed(posted.grid)
    assert all(cells[cell].get("axis") == "y" for cell in expected.posts - expected.plate)
    along = "x" if outward in (Direction.NORTH, Direction.SOUTH) else "z"
    assert all(cells[cell].get("axis") == along for cell in expected.plate)


@pytest.mark.parametrize("outward", HORIZONTAL, ids=str)
def test_ends_close_exactly_the_cells_under_the_skin_at_the_two_run_ends(
    outward: Direction,
) -> None:
    face = SHELL.face(outward)
    expected = lean_parts(face, outward, 3, 1)
    place, _ = roofed()

    lean_to(place.b, face, LEAN, outward=outward, depth=3, ends=END)

    assert written(place) == expected.stairs | expected.slabs | expected.ends
    cells = placed(place.grid)
    assert all(cells[cell] == BlockState(END) for cell in expected.ends)


def test_a_lean_to_at_negative_coordinates_lands_where_the_table_says() -> None:
    place, _ = roofed(NEGATIVE)
    face = NEGATIVE.face(Direction.WEST)
    expected = lean_parts(face, Direction.WEST, 3, 1)

    lean_to(place.b, face, LEAN, outward=Direction.WEST, posts=POST, ends=END)

    assert written(place) == (
        expected.stairs | expected.slabs | expected.posts | expected.plate | expected.ends
    )


@pytest.mark.parametrize(
    ("materials", "named"),
    [
        (MaterialSet.of("oak_planks", secondary="oak_slab"), "oak_planks"),
        (MaterialSet.of("oak_stairs", secondary="oak_planks"), "secondary"),
        ("oak_stairs", "secondary"),
    ],
)
def test_a_skin_that_is_not_a_stair_then_a_slab_is_refused_naming_the_block_and_role(
    materials: MaterialSet | str, named: str
) -> None:
    place = shelled()

    with pytest.raises(BadRoof) as caught:
        lean_to(place.b, SHELL.face(Direction.SOUTH), materials, outward=Direction.SOUTH)

    assert named in str(caught.value)


def test_a_fall_that_reaches_the_ground_is_refused_naming_the_wall_it_needs() -> None:
    low = Region.sized((0, 0, 0), width=9, height=3, length=7)
    place = shelled(low)

    with pytest.raises(BadRoof) as caught:
        lean_to(place.b, low.face(Direction.SOUTH), LEAN, outward=Direction.SOUTH, depth=3)

    assert "at least 4 courses" in str(caught.value)


@pytest.mark.parametrize(("depth", "overhang", "named"), [(0, 1, "0"), (3, -1, "-1")])
def test_a_depth_or_overhang_that_cannot_lean_is_refused_naming_the_value(
    depth: int, overhang: int, named: str
) -> None:
    place = shelled()

    with pytest.raises(BadRoof) as caught:
        lean_to(
            place.b,
            SHELL.face(Direction.SOUTH),
            LEAN,
            outward=Direction.SOUTH,
            depth=depth,
            overhang=overhang,
        )

    assert named in str(caught.value)


def test_a_lean_to_region_thick_on_the_outward_axis_is_refused_naming_the_size() -> None:
    place = shelled()

    with pytest.raises(BadRoof) as caught:
        lean_to(place.b, SHELL, LEAN, outward=Direction.SOUTH)

    assert str(SHELL.size) in str(caught.value)


def test_the_technique_hides_the_early_cottage_authors_woodstore_roof() -> None:
    """The author's woodstore is three beams of pre-oriented stairs at a full pitch, one course
    per cell, because nothing fell shallower. The technique over the same face lays the same
    columns at half the pitch, writes nothing the gable wrote, and tops out one under the eave,
    which is the geometry the author worked out by hand."""
    theirs = shelled(cottage_early.SHELL)
    ours = shelled(cottage_early.SHELL)
    for place in (theirs, ours):
        gable_roof(
            place.b,
            cottage_early.SHELL,
            cottage_early.ROOF,
            pitch=1,
            overhang=1,
            ends=cottage_early.GABLE,
        )
    theirs = Built(theirs.grid, theirs.b, len(theirs.grid.events))
    ours = Built(ours.grid, ours.b, len(ours.grid.events))
    under_roof = placed(ours.grid)
    face = Region.corners((8, cottage_early.DECK, 0), (12, cottage_early.EAVES, 0))
    equivalent = MaterialSet.of("mossy_cobblestone_stairs", secondary="cobblestone_slab")

    cottage_early.woodstore(theirs.b)
    lean_to(ours.b, face, equivalent, outward=Direction.NORTH, depth=3, overhang=0)

    their_cells = placed(theirs.grid)
    their_skin = {cell for cell in written(theirs) if "stairs" in their_cells[cell].name}
    our_skin = written(ours)
    assert {(cell.x, cell.z) for cell in our_skin} == {(cell.x, cell.z) for cell in their_skin}
    assert max(cell.y for cell in our_skin) == cottage_early.EAVES
    assert all(placed(ours.grid)[cell] == state for cell, state in under_roof.items())
    assert min(cell.y for cell in our_skin) > min(cell.y for cell in their_skin)


class Trimmed(NamedTuple):
    place: Built
    roof: Region
    before: dict[Cell, BlockState]


def trimmed(build: str, region: Region = SHELL, *, overhang: int = 1) -> Trimmed:
    place = shelled(region)
    if build in ("odd", "even"):
        roof = gable_roof(place.b, region, ROOF, overhang=overhang, ends=WALL)
    elif build == "hip":
        roof = hip_roof(place.b, region, ROOF, overhang=overhang)
    elif build == "shed":
        roof = shed_roof(place.b, region, ROOF, fall=Direction.SOUTH, overhang=overhang, ends=WALL)
    else:
        roof = flat_roof(place.b, region, DECK, overhang=overhang)
    place = Built(place.grid, place.b, len(place.grid.events))
    return Trimmed(place, roof, placed(place.grid))


def stairs_on(before: dict[Cell, BlockState], columns: set[tuple[int, int]]) -> set[Cell]:
    return {
        cell
        for cell, state in before.items()
        if (cell.x, cell.z) in columns and family(state) is ShapeFamily.STAIRS
    }


def tops_of(before: dict[Cell, BlockState], roof: Region) -> dict[tuple[int, int], int]:
    tops: dict[tuple[int, int], int] = {}
    for cell in before:
        if cell in roof:
            tops[(cell.x, cell.z)] = max(tops.get((cell.x, cell.z), cell.y), cell.y)
    return tops


def test_an_odd_gable_gets_verges_fascias_and_a_re_laid_ridge_line() -> None:
    built = trimmed("odd")
    roof, before = built.roof, built.before
    verge_columns = {
        (x, z) for x in (roof.min.x, roof.max.x) for z in range(roof.min.z, roof.max.z + 1)
    }
    eave_columns = {
        (x, z) for z in (roof.min.z, roof.max.z) for x in range(roof.min.x, roof.max.x + 1)
    }
    ridge = {cell for cell, state in before.items() if state.name == BlockState("oak_slab").name}

    returned = roof_trim(built.place.b, roof, TRIM)

    cells = placed(built.place.grid)
    verges = stairs_on(before, verge_columns)
    fascias = {Cell(x, roof.min.y - 1, z) for x, z in eave_columns}
    assert written(built.place) == verges | fascias | ridge
    for cell in verges:
        assert cells[cell].name == BlockState("dark_oak_stairs").name
        assert cells[cell].get("facing") == before[cell].get("facing")
        assert cells[cell].get("half") == before[cell].get("half")
    for cell in fascias:
        assert cells[cell] == BlockState.parse("dark_oak_slab[type=top]")
    for cell in ridge:
        assert cells[cell].name == BlockState("dark_oak_slab").name
        assert cells[cell].get("type") in (None, "bottom")
    assert returned == Region.corners(
        (roof.min.x, roof.min.y - 1, roof.min.z), (roof.max.x, roof.max.y + 1, roof.max.z)
    )
    assert all(labels(built.place)[cell] == "roof_trim" for cell in written(built.place))


def test_an_even_gable_gets_a_cap_one_course_over_both_top_courses() -> None:
    built = trimmed("even", EVEN)
    roof, before = built.roof, built.before
    tops = tops_of(before, roof)
    peak = {column for column, y in tops.items() if y == roof.max.y}

    roof_trim(built.place.b, roof, TRIM, verge=False, fascia=False)

    cells = placed(built.place.grid)
    assert len({z for _, z in peak}) == 2
    assert written(built.place) == {Cell(x, roof.max.y + 1, z) for x, z in peak}
    assert all(
        cells[cell].name == BlockState("dark_oak_slab").name for cell in written(built.place)
    )
    assert all(cells[cell] == before[cell] for cell in before)


def test_a_hip_gets_four_fascias_no_verge_and_a_trim_peak() -> None:
    built = trimmed("hip", SQUARE)
    roof, before = built.roof, built.before
    edge = {
        (x, z)
        for x in range(roof.min.x, roof.max.x + 1)
        for z in range(roof.min.z, roof.max.z + 1)
        if x in (roof.min.x, roof.max.x) or z in (roof.min.z, roof.max.z)
    }
    peak = {cell for cell in before if cell in roof and cell.y == roof.max.y}

    roof_trim(built.place.b, roof, TRIM)

    cells = placed(built.place.grid)
    fascias = {Cell(x, roof.min.y - 1, z) for x, z in edge}
    assert written(built.place) == fascias | peak
    assert len(peak) == 1
    assert all(cells[cell] == BlockState.parse("dark_oak_slab[type=top]") for cell in fascias)
    assert all(cells[cell].name == BlockState("dark_oak_slab").name for cell in peak)
    assert all(cells[cell] == before[cell] for cell in before if cell not in peak)


def test_a_shed_gets_a_low_fascia_two_verges_and_a_cap_on_its_high_edge() -> None:
    built = trimmed("shed", SQUARE)
    roof, before = built.roof, built.before
    side_columns = {
        (x, z) for x in (roof.min.x, roof.max.x) for z in range(roof.min.z, roof.max.z + 1)
    }
    verges = stairs_on(before, side_columns)
    low_fascia = {Cell(x, roof.min.y - 1, roof.max.z) for x in range(roof.min.x, roof.max.x + 1)}
    cap = {Cell(x, roof.max.y + 1, roof.min.z) for x in range(roof.min.x, roof.max.x + 1)}

    roof_trim(built.place.b, roof, TRIM)

    cells = placed(built.place.grid)
    assert written(built.place) == verges | low_fascia | cap
    assert all(cells[cell].name == BlockState("dark_oak_stairs").name for cell in verges)
    assert all(cells[cell] == BlockState.parse("dark_oak_slab[type=top]") for cell in low_fascia)
    assert all(cells[cell].name == BlockState("dark_oak_slab").name for cell in cap)


def test_a_flat_roof_gets_four_fascias_and_no_ridge() -> None:
    built = trimmed("flat", SQUARE)
    roof, before = built.roof, built.before
    edge = {
        (x, z)
        for x in range(roof.min.x, roof.max.x + 1)
        for z in range(roof.min.z, roof.max.z + 1)
        if x in (roof.min.x, roof.max.x) or z in (roof.min.z, roof.max.z)
    }

    roof_trim(built.place.b, roof, TRIM)

    assert written(built.place) == {Cell(x, roof.min.y - 1, z) for x, z in edge}
    assert all(placed(built.place.grid)[cell] == before[cell] for cell in before)


def test_a_gable_with_no_overhang_gets_no_fascia_because_the_wall_is_there() -> None:
    built = trimmed("odd", overhang=0)
    roof = built.roof

    roof_trim(built.place.b, roof, TRIM, verge=False, ridge=False)

    assert not written(built.place)


@pytest.mark.parametrize("flag", ["verge", "fascia", "ridge"])
def test_each_flag_switches_its_own_part_off(flag: str) -> None:
    whole = trimmed("odd")
    partial = trimmed("odd")
    roof = whole.roof

    roof_trim(whole.place.b, roof, TRIM)
    roof_trim(partial.place.b, roof, TRIM, **{flag: False})

    missing = written(whole.place) - written(partial.place)
    assert missing
    assert written(partial.place) < written(whole.place)
    if flag == "fascia":
        assert all(cell.y == roof.min.y - 1 for cell in missing)
    elif flag == "ridge":
        assert all(cell.y == roof.max.y for cell in missing)
    else:
        assert all(cell.x in (roof.min.x, roof.max.x) for cell in missing)


def test_all_three_parts_off_is_refused() -> None:
    built = trimmed("odd")

    with pytest.raises(BadRoof) as caught:
        roof_trim(built.place.b, built.roof, TRIM, verge=False, fascia=False, ridge=False)

    assert "no trim at all" in str(caught.value)


def test_a_trim_over_an_empty_region_is_refused_naming_the_region() -> None:
    place = shelled()
    empty = Region.corners((0, 20, 0), (5, 22, 5))

    with pytest.raises(BadRoof) as caught:
        roof_trim(place.b, empty, TRIM)

    assert str(empty.size) in str(caught.value)


class Stack(NamedTuple):
    region: Region
    firebox: Direction | None
    hearth: int | None


STRADDLING: Final = Stack(Region.corners((12, 0, 2), (14, 12, 4)), Direction.WEST, 1)
FREE: Final = Stack(Region.corners((20, 0, 0), (21, 8, 1)), None, None)
WIDE: Final = Stack(Region.corners((20, 0, 0), (23, 12, 2)), Direction.NORTH, 2)
BELOW: Final = Stack(Region.corners((-8, -9, -27), (-6, 3, -25)), Direction.EAST, -8)
STACKS: Final = (STRADDLING, FREE, WIDE, BELOW)
BATTER: Final = 2


class StackParts(NamedTuple):
    base: set[Cell]
    shaft: set[Cell]
    drip: set[Cell]
    pot: set[Cell]
    flue: set[Cell]
    cavity: set[Cell]
    hearthstone: set[Cell]
    back: set[Cell]
    fire: Cell | None
    box: Region

    def solid(self) -> set[Cell]:
        return (self.base | self.shaft | self.drip | self.pot) - self.flue - self.cavity


def ring(low: Cell, high: Cell) -> set[Cell]:
    return {
        cell
        for cell in Region.corners(low, high).cells()
        if cell.x in (low.x, high.x) or cell.z in (low.z, high.z)
    }


def stack_parts(stack: Stack, batter: int = BATTER) -> StackParts:
    """The plan's table for a chimney, as set arithmetic over the stack's box."""
    region, firebox, hearth = stack
    lo, hi = region.min, region.max
    dx, _, dz = (0, 0, 0) if firebox is None else firebox.step
    base: set[Cell] = set()
    for k in range(batter):
        grow = batter - k
        low = Cell(lo.x - (0 if dx < 0 else grow), lo.y + k, lo.z - (0 if dz < 0 else grow))
        high = Cell(hi.x + (0 if dx > 0 else grow), lo.y + k, hi.z + (0 if dz > 0 else grow))
        base |= set(Region.corners(low, high).cells())
    shaft = set(Region.corners(lo, Cell(hi.x, hi.y - 1, hi.z)).cells())
    drip = ring(Cell(lo.x - 1, hi.y - 2, lo.z - 1), Cell(hi.x + 1, hi.y - 2, hi.z + 1))
    pot = ring(Cell(lo.x, hi.y, lo.z), Cell(hi.x, hi.y, hi.z))
    cavity: set[Cell] = set()
    hearthstone: set[Cell] = set()
    back: set[Cell] = set()
    fire = None
    flue_bottom = lo.y + batter + 1
    if firebox is not None and hearth is not None:
        ix, iz = -dx, -dz
        run = sorted(cell for cell in region.face(firebox).cells() if cell.y == lo.y)[1:-1]
        for y in (hearth, hearth + 1):
            for cell in run:
                for step in (0, 1):
                    cavity.add(Cell(cell.x + ix * step, y, cell.z + iz * step))
                back.add(Cell(cell.x + ix * 2, y, cell.z + iz * 2))
        hearthstone = {Cell(cell.x, hearth - 1, cell.z) for cell in cavity}
        inner = [Cell(cell.x + ix, hearth, cell.z + iz) for cell in run]
        fire = Cell((inner[0].x + inner[-1].x) // 2, hearth, (inner[0].z + inner[-1].z) // 2)
        flue_bottom = hearth + 2
    flue: set[Cell] = set()
    if region.width >= 3 and region.length >= 3:
        flue = set(
            Region.corners(
                Cell(lo.x + 1, flue_bottom, lo.z + 1), Cell(hi.x - 1, hi.y, hi.z - 1)
            ).cells()
        )
    grown = max(batter, 1)
    box = Region.corners((lo.x - grown, lo.y, lo.z - grown), (hi.x + grown, hi.y, hi.z + grown))
    return StackParts(base, shaft, drip, pot, flue, cavity, hearthstone, back, fire, box)


def stacked(stack: Stack, *, flue: bool = True) -> tuple[Built, Region]:
    place, _ = roofed(NEGATIVE if stack is BELOW else SHELL)
    returned = chimney(
        place.b, stack.region, STACK, firebox=stack.firebox, hearth=stack.hearth, flue=flue
    )
    return place, returned


@pytest.mark.parametrize("stack", STACKS, ids=("straddling", "free", "wide", "below"))
def test_a_chimney_is_the_stack_the_table_describes_and_nothing_else(stack: Stack) -> None:
    expected = stack_parts(stack)

    place, returned = stacked(stack)

    cells = placed(place.grid)
    inside = {cell for cell in written(place) if cell in cells}
    assert inside == expected.solid() | expected.hearthstone | expected.back | (
        {expected.fire} if expected.fire else set()
    )
    for cell in (expected.flue | expected.cavity) - {expected.fire}:
        assert cell not in cells, cell
    assert returned == expected.box
    assert all(cell in returned for cell in written(place))
    names = {role: STACK.blocks(role)[0].name for role in Role}
    assert all(
        cells[cell].name == names[Role.PRIMARY]
        for cell in expected.solid()
        - expected.drip
        - expected.pot
        - expected.hearthstone
        - expected.back
    )
    assert all(cells[cell].name == names[Role.TRIM] for cell in expected.drip)
    assert all(cells[cell].name == names[Role.ACCENT] for cell in expected.pot)
    assert all(
        cells[cell].name == names[Role.SECONDARY] for cell in expected.hearthstone | expected.back
    )
    if expected.fire is not None:
        assert cells[expected.fire].name == BlockState(FIRE).name
        assert labels(place)[expected.fire] == "light"


def test_a_stack_under_three_across_is_solid_with_no_flue() -> None:
    expected = stack_parts(FREE)

    place, _ = stacked(FREE)

    assert not expected.flue
    assert all(cell in place.grid for cell in expected.shaft)
    assert expected.pot == {
        cell for cell in placed(place.grid) if cell.y == FREE.region.max.y and cell in FREE.region
    }


def test_the_base_grows_away_from_the_firebox_and_never_into_the_room() -> None:
    place, _ = stacked(STRADDLING)
    region = STRADDLING.region

    for cell in written(place):
        if cell.y < region.min.y + BATTER:
            assert cell.x >= region.min.x, cell
    base = {cell for cell in written(place) if cell.y == region.min.y and cell in place.grid}
    assert Cell(region.max.x + BATTER, region.min.y, region.min.z) in base
    assert Cell(region.min.x, region.min.y, region.min.z - BATTER) in base


def test_the_jambs_beside_the_firebox_are_solid_where_the_cottage_left_them_open() -> None:
    place, _ = stacked(STRADDLING)
    region, hearth = STRADDLING.region, STRADDLING.hearth
    assert hearth is not None

    for y in (hearth, hearth + 1):
        for z in (region.min.z, region.max.z):
            assert Cell(region.min.x, y, z) in place.grid
            assert Cell(region.min.x + 1, y, z) in place.grid
    assert Cell(region.min.x, hearth, region.min.z + 1) not in place.grid


def test_a_chimneys_flue_and_firebox_carry_its_name_and_the_rest_their_primitives() -> None:
    place, _ = stacked(STRADDLING)

    assert set(labels(place).values()) == {"box", "walls", "floor", "light", "chimney"}
    carved = {
        cell
        for cell, label in labels(place).items()
        if label == "chimney" and cell not in placed(place.grid)
    }
    assert carved


def test_a_chimney_without_a_fire_lights_nothing() -> None:
    place = shelled()
    region = STRADDLING.region

    chimney(place.b, region, STACK, firebox=Direction.WEST, hearth=1, fire=None)

    assert "light" not in set(labels(place).values())


@pytest.mark.parametrize(
    ("stack", "batter", "named"),
    [
        (Stack(Region.corners((12, 0, 2), (12, 12, 4)), None, None), 2, "1 by 3"),
        (STRADDLING, -1, "-1"),
        (Stack(Region.corners((12, 0, 2), (14, 4, 4)), None, None), 2, "5 tall"),
        (Stack(STRADDLING.region, Direction.UP, 1), 2, "up"),
        (Stack(STRADDLING.region, Direction.WEST, None), 2, "go together"),
        (Stack(STRADDLING.region, None, 1), 2, "go together"),
        (Stack(Region.corners((12, 0, 2), (14, 12, 3)), Direction.WEST, 1), 2, "runs 2"),
        (Stack(Region.corners((12, 0, 2), (13, 12, 4)), Direction.WEST, 1), 2, "one is 2"),
        (Stack(STRADDLING.region, Direction.WEST, 0), 2, "it is 0"),
        (Stack(STRADDLING.region, Direction.WEST, 8), 2, "it is 8"),
    ],
)
def test_a_stack_a_firebox_or_a_hearth_that_cannot_carry_a_chimney_is_refused_naming_it(
    stack: Stack, batter: int, named: str
) -> None:
    place = shelled()

    with pytest.raises(BadChimney) as caught:
        chimney(
            place.b, stack.region, STACK, batter=batter, firebox=stack.firebox, hearth=stack.hearth
        )

    assert named in str(caught.value)


def test_the_technique_hides_the_early_cottage_authors_eleven_call_stack() -> None:
    """The author's stack over the same box: every cell the author's calls left solid is solid
    here, every cell the technique carves the author carved too, and the only cells the author
    carved that the technique leaves solid are the jambs, which is what closed the firebox to the
    outside at its flanks."""
    theirs = shelled(cottage_early.SHELL)
    ours = shelled(cottage_early.SHELL)
    stack = Region.corners((-2, cottage_early.GRADE, 3), (0, 15, 5))
    equivalent = MaterialSet.of(
        cottage_early.RUBBLE,
        secondary="stone_bricks",
        trim="cobblestone_slab",
        accent="mossy_cobblestone_wall",
    )

    cottage_early.chimney(theirs.b)
    chimney(ours.b, stack, equivalent, firebox=Direction.EAST, hearth=cottage_early.SILL)

    their_cells, our_cells = placed(theirs.grid), placed(ours.grid)
    their_box = {cell for cell in stack.outset(1, y=0).cells()}
    assert all(cell in our_cells for cell in their_cells if cell in their_box), set(
        their_cells
    ) & their_box - set(our_cells)
    carved = {cell for cell in stack.cells() if cell not in our_cells}
    assert all(cell not in their_cells for cell in carved)
    left_solid = {cell for cell in stack.cells() if cell not in their_cells and cell in our_cells}
    jambs = {
        Cell(x, y, z)
        for x in (-1, 0)
        for y in (cottage_early.SILL, cottage_early.SILL + 1)
        for z in (3, 5)
    }
    second_flue_column = {Cell(-1, y, 3) for y in range(cottage_early.SILL + 2, 15)}
    assert left_solid == jambs | second_flue_column
    assert our_cells[Cell(-1, cottage_early.SILL, 4)].name == BlockState(FIRE).name
    assert their_cells[Cell(-1, cottage_early.SILL, 4)].name == BlockState(FIRE).name


DEEP: Final = Region.sized((0, 0, 0), width=7, height=5, length=13)
GLASS: Final = "glass_pane"
CHEEK: Final = "cobblestone"


class Dormer(NamedTuple):
    shell: Region
    build: str
    face: Region
    outward: Direction
    glazing: str | None = GLASS
    overhang: int = 1


DORMERS: Final = (
    Dormer(SHELL, "gable", Region.corners((5, 6, 7), (7, 7, 7)), Direction.SOUTH),
    Dormer(SHELL, "gable", Region.corners((5, 6, 7), (7, 6, 7)), Direction.SOUTH, None),
    Dormer(SHELL, "gable", Region.corners((4, 6, 7), (8, 6, 7)), Direction.SOUTH, overhang=0),
    Dormer(SHELL, "gable", Region.corners((5, 7, 6), (7, 7, 6)), Direction.SOUTH),
    Dormer(SHELL, "gable", Region.corners((5, 6, -1), (7, 7, -1)), Direction.NORTH),
    Dormer(DEEP, "gable", Region.corners((7, 6, 5), (7, 7, 7)), Direction.EAST),
    Dormer(SQUARE, "hip", Region.corners((2, 5, 7), (4, 5, 7)), Direction.SOUTH),
    Dormer(NEGATIVE, "gable", Region.corners((-15, -3, -23), (-13, -2, -23)), Direction.SOUTH),
)
"""Three wide and two tall on the south eave, one tall and blind, five wide with no overhang,
one course in, on the north slope, on an east slope of a ridge running north to south, on a
hip, and below the origin. Every other width and height the plan names runs off a five-tall
shell's roof, which the refusal case covers."""


def inward(cell: Cell, outward: Direction, steps: int) -> Cell:
    return out(cell, outward, -steps)


def heights_of(before: dict[Cell, BlockState]) -> dict[tuple[int, int], int]:
    tops: dict[tuple[int, int], int] = {}
    for cell in before:
        tops[(cell.x, cell.z)] = max(tops.get((cell.x, cell.z), cell.y), cell.y)
    return tops


class DormerParts(NamedTuple):
    face: set[Cell]
    light: set[Cell]
    gable_end: set[Cell]
    cheeks: set[Cell]
    cut: set[Cell]
    skin: dict[Cell, str | None]
    """Every dormer skin cell and the facing its stair carries, None on the ridge column."""
    meeting: dict[Cell, bool]
    """The kept main cell each run position's scan stopped at, and whether that position is the
    ridge column, whose meeting cell faces a slab and stays straight."""
    box: Region


def dormer_parts(case: Dormer, before: dict[Cell, BlockState]) -> DormerParts:
    """The plan's table, with a step on `outward`: the front face and its light, a gable end
    rising to each column's crest, cheeks from above the main skin to the face's top, the main
    skin cut between the cheeks while it sits under the crest, and a skin cell at the crest from
    the overhang inward until the main skin reaches it."""
    region, outward, overhang = case.face, case.outward, case.overhang
    tops = heights_of(before)
    run = sorted(cell for cell in region.cells() if cell.y == region.min.y)
    lo, hi = run[0], run[-1]
    base, top = region.min.y, region.max.y
    half = len(run) // 2
    ridge = top + 1 + half
    along_x = outward in (Direction.NORTH, Direction.SOUTH)

    def under(cell: Cell, k: int) -> int | None:
        moved = inward(cell, outward, k)
        found = tops.get((moved.x, moved.z))
        return found if found is not None and found >= base - 1 else None

    face = set(region.cells())
    light = {cell for cell in face if (cell.x, cell.z) not in {(lo.x, lo.z), (hi.x, hi.z)}}
    gable_end: set[Cell] = set()
    cheeks: set[Cell] = set()
    cut: set[Cell] = set()
    skin: dict[Cell, str | None] = {}
    meeting: dict[Cell, bool] = {}
    deepest = 0
    for index, cell in enumerate(run):
        crest = top + 1 + min(index, len(run) - 1 - index)
        gable_end |= {Cell(cell.x, y, cell.z) for y in range(top + 1, crest)}
        k = 1
        while True:
            found = under(cell, k)
            assert found is not None, "the spread only holds dormers the roof can carry"
            if found >= crest:
                meeting[inward(Cell(cell.x, found, cell.z), outward, k)] = index * 2 == len(run) - 1
                break
            if cell in (lo, hi):
                cheeks |= {
                    inward(Cell(cell.x, y, cell.z), outward, k) for y in range(found + 1, top + 1)
                }
            else:
                cut.add(inward(Cell(cell.x, found, cell.z), outward, k))
            deepest = max(deepest, k)
            k += 1
        if index * 2 == len(run) - 1:
            facing = None
        elif along_x:
            facing = "east" if index * 2 < len(run) - 1 else "west"
        else:
            facing = "south" if index * 2 < len(run) - 1 else "north"
        for step in range(-overhang, k):
            skin[inward(Cell(cell.x, crest, cell.z), outward, step)] = facing
    box = Region.corners(
        out(Cell(lo.x, base, lo.z), outward, overhang),
        inward(Cell(hi.x, ridge, hi.z), outward, deepest),
    )
    return DormerParts(face, light, gable_end, cheeks, cut, skin, meeting, box)


def roofed_for(case: Dormer) -> tuple[Built, Region]:
    place = shelled(case.shell)
    if case.build == "hip":
        roof = hip_roof(place.b, case.shell, ROOF)
    else:
        roof = gable_roof(place.b, case.shell, ROOF, ends=WALL)
    return Built(place.grid, place.b, len(place.grid.events)), roof


def dormered(case: Dormer) -> tuple[Built, dict[Cell, BlockState], DormerParts, Region]:
    place, _ = roofed_for(case)
    before = placed(place.grid)
    expected = dormer_parts(case, before)
    returned = dormer(
        place.b,
        case.face,
        ROOF,
        outward=case.outward,
        walls=CHEEK,
        glazing=case.glazing,
        overhang=case.overhang,
    )
    return place, before, expected, returned


def dormer_id(case: Dormer) -> str:
    return f"{case.build}-{case.outward}-{case.face.width}x{case.face.height}"


@pytest.mark.parametrize("case", DORMERS, ids=dormer_id)
def test_a_dormer_puts_every_part_at_its_cell_and_cuts_the_roof_behind_its_face(
    case: Dormer,
) -> None:
    place, before, expected, returned = dormered(case)

    cells = placed(place.grid)
    light: set[Cell] = expected.light if case.glazing is not None else set()
    assert written(place) == (
        expected.face | expected.gable_end | expected.cheeks | expected.cut | set(expected.skin)
    )
    assert all(cells[cell] == BlockState(CHEEK) for cell in expected.face - light)
    assert all(cells[cell] == BlockState(GLASS) for cell in light)
    assert all(cells[cell] == BlockState(CHEEK) for cell in expected.gable_end | expected.cheeks)
    assert expected.cut
    assert all(cell not in cells and cell in before for cell in expected.cut)
    assert set(before) - set(cells) == expected.cut
    for cell, facing in expected.skin.items():
        if facing is None:
            assert cells[cell].name == BlockState("oak_slab").name, cell
        else:
            assert family(cells[cell]) is ShapeFamily.STAIRS, cell
            assert cells[cell].get("facing") == facing, cell
            assert cells[cell].get("half") == "bottom", cell
    assert returned == expected.box
    assert all(cell in returned for cell in written(place))


@pytest.mark.parametrize("case", DORMERS, ids=dormer_id)
def test_every_dormer_skin_cell_stands_strictly_above_the_main_skin_and_meetings_are_kept(
    case: Dormer,
) -> None:
    place, before, expected, _ = dormered(case)

    tops = heights_of(before)
    cells = placed(place.grid)
    for cell in expected.skin:
        main = tops.get((cell.x, cell.z))
        assert main is None or cell.y > main, cell
    assert expected.meeting
    for cell in expected.meeting:
        assert cells[cell] == before[cell], cell
        assert cell.y >= case.face.max.y + 1, cell


@pytest.mark.parametrize("case", DORMERS, ids=dormer_id)
def test_after_finalize_the_valley_is_inner_shaped_and_no_other_stair_changed(
    case: Dormer,
) -> None:
    alone, _ = roofed_for(case)
    place, _, expected, _ = dormered(case)

    plain = finalize(alone.grid)
    settled = finalize(place.grid)

    valley = {cell for cell, centre in expected.meeting.items() if not centre}
    assert valley
    for cell in valley:
        assert settled.get_block(*cell).get("shape") in ("inner_left", "inner_right"), cell
    for cell, state in settled.blocks():
        if family(state) is not ShapeFamily.STAIRS or cell in valley:
            continue
        was = plain.get_block(*cell)
        expected_shape = was.get("shape") if family(was) is ShapeFamily.STAIRS else "straight"
        assert state.get("shape") == expected_shape, cell


def test_roof_coverage_and_floating_blocks_are_clean_under_a_dormered_gable() -> None:
    """The cut alone opens the room to the sky, which the lint check sees; the dormer's own
    roof closes it again, and nothing it wrote is detached from the building."""
    case = DORMERS[0]
    holed, _ = roofed_for(case)
    place, _, expected, _ = dormered(case)
    for cell in expected.cut:
        holed.b.set_block(cell.x, cell.y, cell.z, "air")

    opened = lint_build(finalize(holed.grid))
    closed = lint_build(finalize(place.grid))

    assert opened.check(CheckName.ROOF_COVERAGE).count > 0
    assert closed.check(CheckName.ROOF_COVERAGE).count == 0
    assert closed.check(CheckName.FLOATING_BLOCKS).count == 0


def test_a_face_that_does_not_stand_one_above_the_skin_is_refused_naming_the_course() -> None:
    place, _ = roofed_for(DORMERS[0])
    face = Region.corners((5, 7, 7), (7, 8, 7))

    with pytest.raises(BadRoof) as caught:
        dormer(place.b, face, ROOF, outward=Direction.SOUTH, walls=CHEEK)

    assert "start the face at 6" in str(caught.value)


@pytest.mark.parametrize(
    ("face", "named"),
    [
        (Region.corners((5, 6, 7), (6, 7, 7)), "this face is 2"),
        (Region.corners((4, 6, 7), (8, 7, 7)), "runs off the roof"),
        (Region.corners((5, 7, 6), (7, 8, 6)), "runs off the roof"),
    ],
)
def test_a_dormer_too_narrow_or_too_tall_for_its_roof_is_refused_naming_it(
    face: Region, named: str
) -> None:
    place, _ = roofed_for(DORMERS[0])

    with pytest.raises(BadRoof) as caught:
        dormer(place.b, face, ROOF, outward=Direction.SOUTH, walls=CHEEK)

    assert named in str(caught.value)


def test_a_dormer_overhang_below_nought_is_refused_naming_the_value() -> None:
    place, _ = roofed_for(DORMERS[0])

    with pytest.raises(BadRoof) as caught:
        dormer(place.b, DORMERS[0].face, ROOF, outward=Direction.SOUTH, walls=CHEEK, overhang=-1)

    assert "-1" in str(caught.value)


def test_a_dormer_region_thick_on_the_outward_axis_is_refused_naming_the_size() -> None:
    place, _ = roofed_for(DORMERS[0])
    thick = Region.corners((5, 6, 6), (7, 7, 7))

    with pytest.raises(BadRoof) as caught:
        dormer(place.b, thick, ROOF, outward=Direction.SOUTH, walls=CHEEK)

    assert str(thick.size) in str(caught.value)


DORMER_FOOTPRINT: Final = Region.sized((0, 0, 0), width=9, height=1, length=7)
DORMER_T1_CORNER: Final = Cell(2856, GROUND_Y, 1000)
DORMER_T2_CORNER: Final = Cell(2920, GROUND_Y, 1000)
T1_CORNER: Final = Cell(2984, GROUND_Y, 1000)
T2_CORNER: Final = Cell(3048, GROUND_Y, 1000)


def dormered_roof() -> Grid:
    """A gable over a 9 by 7 footprint with a three-wide dormer on its south slope, two tall so
    its ridge runs into the main ridge line: the valley, the ridge junction and a pane between
    two cheeks, which is the neighbour set no earlier case has pasted. No house under it: the
    stair shape rule reads only cells at the same height and the same half."""
    grid = Grid()
    b = BuildContext(grid, random.Random(SEED), default_registry())
    gable_roof(b, DORMER_FOOTPRINT, ROOF)
    dormer(b, Region.corners((3, 2, 7), (5, 3, 7)), ROOF, outward=Direction.SOUTH, walls=CHEEK)
    return grid


@pytest.mark.paste
def test_t1_a_pasted_dormer_reads_back_as_written(paste_session: PasteSession) -> None:
    settled = finalize(dormered_roof())
    bounds = settled.bounds()
    assert bounds is not None

    read = paste_session.paste(settled, DORMER_T1_CORNER, "techniques-dormer")

    assert read.data_version == DATA_VERSION
    assert read.size == Size(*bounds.size)
    assert read.blocks == relative_cells(settled)


@pytest.mark.paste
def test_t2_the_game_shapes_a_placed_dormer_valley_as_the_finalizer_does(
    paste_session: PasteSession,
) -> None:
    grid = dormered_roof()

    read = paste_session.place(grid, DORMER_T2_CORNER, "techniques-dormer-placed")

    assert read.data_version == DATA_VERSION
    assert mismatches(read.blocks, relative_cells(finalize(grid))) == []


def bare_chimney() -> Grid:
    """A 3 by 3 brick stack alone: a slab drip, a brick-wall pot ring on a stone ring around an
    open flue, and a campfire in the firebox, which is the neighbour set no earlier case has
    pasted. No house under it: the wall connection rule reads only the ring's own neighbours."""
    grid = Grid()
    b = BuildContext(grid, random.Random(SEED), default_registry())
    chimney(b, Region.corners((0, 0, 0), (2, 9, 2)), STACK, firebox=Direction.WEST, hearth=1)
    return grid


@pytest.mark.paste
def test_t1_a_pasted_chimney_reads_back_as_written(paste_session: PasteSession) -> None:
    settled = finalize(bare_chimney())
    bounds = settled.bounds()
    assert bounds is not None

    read = paste_session.paste(settled, T1_CORNER, "techniques-chimney")

    assert read.data_version == DATA_VERSION
    assert read.size == Size(*bounds.size)
    assert read.blocks == relative_cells(settled)


@pytest.mark.paste
def test_t2_the_game_connects_a_placed_pot_ring_as_the_finalizer_does(
    paste_session: PasteSession,
) -> None:
    grid = bare_chimney()

    read = paste_session.place(grid, T2_CORNER, "techniques-chimney-placed")

    assert read.data_version == DATA_VERSION
    assert mismatches(read.blocks, relative_cells(finalize(grid))) == []


def test_the_four_techniques_are_exported_from_the_api_under_their_own_names() -> None:
    for name in ("lean_to", "roof_trim", "chimney", "dormer"):
        assert name in api.__all__
        assert getattr(api, name).__name__ == name
        assert api.entry(name).kind is api.Kind.TECHNIQUE
    assert "BadChimney" in api.__all__


HOUSE_DECK: Final = Region.sized((0, 0, 0), width=13, height=1, length=9)
HOUSE_SHELL: Final = Region.sized((0, 1, 0), width=13, height=5, length=9)
FLUED_STACK: Final = Region.corners((11, 0, 2), (13, 16, 6))
"""A stack straddling the east wall whose firebox run is five, so the flue carves columns of
the room that the fire does not stand in. The gate author's two columns, exactly."""

OUTSHOT_GROUND: Final = Region.corners((0, 0, 9), (12, 0, 12))
OUTSHOT_PLINTH: Final = Region.corners((0, 1, 9), (12, 2, 11))
"""The outshot filled solid to one course under the plate, so what the plate closes is a pocket
one course high: the woodstore the gate author could not read out of three findings at once."""


def housed() -> Built:
    """A little house that lints clean but for its own flat walls: floor, walls, a door with a
    step, a light and a gable roof. The base every lint-goes-quiet pair here is measured from."""
    grid = Grid()
    b = BuildContext(grid, random.Random(SEED), default_registry())
    floor(b, HOUSE_DECK, WALL)
    api.walls(b, HOUSE_SHELL, WALL)
    api.door(b, (6, 1, 0), Direction.NORTH)
    b.set_block(6, 0, -1, WALL)
    api.light(b, (3, 1, 3), "lantern")
    gable_roof(b, HOUSE_SHELL, ROOF, ends=WALL)
    return Built(grid, b, len(grid.events))


def linted(place: Built) -> dict[str, int]:
    """Every check that is not clean, by name, so a pair reads as what went quiet."""
    report = lint_build(finalize(place.grid), events=place.grid.events)
    return {check.name.value: check.count for check in report.checks if not check.clean}


@pytest.mark.parametrize("stack", STACKS, ids=("straddling", "free", "wide", "below"))
def test_flue_false_leaves_the_shaft_solid_where_a_flue_carves_it(stack: Stack) -> None:
    expected = stack_parts(stack)

    shaft = expected.flue & (expected.shaft - expected.cavity)

    carved, _ = stacked(stack)
    solid, _ = stacked(stack, flue=False)

    for cell in shaft:
        assert cell not in carved.grid, cell
        assert cell in solid.grid, cell
    assert set(placed(solid.grid)) - set(placed(carved.grid)) == shaft


def test_a_stack_with_a_flue_reports_the_room_open_to_the_sky_and_one_without_does_not() -> None:
    """The finding the chimney used to ship with. The firebox cavity belongs to the room, the
    flue is open at the pot, and nothing in the docstring used to say so."""
    open_flue = housed()
    chimney(open_flue.b, FLUED_STACK, STACK, firebox=Direction.WEST, hearth=1)
    solid = housed()
    chimney(solid.b, FLUED_STACK, STACK, firebox=Direction.WEST, hearth=1, flue=False)

    assert linted(open_flue).get(CheckName.ROOF_COVERAGE.value) == 2
    assert CheckName.ROOF_COVERAGE.value not in linted(solid)


@pytest.mark.parametrize("outward", HORIZONTAL, ids=str)
@pytest.mark.parametrize("depth", DEPTHS)
def test_plate_false_stands_the_posts_and_lays_no_beam(outward: Direction, depth: int) -> None:
    face = SHELL.face(outward)
    expected = lean_parts(face, outward, depth, 1)
    place, _ = roofed()

    lean_to(place.b, face, LEAN, outward=outward, depth=depth, posts=POST, plate=False)

    written_cells = written(place)
    assert written_cells == expected.stairs | expected.slabs | expected.posts
    assert not written_cells & (expected.plate - expected.posts)
    assert "beam" not in set(labels(place).values())


def test_a_plate_that_closes_a_pocket_fires_three_checks_and_plate_false_fires_none() -> None:
    """The woodstore. One enclosed course reads as a whole storey, so `unreachable_levels`,
    `sealed_rooms` and `unlit_rooms` all fire and none of the three says "your shed"."""
    named = (
        CheckName.UNREACHABLE_LEVELS.value,
        CheckName.SEALED_ROOMS.value,
        CheckName.UNLIT_ROOMS.value,
    )

    def store(plate: bool) -> dict[str, int]:
        place = housed()
        floor(place.b, OUTSHOT_GROUND, WALL)
        api.box(place.b, OUTSHOT_PLINTH, WALL)
        lean_to(
            place.b,
            HOUSE_SHELL.face(Direction.SOUTH),
            LEAN,
            outward=Direction.SOUTH,
            depth=3,
            posts=POST,
            plate=plate,
            ends=END,
        )
        return linted(place)

    sealed, open_fronted = store(plate=True), store(plate=False)

    assert all(sealed.get(name) == 1 for name in named), sealed
    assert not any(name in open_fronted for name in named), open_fronted
