"""A stone gatehouse over a vaulted passage, with crenellated wall-walks on curtain stubs either side."""

from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
    Region,
    Ridge,
    RoofPlan,
    Role,
    apron,
    beam,
    box,
    chimney,
    door,
    doorway,
    floor,
    framed_opening,
    furnish,
    gable_roof,
    hearth,
    interior_wall,
    light,
    light_rhythm,
    pillar,
    place,
    plinth,
    quoins,
    roof_trim,
    stair_run,
    stairwell,
    walls,
    wall_relief,
    weather,
    window,
    window_row,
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

# The gatehouse: 13 east-west by 9 north-south, three stone storeys, walls to y14 under a pitch-1 roof.
SHELL = Region.corners((0, 1, 0), (12, 14, 8))
DECK = Region.corners((0, 0, 0), (12, 0, 8))
HALL_DECK = Region.corners((1, 5, 1), (11, 5, 7))
HALL = Region.corners((1, 6, 1), (11, 9, 7))
# The garrison loft over the hall, boarded under the eave.
LOFT_DECK = Region.corners((1, 10, 1), (11, 10, 7))
LOFT = Region.corners((1, 11, 1), (11, 14, 7))
LOFT_CEILING = Region.corners((1, 15, 1), (11, 15, 7))
# The gate passage, open north and south, between two guardrooms.
PASSAGE = Region.corners((5, 1, 0), (7, 4, 8))
GATE_N = Region.corners((5, 1, 0), (7, 4, 0))
GATE_S = Region.corners((5, 1, 8), (7, 4, 8))
WALL_W = Region.corners((4, 1, 1), (4, 4, 7))
WALL_E = Region.corners((8, 1, 1), (8, 4, 7))

# Curtain stubs east and west, recessed two from each face, a wall-walk on top at the hall floor.
CURTAIN_W = Region.corners((-9, 1, 2), (-1, 5, 6))
CURTAIN_E = Region.corners((13, 1, 2), (17, 5, 6))
# The external stair up the south side of the west curtain to a landing pier.
FLIGHT = Region.corners((-6, 1, 7), (-2, 5, 8))
LANDING = Region.corners((-1, 1, 7), (-1, 5, 8))
# The walk across the gate: two corner piers and a corbelled gallery between them over the arch.
PIER_W = Region.corners((-3, 1, -3), (-1, 5, 1))
PIER_E = Region.corners((13, 1, -3), (15, 5, 1))
GALLERY = Region.corners((0, 5, -3), (12, 5, -1))
# Over the gate the gallery steps out one more cell, a box machicolation on the arch's axis.
GALLERY_BAY = Region.corners((4, 5, -4), (8, 5, -4))

# Everything stands on this; the ground is laid around it.
SITE = Region.corners((-9, 0, 0), (17, 9, 8))

# The stack on the south slope at the east end, its firebox in the east guardroom.
STACK = Region.corners((9, 0, 7), (11, 23, 9))
FIREPLACE = Region.corners((9, 1, 7), (11, 3, 7))
HEARTH_SET = MaterialSet.of("dark_oak_log", secondary="cobbled_deepslate", trim="dark_oak_slab")


def parapet(b: BuildContext, walk: Region, end_x: int, gap_n: range = range(0),
            gap_s: range = range(0)) -> None:
    """A wall-walk's breastwork: a full course on both long sides and the far end, merlons over it."""
    y = walk.max.y + 1
    lo, hi = walk.min.x, walk.max.x
    for z, gap in ((walk.min.z, gap_n), (walk.max.z, gap_s)):
        for x in range(lo, hi + 1):
            if x in gap:
                continue
            box(b, Region.corners((x, y, z), (x, y, z)), WALL, role=Role.TRIM)
            if (x - end_x) % 2 == 0:
                box(b, Region.corners((x, y + 1, z), (x, y + 1, z)), WALL, role=Role.TRIM)
    for z in range(walk.min.z + 1, walk.max.z):
        box(b, Region.corners((end_x, y, z), (end_x, y, z)), WALL, role=Role.TRIM)
        if z % 2 == 0:
            box(b, Region.corners((end_x, y + 1, z), (end_x, y + 1, z)), WALL, role=Role.TRIM)


