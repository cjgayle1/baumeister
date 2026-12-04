"""A jettied coaching tavern: stone common room below, timber-framed guest rooms above."""

from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
    Region,
    RoofPlan,
    apron,
    chimney,
    door,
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
    roof_trim,
    stairwell,
    walls,
    ceiling,
    dormer,
    weather,
)
from baumeister.blueprint import BuildContext

API_VERSION = 1

STONE = MaterialSet.of(
    [("cobblestone", 5), ("mossy_cobblestone", 1), ("andesite", 2)],
    trim="stone_bricks",
)
PLASTER = MaterialSet.of("calcite")
TIMBER = "spruce_log"
FRAME = MaterialSet.of("stripped_spruce_log", secondary="spruce_slab")
ROOF = MaterialSet.of("spruce_stairs", trim="spruce_slab")
FLOOR = "spruce_planks"
CHIMNEY = MaterialSet.of(
    [("stone_bricks", 3), ("cobblestone", 1)],
    secondary="bricks",
    trim="stone_bricks",
    accent="bricks",
)

# Ground storey: stone, x 0..14, z 0..10, foundation course at y 0, standing y 1..4.
SHELL_G = Region.corners((0, 0, 0), (14, 4, 10))
# Jettied upper storey, one cell out over the north and south fronts.
DECK_U = Region.corners((0, 5, -1), (14, 5, 11))
SHELL_U = Region.corners((0, 6, -1), (14, 9, 11))

DOOR_X = 7


def window(b, x0, x1, y0, y1, z0, z1, outward, shutters=True, sill=True):
    framed_opening(
        b,
        Region.corners((x0, y0, z0), (x1, y1, z1)),
        FRAME,
        outward=outward,
        shutters="spruce_trapdoor" if shutters else None,
        sill=sill,
    )


