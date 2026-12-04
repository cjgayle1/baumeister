"""A watchtower: a 9x9 stone shaft of three storeys under a jettied timber lookout with a steep
hip roof, climbed by a square spiral stair winding round a dark oak newel."""

from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
    Region,
    Role,
    RoofPlan,
    apron,
    beam,
    box,
    door,
    floor,
    frame,
    framed_opening,
    furnish,
    hip_roof,
    lean_to,
    light,
    pillar,
    place,
    plinth,
    quoins,
    replace,
    roof_trim,
    stair_run,
    wall_relief,
    walls,
    weather,
)
from baumeister.blueprint import BuildContext
from baumeister.style import Part, default_style

API_VERSION = 1

STYLE = default_style()
WALL = STYLE.materials(Part.WALL)
ROOF = STYLE.materials(Part.ROOF)
TRIM = STYLE.materials(Part.TRIM)
PLINTH = STYLE.materials(Part.PLINTH)
FLOOR = STYLE.materials(Part.FLOOR)
FRAME = STYLE.materials(Part.FRAME)
GROUND = STYLE.materials(Part.GROUND)

LEAN_ROOF = MaterialSet.of("spruce_stairs", secondary="dark_oak_slab")
# The roof table's 5:2 spruce to dark oak, laid on purpose: a spruce field, dark oak along the
# eave course and up the four hips.
FIELD = MaterialSet.of("spruce_stairs", secondary=[("spruce_planks", 3), ("dark_oak_planks", 1)],
                      trim="dark_oak_slab", accent="moss_block")
LOOKOUT_FRAME = MaterialSet.of(FRAME, secondary="dark_oak_slab")
TREADS = "spruce_stairs"
STRINGER = "spruce_planks"

# The stone shaft.
FOOT = Region.corners((0, 0, 0), (8, 0, 8))
SHELL = Region.corners((0, 1, 0), (8, 14, 8))
INNER = SHELL.inset(1, y=0)
STOREY = 5
DECKS = (5, 10)  # plank decks inside the shaft
TOP = 15  # the jetty deck
# The jettied lookout, one cell out on every side.
JETTY = Region.corners((-1, TOP, -1), (9, TOP, 9))
LOOKOUT = Region.corners((-1, TOP + 1, -1), (9, TOP + 4, 9))

# The spiral: a 3x3 well in the middle of the shaft round a newel, clockwise from the north.
NEWEL = (4, 4)
SPIRAL = (
    ((4, 3), Direction.EAST),
    ((5, 3), Direction.EAST),
    ((5, 4), Direction.SOUTH),
    ((5, 5), Direction.SOUTH),
    ((4, 5), Direction.WEST),
    ((3, 5), Direction.WEST),
    ((3, 4), Direction.NORTH),
    ((3, 3), Direction.NORTH),
)
TREAD_COUNT = TOP  # tread k sits at y = k + 1, so the last lands in the jetty deck
# Each floor opens the whole ring round the newel; the rail runs round it but for the cell a
# climber steps off the arrival tread onto.
EXITS = {5: (4, 6), 10: (6, 3), 15: (2, 4)}
RING_EDGE = tuple((x, z) for x in range(2, 7) for z in range(2, 7)
                  if (x in (2, 6)) != (z in (2, 6)))

DOOR = Region.corners((4, 1, 8), (4, 2, 8))
DOOR_BAY = Region.corners((3, 1, 8), (5, 3, 8))
LEAN_FACE = Region.corners((0, 1, 1), (0, 5, 7))
LEAN_BAY = Region.corners((0, 1, 0), (0, 5, 8))
PITCH = 1


def tread(k: int) -> tuple[int, int, Direction]:
    (x, z), facing = SPIRAL[k % len(SPIRAL)]
    return x, z, facing