def build(b: BuildContext) -> None:
    # Ground first, so everything after stands on it.
    floor(b, SITE, GROUND)
    apron(b, SITE, GROUND, margin=2)
    floor(b, Region.corners((5, 0, -2), (7, 0, -1)), GROUND, role=Role.TRIM)
    floor(b, Region.corners((5, 0, 9), (7, 0, 10)), GROUND, role=Role.TRIM)

    # Plinths under both masses; the walls overwrite whatever ring lands inside them.
    plinth(b, CURTAIN_W, PLINTH)
    plinth(b, CURTAIN_E, PLINTH)
    plinth(b, PIER_W, PLINTH)
    plinth(b, PIER_E, PLINTH)
    plinth(b, SHELL, PLINTH, reserve=[GATE_N.outset(1, y=0, z=0), GATE_S.outset(1, y=0, z=0)])

    # The gatehouse shell, decks and passage.
    floor(b, DECK, FLOOR)
    walls(b, SHELL, WALL)
    quoins(b, SHELL, WALL, role=Role.TRIM)
    interior_wall(b, WALL_W, WALL)
    interior_wall(b, WALL_E, WALL)
    floor(b, HALL_DECK, FLOOR, role=Role.SECONDARY)
    floor(b, LOFT_DECK, FLOOR, role=Role.SECONDARY)
    floor(b, LOFT_CEILING, FLOOR, role=Role.SECONDARY)
    floor(b, Region.corners((5, 5, 1), (7, 5, 7)), FLOOR, role=Role.SECONDARY)
    doorway(b, GATE_N, FRAME)
    doorway(b, GATE_S, FRAME)
    # A string course of timber at the floor line, standing proud of both long faces.
    beam(b, Region.corners((0, 5, 9), (12, 5, 9)), FRAME, role=Role.TRIM)

    # Curtains and their walks.
    box(b, CURTAIN_W, WALL)
    box(b, CURTAIN_E, WALL)
    floor(b, CURTAIN_W.face(Direction.UP).inset(0, z=1), FLOOR, role=Role.SECONDARY)
    floor(b, CURTAIN_E.face(Direction.UP).inset(0, z=1), FLOOR, role=Role.SECONDARY)
    parapet(b, CURTAIN_W, end_x=-9, gap_n=range(-2, 0), gap_s=range(-2, 0))
    parapet(b, CURTAIN_E, end_x=17, gap_n=range(13, 15))
    quoins(b, CURTAIN_W, WALL, role=Role.TRIM)
    quoins(b, CURTAIN_E, WALL, role=Role.TRIM)
    # A corbelled course under each breastwork, standing proud of the curtain face.
    beam(b, Region.corners((-9, 5, 1), (-1, 5, 1)), WALL, role=Role.TRIM)
    beam(b, Region.corners((13, 5, 1), (17, 5, 1)), WALL, role=Role.TRIM)
    beam(b, Region.corners((13, 5, 7), (17, 5, 7)), WALL, role=Role.TRIM)
    # The front walk: piers, the gallery on its corbels, and one breastwork round the lot.
    box(b, PIER_W, WALL)
    box(b, PIER_E, WALL)
    floor(b, PIER_W.face(Direction.UP), FLOOR, role=Role.SECONDARY)
    floor(b, PIER_E.face(Direction.UP), FLOOR, role=Role.SECONDARY)
    floor(b, GALLERY, FLOOR, role=Role.SECONDARY)
    floor(b, GALLERY_BAY, FLOOR, role=Role.SECONDARY)
    # Corbels every other cell, so the gallery reads as machicolated.
    for x in range(0, 13, 2):
        if x == 6:
            continue
        z = GALLERY_BAY.min.z if GALLERY_BAY.min.x <= x <= GALLERY_BAY.max.x else GALLERY.min.z
        place(b, (x, 4, z), "stone_brick_stairs[facing=south,half=top]")
    for x in range(-3, 16):
        z = GALLERY_BAY.min.z if GALLERY_BAY.min.x <= x <= GALLERY_BAY.max.x else GALLERY.min.z
        box(b, Region.corners((x, 6, z), (x, 6, z)), WALL, role=Role.TRIM)
        if x % 2 == 1:
            box(b, Region.corners((x, 7, z), (x, 7, z)), WALL, role=Role.TRIM)
    for x in (-3, 15):
        for z in range(-2, 2):
            box(b, Region.corners((x, 6, z), (x, 6, z)), WALL, role=Role.TRIM)
            if z % 2 == 0:
                box(b, Region.corners((x, 7, z), (x, 7, z)), WALL, role=Role.TRIM)
    box(b, LANDING, WALL)
    stair_run(b, FLIGHT, "cobblestone_stairs", facing=Direction.EAST, stringer=WALL)

    # Openings: guardroom loops, hall windows, doors onto both walks, gable lights.
    shutters = FRAME.blocks(Role.ACCENT)[0]
    # Arrow slits on the outer face, so the gate is the one big opening there.
    doorway(b, Region.corners((2, 2, 0), (2, 3, 0)))
    doorway(b, Region.corners((10, 2, 0), (10, 3, 0)))
    for x in (4, 8):
        pillar(b, Region.corners((x, 1, -1), (x, 4, -1)), WALL, role=Role.TRIM)
    for z in (0, 8):
        place(b, (5, 4, z), "stone_brick_stairs[facing=west,half=top]")
        place(b, (7, 4, z), "stone_brick_stairs[facing=east,half=top]")
    framed_opening(b, Region.corners((2, 2, 8), (2, 3, 8)), FRAME, outward=Direction.SOUTH,
                   shutters=shutters)
    # Upper windows in columns over the loops and the gate, between pilasters on the jamb lines.
    for y, sh in ((7, shutters), (12, None)):
        for x in (2, 6, 10):
            framed_opening(b, Region.corners((x, y, 0), (x, y + 1, 0)), FRAME,
                           outward=Direction.NORTH, glazing="iron_bars", shutters=sh)
        for x in (2, 6):
            framed_opening(b, Region.corners((x, y, 8), (x, y + 1, 8)), FRAME,
                           outward=Direction.SOUTH, shutters=sh)
    # A buttress halfway along the long west curtain.
    pillar(b, Region.corners((-5, 1, 1), (-5, 7, 1)), WALL, role=Role.TRIM)
    box(b, Region.corners((-5, 1, 0), (-5, 2, 0)), PLINTH)
    # Pilasters up the gables over the walks, clear of the loft lights.
    for x, out in ((0, Direction.WEST), (12, Direction.EAST)):
        wall_relief(b, Region.corners((x, 8, 0), (x, 15, 8)), WALL, outward=out, pitch=4,
                    reserve=Region.corners((x, 11, 3), (x, 14, 5)), role=Role.TRIM)
    doorway(b, Region.corners((0, 6, 5), (0, 7, 5)), FRAME, lintel=True)
    door(b, (0, 6, 5), Direction.WEST, "spruce_door")
    doorway(b, Region.corners((12, 6, 4), (12, 7, 4)), FRAME, lintel=True)
    door(b, (12, 6, 4), Direction.EAST, "spruce_door")
    doorway(b, Region.corners((4, 1, 4), (4, 2, 4)))
    door(b, (4, 1, 4), Direction.WEST, "spruce_door")
    doorway(b, Region.corners((8, 1, 4), (8, 2, 4)))
    door(b, (8, 1, 4), Direction.EAST, "spruce_door")

    # The roof, its trim, and the stack through it.
    roof = gable_roof(b, SHELL, ROOF, pitch=1, overhang=1, ridge=Ridge.EAST_WEST, ends=WALL)
    roof_trim(b, roof, TRIM, fascia=False)
    # Pilasters on the gate's jamb lines, standing proud through the eave.
    for x in (4, 8):
        pillar(b, Region.corners((x, 8, -2), (x, 15, -1)), WALL, role=Role.TRIM)
        pillar(b, Region.corners((x, 1, 9), (x, 15, 10)), WALL, role=Role.TRIM)
    # The void between the loft ceiling and the skin, packed so it is not a room.
    plan = RoofPlan.gable(SHELL, pitch=1, overhang=1, ridge=Ridge.EAST_WEST)
    for x in range(1, 12):
        for z in range(0, 9):
            top = plan.skin_y(x, z) - 1
            if top >= LOFT_CEILING.max.y:
                box(b, Region.corners((x, LOFT_CEILING.max.y, z), (x, top, z)), ROOF,
                    role=Role.SECONDARY)
    framed_opening(b, Region.corners((0, 12, 4), (0, 13, 4)), FRAME, outward=Direction.WEST)
    framed_opening(b, Region.corners((12, 12, 4), (12, 13, 4)), FRAME, outward=Direction.EAST)
    stairwell(b, Region.corners((10, 6, 2), (10, 10, 6)), "spruce_stairs", facing=Direction.NORTH,
              railing="dark_oak_fence", stringer="spruce_planks")
    chimney(b, STACK, WALL, batter=1, firebox=Direction.NORTH, hearth=1)
    hearth(b, FIREPLACE, HEARTH_SET, outward=Direction.NORTH)

    # Interior: the raised portcullis, the stair up, the guardrooms and the hall.
    # The portcullis, let down in the arch's face, and the arch turned in the proud surround.
    window(b, Region.corners((5, 2, 0), (7, 3, 0)), "iron_bars")
    window(b, Region.corners((6, 4, 0), (6, 4, 0)), "iron_bars")
    place(b, (5, 4, -1), "stone_brick_stairs[facing=west,half=top]")
    place(b, (7, 4, -1), "stone_brick_stairs[facing=east,half=top]")
    light(b, (6, 4, 5), "lantern[hanging=true]")
    stairwell(b, Region.corners((1, 1, 2), (1, 5, 6)), "spruce_stairs", facing=Direction.NORTH,
              railing="dark_oak_fence", stringer="spruce_planks")
    light(b, (3, 3, 6), "wall_torch", facing=Direction.WEST)
    light(b, (9, 3, 2), "wall_torch", facing=Direction.EAST)
    furnish(b, Region.corners((9, 1, 1), (11, 1, 1)), MaterialSet.of([("barrel", 2), ("smoker", 1)]),
            cluster=Cluster.COUNTER, facing=Direction.SOUTH)
    furnish(b, Region.corners((6, 6, 2), (7, 7, 4)), MaterialSet.of(
        "spruce_slab", secondary="spruce_fence", trim="spruce_stairs"),
        cluster=Cluster.TABLE, facing=Direction.SOUTH)
    furnish(b, Region.corners((5, 11, 5), (6, 11, 7)), MaterialSet.of(
        "red_bed", secondary="barrel", trim="brown_carpet"),
        cluster=Cluster.BED, facing=Direction.NORTH)
    furnish(b, Region.corners((2, 6, 7), (6, 7, 7)), MaterialSet.of(
        [("barrel", 2), ("crafting_table", 1)], secondary="spruce_slab"),
        cluster=Cluster.COUNTER, facing=Direction.NORTH)
    place(b, (6, 6, 1), "grindstone")
    furnish(b, Region.corners((2, 11, 5), (3, 11, 7)), MaterialSet.of(
        "red_bed", secondary="barrel", trim="brown_carpet"),
        cluster=Cluster.BED, facing=Direction.NORTH)
    light_rhythm(b, HALL, "wall_torch", pitch=4)
    light_rhythm(b, LOFT, "lantern[hanging=true]", pitch=4)

    # Ageing: damp at the foot of the stone, moss where the eaves drip, and the wet ground.
    stone = [*WALL.blocks(Role.PRIMARY)]
    weather(b, Region.corners((-8, 1, -1), (20, 2, 9)), WALL, chance=0.35, cluster=2,
            find=stone, role=Role.SECONDARY)
    weather(b, Region.corners((-1, 15, -1), (13, 16, 0)), ROOF, chance=0.2, cluster=1,
            reshape=True, role=Role.ACCENT)
    weather(b, Region.corners((-1, 15, 8), (13, 16, 9)), ROOF, chance=0.2, cluster=1,
            reshape=True, role=Role.ACCENT)
    weather(b, Region.corners((-9, 0, -2), (21, 0, 10)), GROUND, chance=0.2, cluster=2,
            find="grass_block", role=Role.ACCENT)