def build(b: BuildContext) -> None:
    # --- ground and ground storey -------------------------------------------------
    apron(
        b,
        Region.corners((0, 0, 0), (14, 0, 10)),
        MaterialSet.of("grass_block", secondary="dirt", trim=[("dirt_path", 3), ("coarse_dirt", 1)]),
        margin=2,
        path=Direction.SOUTH,
        path_width=3,
    )
    walls(b, SHELL_G, STONE)
    floor(b, SHELL_G.inset(1, y=0), FLOOR)

    # --- jetty deck and upper storey ------------------------------------------------
    floor(b, DECK_U, FLOOR)
    walls(b, DECK_U, TIMBER)  # sill beam ring carrying the upper frame
    walls(b, SHELL_U, PLASTER)
    ceiling(b, SHELL_U.inset(1, y=0), FLOOR)
    # Loft floor and wall plate: the loft stands a course above the eave.
    ceiling(b, Region.corners((1, 10, 0), (13, 10, 10)), FLOOR)
    walls(b, Region.corners((0, 10, -1), (14, 10, 11)), TIMBER)

    # --- openings ---------------------------------------------------------------------
    # South front: door in the middle, a pair of windows each side.
    door(b, (DOOR_X, 1, 10), Direction.SOUTH, "spruce_door")
    framed_opening(
        b, Region.corners((DOOR_X, 1, 10), (DOOR_X, 2, 10)), FRAME,
        outward=Direction.SOUTH, glazing=None,
    )
    for x0 in (2, 11):
        window(b, x0, x0 + 1, 2, 3, 10, 10, Direction.SOUTH)
        window(b, x0, x0 + 1, 2, 3, 0, 0, Direction.NORTH)
    window(b, 7, 7, 3, 3, 0, 0, Direction.NORTH)
    # Upper fronts: one window per guest room.
    for x0, x1 in ((2, 3), (7, 7), (11, 12)):
        window(b, x0, x1, 7, 8, 11, 11, Direction.SOUTH, sill=False)
        window(b, x0, x1, 7, 8, -1, -1, Direction.NORTH, sill=False)
    # Gable ends.
    for z in (3, 7):
        window(b, 0, 0, 2, 3, z, z, Direction.WEST, shutters=False, sill=False)
    for z in (2, 8):
        window(b, 0, 0, 7, 8, z, z, Direction.WEST, shutters=False, sill=False)
        window(b, 14, 14, 7, 8, z, z, Direction.EAST, shutters=False, sill=False)

    # --- timber posts standing proud: break the faces, carry the jetty ---------------
    for x in (0, 4, 10, 14):
        pillar(b, Region.corners((x, 1, 11), (x, 4, 11)), TIMBER)
        pillar(b, Region.corners((x, 1, -1), (x, 4, -1)), TIMBER)
    for x in (0, 5, 9, 14):
        pillar(b, Region.corners((x, 5, 12), (x, 9, 12)), TIMBER)
        pillar(b, Region.corners((x, 5, -2), (x, 9, -2)), TIMBER)
    for z in (1, 5, 9):
        pillar(b, Region.corners((-1, 1, z), (-1, 9, z)), TIMBER)
    for z in (1, 9):
        pillar(b, Region.corners((15, 1, z), (15, 9, z)), TIMBER)

    # --- roof and chimney --------------------------------------------------------------
    roof = gable_roof(b, SHELL_U, ROOF, ends=PLASTER)
    plan = RoofPlan.gable(SHELL_U)
    # A wide gabled dormer rising off the eave on each front lights the loft.
    for z, outward in ((-2, Direction.NORTH), (12, Direction.SOUTH)):
        y0 = plan.skin_y(7, z) + 1
        dormer(
            b, Region.corners((5, y0, z), (9, y0 + 2, z)), ROOF,
            outward=outward, walls=PLASTER,
        )
    weather(b, roof, "dark_oak_stairs", chance=0.15, cluster=1, find="spruce_stairs")
    roof_trim(
        b, roof, MaterialSet.of("dark_oak_stairs", secondary="dark_oak_slab", trim="dark_oak_planks"),
        fascia=False,
    )
    window(b, 0, 0, 11, 12, 5, 5, Direction.WEST)
    chimney(
        b,
        Region.corners((13, 0, 4), (16, plan.ridge_y + 3, 6)),
        CHIMNEY,
        firebox=Direction.WEST,
        hearth=1,
    )
    hearth(
        b,
        Region.corners((13, 1, 4), (13, 2, 6)),
        MaterialSet.of("stripped_spruce_log", secondary="bricks", trim="spruce_slab"),
        outward=Direction.WEST,
    )

    # --- ground floor: common room ------------------------------------------------------
    stairwell(
        b,
        Region.corners((1, 1, 1), (1, 5, 5)),
        "spruce_stairs",
        facing=Direction.SOUTH,
        railing="spruce_fence",
        stringer="spruce_planks",
    )
    furnish(
        b, Region.corners((6, 1, 1), (11, 2, 1)),
        MaterialSet.of([("barrel", 2), ("smoker", 1), ("barrel", 1)], secondary="spruce_slab"),
        cluster=Cluster.COUNTER, facing=Direction.SOUTH,
    )
    for x0 in (3, 10):
        furnish(
            b, Region.corners((x0, 1, 7), (x0 + 1, 2, 9)),
            MaterialSet.of("spruce_slab", secondary="spruce_fence", trim="spruce_stairs"),
            cluster=Cluster.TABLE, facing=Direction.NORTH,
        )
    for x0 in (4, 9):
        furnish(
            b, Region.corners((x0, 1, 4), (x0 + 1, 2, 6)),
            MaterialSet.of("spruce_slab", secondary="spruce_fence", trim="spruce_stairs"),
            cluster=Cluster.TABLE, facing=Direction.NORTH,
        )
    for at in ((13, 1, 9), (13, 1, 8), (13, 2, 9), (12, 1, 9)):
        place(b, at, "barrel")
    place(b, (13, 1, 1), "barrel")
    place(b, (12, 1, 1), "barrel")
    place(b, (13, 2, 1), "barrel")
    light_rhythm(b, Region.corners((2, 1, 1), (12, 4, 9)), pitch=4)

    # --- upper floor: corridor and six guest rooms -------------------------------------
    for z in (3, 7):
        interior_wall(b, Region.corners((1, 6, z), (13, 8, z)), "spruce_planks")
    for x in (5, 9):
        interior_wall(b, Region.corners((x, 6, 0), (x, 8, 2)), "spruce_planks")
        interior_wall(b, Region.corners((x, 6, 8), (x, 8, 10)), "spruce_planks")
    for xn, xs in ((3, 3), (6, 7), (12, 11)):
        door(b, (xn, 6, 3), Direction.NORTH, "spruce_door")
        door(b, (xs, 6, 7), Direction.SOUTH, "spruce_door")
    beds = ("red_bed", "blue_bed", "white_bed")
    for i, (x0, x1) in enumerate(((1, 4), (6, 8), (10, 13))):
        # North rooms: bed head against the north wall.
        furnish(
            b, Region.corners((x0, 6, 0), (x0 + 1, 6, 1)),
            MaterialSet.of(beds[i]), cluster=Cluster.BED, facing=Direction.SOUTH,
        )
        furnish(
            b, Region.corners((x0, 6, 9), (x0 + 1, 6, 10)),
            MaterialSet.of(beds[(i + 1) % 3]), cluster=Cluster.BED, facing=Direction.NORTH,
        )
        light(b, (x1, 8, 1), "lantern[hanging=true]")
        light(b, (x1, 8, 9), "lantern[hanging=true]")
    # Loft: a flight up along the corridor through the double floor, lanterns on its boards.
    stairwell(
        b,
        Region.corners((7, 6, 4), (11, 10, 4)),
        "spruce_stairs",
        facing=Direction.EAST,
        railing="spruce_fence",
        headroom=3,
    )
    light_rhythm(b, Region.corners((3, 6, 4), (11, 8, 6)), pitch=4)
    for x in (3, 7, 11):
        light(b, (x, 11, 7), "lantern")

    # --- street dressing ------------------------------------------------------------------
    place(b, (DOOR_X - 2, 4, 11), "lantern[hanging=true]")
    place(b, (DOOR_X + 2, 4, 11), "lantern[hanging=true]")
    place(b, (DOOR_X, 4, 11), "spruce_hanging_sign")