def on_face(face: Direction, plane: int, a: int, b_: int, lo: int, hi: int) -> Region:
    """The box from a to b_ along a face, at that face's plane, from course lo to hi."""
    if face in (Direction.NORTH, Direction.SOUTH):
        return Region.corners((a, lo, plane), (b_, hi, plane))
    return Region.corners((plane, lo, a), (plane, hi, b_))


SHAFT_PLANE = {Direction.NORTH: 0, Direction.SOUTH: 8, Direction.EAST: 8, Direction.WEST: 0}
LOOKOUT_PLANE = {Direction.NORTH: -1, Direction.SOUTH: 9, Direction.EAST: 9, Direction.WEST: -1}


def window_holes(face: Direction, y: int) -> tuple[Region, ...]:
    """A pair of lights between the buttress bands, sharing a mullion."""
    return tuple(on_face(face, SHAFT_PLANE[face], c, c, y, y + 1) for c in (3, 5))


def lookout_holes(face: Direction) -> tuple[Region, ...]:
    """Three bays open between the corner posts and two mid posts."""
    return tuple(on_face(face, LOOKOUT_PLANE[face], a, b_, TOP + 2, TOP + 4)
                 for a, b_ in ((0, 1), (3, 5), (7, 8)))


def build_shaft(b: BuildContext) -> None:
    floor(b, FOOT, FLOOR)
    walls(b, SHELL, WALL)
    quoins(b, SHELL, WALL, role=Role.TRIM)
    plinth(b, SHELL, PLINTH, courses=1, reserve=[DOOR_BAY, LEAN_BAY])
    # Stepped buttress bands: two proud at the foot, one proud above, carrying the jetty.
    for face in (Direction.NORTH, Direction.SOUTH, Direction.EAST, Direction.WEST):
        side = SHELL.face(face)
        low = Region.corners((side.min.x, 1, side.min.z), (side.max.x, 6, side.max.z))
        high = Region.corners((side.min.x, 7, side.min.z), (side.max.x, 14, side.max.z))
        if face is not Direction.WEST:  # the woodshed covers the west foot
            wall_relief(b, low, WALL, outward=face, outset=2, pitch=6, role=Role.TRIM)
        wall_relief(b, high, WALL, outward=face, outset=1, pitch=6, role=Role.TRIM)
    # Damp at the foot, dressed stone going up.
    weather(b, Region.corners((-2, 1, -2), (10, 2, 10)), WALL, chance=0.45, cluster=2,
            find=list(WALL.blocks()), role=Role.SECONDARY)
    weather(b, SHELL, WALL, chance=0.04, cluster=0, find=["stone_bricks"], role=Role.ACCENT)
    # Clean stone going up: half the moss gone in the middle storey, all of it in the top one.
    mid = Region.corners((-2, 6, -2), (10, 9, 10))
    top = Region.corners((-2, 10, -2), (10, 14, 10))
    weather(b, mid, "cobblestone", chance=0.5, cluster=1, find=["mossy_cobblestone"])
    weather(b, mid, "stone_bricks", chance=0.5, cluster=1, find=["mossy_stone_bricks"])
    replace(b, top, "mossy_cobblestone", "cobblestone")
    replace(b, top, "mossy_stone_bricks", "stone_bricks")


def build_openings(b: BuildContext) -> None:
    door(b, DOOR.min, Direction.SOUTH, "spruce_door")
    framed_opening(b, DOOR, FRAME, outward=Direction.SOUTH, glazing=None)
    for level in (0, *DECKS):
        for face in (Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST):
            if level == 0 and face in (Direction.SOUTH, Direction.WEST):
                continue  # the door and the lean-to have those faces
            for hole in window_holes(face, level + 2):
                framed_opening(b, hole, FRAME, outward=face)


def build_floors(b: BuildContext) -> None:
    for y in DECKS:
        floor(b, Region.corners((INNER.min.x, y, INNER.min.z), (INNER.max.x, y, INNER.max.z)),
              FLOOR, role=Role.SECONDARY)
    floor(b, JETTY, FLOOR, role=Role.SECONDARY)
    beam(b, Region.corners((-1, TOP, -1), (9, TOP, -1)), "stripped_dark_oak_log[axis=x]")
    beam(b, Region.corners((-1, TOP, 9), (9, TOP, 9)), "stripped_dark_oak_log[axis=x]")
    beam(b, Region.corners((-1, TOP, 0), (-1, TOP, 8)), "stripped_dark_oak_log[axis=z]")
    beam(b, Region.corners((9, TOP, 0), (9, TOP, 8)), "stripped_dark_oak_log[axis=z]")
    # Corbels under the jetty between the buttress bands.
    for x in (0, 4, 8):
        place(b, (x, 14, -1), "dark_oak_stairs[facing=south,half=top]")
        place(b, (x, 14, 9), "dark_oak_stairs[facing=north,half=top]")
    for z in (0, 4, 8):
        place(b, (-1, 14, z), "dark_oak_stairs[facing=east,half=top]")
        place(b, (9, 14, z), "dark_oak_stairs[facing=west,half=top]")


def build_spiral(b: BuildContext) -> None:
    # Open the ring round the newel in every floor, so the well rises as one.
    for f in (*DECKS, TOP):
        for (x, z), _ in SPIRAL:
            box(b, Region.corners((x, f, z), (x, f, z)), "air")
    pillar(b, Region.corners((NEWEL[0], 1, NEWEL[1]), (NEWEL[0], TOP, NEWEL[1])), "dark_oak_log")
    k = 0
    while k < TREAD_COUNT:
        x, z, facing = tread(k)
        run = 2 if k + 1 < TREAD_COUNT and tread(k + 1)[2] is facing else 1
        x2, z2, _ = tread(k + run - 1)
        stair_run(b, Region.corners((x, k + 1, z), (x2, k + run, z2)), TREADS,
                  facing=facing, stringer=STRINGER)
        k += run
    for f, exit_cell in EXITS.items():
        for x, z in RING_EDGE:
            if (x, z) != exit_cell:
                place(b, (x, f + 1, z), "dark_oak_fence")


def build_lookout(b: BuildContext) -> None:
    frame(b, LOOKOUT, "dark_oak_log")
    for face in (Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST):
        for i, hole in enumerate(lookout_holes(face)):
            framed_opening(b, hole, LOOKOUT_FRAME, outward=face, glazing=None,
                           shutters="dark_oak_trapdoor", sill=i == 1)
            beam(b, hole.face(Direction.DOWN), "dark_oak_fence")
    # A solid core under the skin, so each course of the hip bears on the one below.
    plan = RoofPlan.hip(LOOKOUT, pitch=PITCH, overhang=1)
    for i in range((plan.ridge_y - plan.eave_y) // PITCH):
        box(b, Region.corners((-1 + i, plan.eave_y + i * PITCH, -1 + i),
                              (9 - i, plan.eave_y + i * PITCH + PITCH - 1, 9 - i)), FLOOR,
            role=Role.SECONDARY)
    for face in (Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST):
        for hole in lookout_holes(face):
            beam(b, hole.moved(y=1).face(Direction.UP), "dark_oak_log")
    roof = hip_roof(b, LOOKOUT, FIELD, pitch=PITCH, overhang=1)
    roof_trim(b, roof, TRIM, fascia=False)
    eave = Region.corners((roof.min.x, roof.min.y, roof.min.z), (roof.max.x, roof.min.y, roof.max.z))
    replace(b, eave, "spruce_stairs", "dark_oak_stairs")
    for i in range((plan.ridge_y - plan.eave_y) // PITCH):
        lo, hi, y = roof.min.x + i, roof.max.x - i, plan.eave_y + i * PITCH
        for x, z in ((lo, lo), (hi, lo), (lo, hi), (hi, hi)):
            replace(b, Region.corners((x, y, z), (x, y, z)), "spruce_stairs", "dark_oak_stairs")
    # Moss on the field just above the eave, where the run-off sits, never on a hip or corner.
    weather(b, eave.moved(y=1), ROOF, chance=0.2, cluster=1, find=["spruce_stairs"],
            reshape=True, role=Role.ACCENT)
    # A drip under the eave, marking where the roof starts; left open at each side's middle bay.
    lo, hi, y = roof.min.x, roof.max.x, plan.eave_y - 1
    for c in range(lo + 1, hi):
        if c == 4:
            continue
        for x, z in ((c, lo), (c, hi), (lo, c), (hi, c)):
            if b.get_block(x, y, z).name.endswith("air"):
                place(b, (x, y, z), "dark_oak_slab[type=top]")
    peak = plan.ridge_y
    place(b, (4, peak + 1, 4), "dark_oak_fence")
    light(b, (4, peak + 2, 4), "lantern")


def build_lean_to(b: BuildContext) -> None:
    lean_to(b, LEAN_FACE, LEAN_ROOF, outward=Direction.WEST, depth=3, posts="dark_oak_log",
            plate=False)
    for z in (2, 3, 4, 5, 6):
        for y in (1, 2):
            place(b, (-1, y, z), "spruce_log[axis=x]")


def build_interior(b: BuildContext) -> None:
    # Ground: guard room.
    furnish(b, Region.corners((7, 1, 4), (7, 2, 6)), ["barrel", "smithing_table", "crafting_table"],
            cluster=Cluster.COUNTER, facing=Direction.WEST)
    furnish(b, Region.corners((1, 1, 6), (3, 2, 7)),
            MaterialSet.of("spruce_slab", secondary="dark_oak_fence", trim="spruce_stairs"),
            cluster=Cluster.TABLE, facing=Direction.EAST)
    light(b, (6, 4, 6), "lantern[hanging=true]")
    # First floor: bunk room.
    furnish(b, Region.corners((1, 6, 1), (2, 6, 2)),
            MaterialSet.of("red_bed", secondary="barrel"),
            cluster=Cluster.BED, facing=Direction.SOUTH)
    place(b, (7, 6, 1), "barrel")
    place(b, (7, 6, 7), "barrel")
    light(b, (6, 9, 6), "lantern[hanging=true]")
    # Second floor: watch room, with a window seat under the south lights and the map table.
    for x in (3, 4, 5):
        place(b, (x, 11, 7), "spruce_stairs[facing=south]")
    place(b, (1, 11, 7), "barrel")
    place(b, (7, 11, 7), "barrel")
    place(b, (7, 11, 1), "cartography_table")
    place(b, (1, 11, 1), "lectern", facing=Direction.SOUTH)
    light(b, (6, 14, 6), "lantern[hanging=true]")
    # Lookout: the alarm bell and a lamp.
    place(b, (4, TOP + 1, 7), "bell")
    place(b, (0, TOP + 1, 8), "dark_oak_fence")
    light(b, (0, TOP + 2, 8), "lantern")
    place(b, (8, TOP + 1, 0), "barrel")


def build_ground(b: BuildContext) -> None:
    apron(b, FOOT, GROUND, margin=3, path=Direction.SOUTH, reserve=DOOR_BAY)
    ring = Region.corners((-3, 0, -3), (11, 0, 11))
    weather(b, ring, GROUND, chance=0.3, cluster=2, find=["grass_block"], role=Role.ACCENT)
    for x, z, plant in ((-3, 1, "fern"), (10, -2, "short_grass"), (11, 6, "poppy"),
                        (-2, 9, "dandelion"), (1, 11, "short_grass"), (9, 10, "fern")):
        place(b, (x, 1, z), plant)


def build(b: BuildContext) -> None:
    build_ground(b)
    build_shaft(b)
    build_floors(b)
    build_spiral(b)
    build_openings(b)
    build_lean_to(b)
    build_lookout(b)
    build_interior(b)
