"""A stone cottage with a mossy roof.

A rustic medieval smallholding: rubble-stone walls on a battered plinth, a steep
mossy gable roof with spruce barge boards, an end stack with a fireplace, a wall
dormer over the porch, a lean-to woodstore at the back, and inside a flagged hall
with a scullery behind a stud partition and a loft up a railed flight.
"""

from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
    Region,
    apron,
    beam,
    box,
    chimney,
    door,
    dormer,
    floor,
    framed_opening,
    furnish,
    gable_roof,
    hearth,
    interior_wall,
    lean_to,
    light_rhythm,
    pillar,
    place,
    plinth,
    quoins,
    roof_trim,
    scatter,
    stairwell,
    wall_relief,
    walls,
    weather,
    window,
    window_row,
)
from baumeister.blueprint import BuildContext

API_VERSION = 1

# --------------------------------------------------------------------------- #
# palette: grey rubble and moss, spruce for every piece of timber
# --------------------------------------------------------------------------- #

STONE = MaterialSet.of(
    [("cobblestone", 8), ("mossy_cobblestone", 3), ("andesite", 3), ("stone", 2)],
    secondary="stone_bricks",
    trim="stripped_spruce_log",
)

QUOIN = [("stone_bricks", 4), ("mossy_stone_bricks", 2), ("cracked_stone_bricks", 1)]

PLINTH = MaterialSet.of(
    [("cobblestone", 3), ("stone_bricks", 2), ("mossy_cobblestone", 2)],
    trim="cobblestone_slab",
)

ROOF = MaterialSet.of(
    [("cobblestone_stairs", 5), ("mossy_cobblestone_stairs", 4)],
    secondary="cobblestone_slab",
    trim="mossy_cobblestone",
)

# barge boards and fascia in timber, ridge in mossy stone
ROOF_TRIM = MaterialSet.of("spruce_stairs", secondary="spruce_slab", trim="mossy_cobblestone")

# every opening gets a log frame and a stone sill
FRAME = MaterialSet.of("stripped_spruce_log", secondary="cobblestone_slab")

STACK_MAT = MaterialSet.of(
    [("cobblestone", 5), ("stone_bricks", 3), ("mossy_cobblestone", 2)],
    secondary="bricks",
    trim="cobblestone_slab",
    accent="stone_bricks",
)

HEARTH_MAT = MaterialSet.of(
    "stripped_spruce_log",
    secondary=[("stone_bricks", 3), ("cracked_stone_bricks", 1)],
    trim="stone_brick_slab",
)

OUTSHOT = MaterialSet.of("spruce_stairs", secondary="spruce_slab")

# the dormers are framed in timber, so they read against the stone roof
TIMBER_WALL = MaterialSet.of([("spruce_planks", 5), ("stripped_spruce_log", 2)])

FLAGS = [("cobblestone", 4), ("andesite", 3), ("stone", 3), ("mossy_cobblestone", 1)]

GROUND = MaterialSet.of(
    [("grass_block", 6), ("coarse_dirt", 1)],
    secondary="dirt",
    trim=[("dirt_path", 3), ("gravel", 1)],
)

FLIGHT = MaterialSet.of("spruce_stairs", secondary="spruce_planks")

# --------------------------------------------------------------------------- #
# the boxes, written once
# --------------------------------------------------------------------------- #

FOOT = Region.sized((0, 0, 0), width=13, height=1, length=11)  # deck at grade
SHELL = Region.sized((0, 1, 0), width=13, height=7, length=11)  # walls y1..7
HALL = Region.corners((5, 1, 1), (11, 4, 9))  # big room, east
SCULLERY = Region.corners((1, 1, 1), (3, 4, 9))  # small room, west
LOFT_DECK = Region.sized((1, 5, 1), width=11, height=1, length=9)
LOFT = Region.corners((1, 6, 1), (11, 7, 9))
STACK = Region.corners((12, 0, 4), (14, 17, 6))  # base at grade, pot over the ridge
FIREPLACE = Region.corners((12, 1, 4), (12, 2, 6))  # room side of the stack
FLUE_PLUG = Region.corners((13, 5, 5), (13, 6, 5))  # a damper, so the loft is roofed
SOUTH_DORMER = Region.corners((4, 10, 10), (8, 11, 10))
NORTH_DORMER = Region.corners((4, 10, 0), (8, 11, 0))
DOORWAY = Region.corners((6, 1, 10), (6, 2, 10))


def build(b: BuildContext) -> None:
    # ---- ground ----------------------------------------------------------- #
    apron(b, FOOT, GROUND, margin=3, depth=1, path=Direction.SOUTH, path_width=3)
    floor(b, FOOT, FLAGS)

    # ---- shell ------------------------------------------------------------ #
    walls(b, SHELL, STONE)
    quoins(b, SHELL, QUOIN, reach=1)
    plinth(b, SHELL, PLINTH, courses=1)
    # the plinth ring runs across the threshold and across the mouth of the
    # woodstore; cut both bays back through it
    box(b, Region.corners((5, 1, 11), (7, 2, 11)), "air")
    box(b, Region.corners((5, 1, -1), (7, 2, -1)), "air")

    # buttresses on the blind west gable, two cells proud of the plinth
    for z in (3, 6):
        pillar(b, Region.corners((-2, 1, z), (-1, 4, z + 1)), STONE)
        beam(b, Region.corners((-2, 5, z), (-1, 5, z + 1)), "cobblestone_slab")

    # ---- openings --------------------------------------------------------- #
    door(b, (6, 1, 10), Direction.SOUTH, "spruce_door")
    framed_opening(b, DOORWAY, FRAME, outward=Direction.SOUTH, glazing=None)

    window_row(
        b,
        Region.corners((0, 2, 10), (12, 3, 10)),
        FRAME,
        outward=Direction.SOUTH,
        reserve=Region.corners((5, 2, 10), (7, 3, 10)),
        width=1,
        gap=2,
        margin=1,
        shutters="spruce_trapdoor",
    )
    for x in (1, 10):  # the back wall keeps its openings either side of the store
        framed_opening(
            b,
            Region.corners((x, 2, 0), (x + 1, 3, 0)),
            FRAME,
            outward=Direction.NORTH,
            shutters="spruce_trapdoor",
        )
    framed_opening(
        b,
        Region.corners((0, 2, 4), (0, 3, 5)),
        FRAME,
        outward=Direction.WEST,
        shutters="spruce_trapdoor",
    )

    # ---- roof ------------------------------------------------------------- #
    roof = gable_roof(b, SHELL, ROOF, pitch=1, overhang=1, ends=STONE)
    # no fascia: the corbels below carry the eave line instead, and a slab run
    # under every eave cell reads as one flat board from end to end
    roof_trim(b, roof, ROOF_TRIM, fascia=False)
    for face, out in ((SOUTH_DORMER, Direction.SOUTH), (NORTH_DORMER, Direction.NORTH)):
        dormer(
            b,
            face,
            ROOF,
            outward=out,
            walls=TIMBER_WALL,
            glazing="glass_pane",
            overhang=0,
        )

    # corbels under the eaves, which is also what keeps the blank loft band
    # from reading as a flat wall
    for out, face, proud in (
        (Direction.NORTH, Region.corners((0, 6, 0), (12, 7, 0)), 1),
        (Direction.SOUTH, Region.corners((0, 6, 10), (12, 7, 10)), 1),
        (Direction.WEST, Region.corners((0, 6, 0), (0, 7, 10)), 1),
        (Direction.EAST, Region.corners((12, 6, 0), (12, 7, 10)), 1),
    ):
        wall_relief(
            b,
            face,
            "stripped_spruce_log",
            outward=out,
            outset=proud,
            inset=0,
            pitch=4,
            width=1,
            margin=1,
        )

    # loft light: a framed window in the west gable, two plain lights flanking
    # the stack in the east one
    framed_opening(
        b,
        Region.corners((0, 9, 4), (0, 10, 6)),
        FRAME,
        outward=Direction.WEST,
        shutters="spruce_trapdoor",
    )
    window(b, Region.corners((12, 8, 1), (12, 9, 2)))
    window(b, Region.corners((12, 8, 8), (12, 9, 9)))

    chimney(
        b,
        STACK,
        STACK_MAT,
        batter=1,
        firebox=Direction.WEST,
        hearth=1,
        fire="campfire",
    )
    box(b, FLUE_PLUG, STACK_MAT)  # a damper: the flue must not open the loft to the sky

    # ---- outshots --------------------------------------------------------- #
    lean_to(  # porch over the front door
        b,
        Region.corners((4, 1, 10), (8, 4, 10)),
        OUTSHOT,
        outward=Direction.SOUTH,
        depth=2,
        overhang=1,
        posts="spruce_log",
    )
    lean_to(  # woodstore against the back wall
        b,
        Region.corners((4, 1, 0), (8, 4, 0)),
        OUTSHOT,
        outward=Direction.NORTH,
        depth=2,
        overhang=0,  # an overhanging skirt would close a crawl space under it
        posts="spruce_log",
    )

    # ---- interior --------------------------------------------------------- #
    floor(b, LOFT_DECK, "spruce_planks")
    for z in (3, 7):
        beam(b, Region.corners((1, 4, z), (11, 4, z)), "stripped_spruce_log")

    interior_wall(b, Region.corners((4, 1, 1), (4, 4, 9)), "spruce_planks")
    box(b, Region.corners((4, 1, 6), (4, 2, 7)), "air")
    for z in (5, 8):
        pillar(b, Region.corners((4, 1, z), (4, 4, z)), "stripped_spruce_log")

    stairwell(
        b,
        Region.corners((6, 1, 1), (10, 5, 1)),
        FLIGHT,
        facing=Direction.EAST,
        railing="spruce_fence",
    )

    hearth(b, FIREPLACE, HEARTH_MAT, outward=Direction.WEST, fire="campfire", depth=2)

    furnish(
        b,
        Region.corners((6, 1, 6), (7, 2, 8)),
        MaterialSet.of("spruce_slab", secondary="spruce_fence", trim="spruce_stairs"),
        cluster=Cluster.TABLE,
        facing=Direction.SOUTH,
    )
    furnish(
        b,
        Region.corners((1, 1, 2), (1, 2, 6)),
        MaterialSet.of(
            [("barrel", 3), ("crafting_table", 1), ("cauldron", 1)],
            secondary="spruce_slab",
        ),
        cluster=Cluster.COUNTER,
        facing=Direction.EAST,
    )
    furnish(
        b,
        Region.corners((1, 6, 3), (3, 6, 4)),
        MaterialSet.of("white_bed", secondary="barrel", trim="brown_carpet"),
        cluster=Cluster.BED,
        facing=Direction.EAST,
    )

    light_rhythm(b, HALL, "lantern[hanging=true]", pitch=4, margin=1)
    light_rhythm(b, SCULLERY, "lantern[hanging=true]", pitch=4, margin=1)
    light_rhythm(b, LOFT, "wall_torch", pitch=4, margin=1)

    # ---- age it ----------------------------------------------------------- #
    weather(
        b,
        roof,
        [("mossy_cobblestone_stairs", 5), ("moss_block", 1)],
        chance=0.28,
        cluster=2,
        find=["cobblestone_stairs"],
        reshape=True,
    )
    # moss sits thickest where the water runs off: a few bays of the eave have
    # gone over to it completely, which also stops the eave course reading as
    # one flat run
    for x in (1, 6, 11):
        weather(
            b,
            Region.corners((x, 8, -1), (x, 9, 11)),
            "moss_block",
            chance=1.0,
            cluster=0,
            find=["cobblestone_stairs", "mossy_cobblestone_stairs"],
            reshape=True,
        )
    # and where it has taken a bay it has grown out past the eave as a cushion
    for x in (1, 6, 11):
        for over, under in ((-1, -2), (11, 12)):
            box(b, Region.corners((x, 9, over), (x, 9, over)), "moss_block")
            box(b, Region.corners((x, 8, under), (x, 8, under)), "moss_block")
    weather(
        b,
        Region.corners((-1, 8, -1), (13, 9, 11)),
        "moss_block",
        chance=0.18,
        cluster=0,
        find=["cobblestone_stairs", "mossy_cobblestone_stairs"],
        reshape=True,
    )
    weather(
        b,
        Region.corners((-1, 1, -1), (13, 4, 11)),
        [("mossy_cobblestone", 3), ("mossy_stone_bricks", 1)],
        chance=0.22,
        cluster=2,
        find=["cobblestone", "andesite", "stone", "stone_bricks"],
    )
    scatter(
        b,
        Region.corners((-3, 0, -3), (15, 0, 13)),
        [("coarse_dirt", 2), ("moss_block", 1)],
        chance=0.10,
        find=["grass_block"],
    )

    # a few plants, each one checked against what holds it
    for at, what in (
        ((-2, 1, 4), "poppy"),
        ((-2, 1, 8), "short_grass"),
        ((3, 1, 12), "dandelion"),
        ((9, 1, 12), "short_grass"),
        ((2, 1, -2), "fern"),
        ((13, 1, 9), "pumpkin"),
        ((14, 1, 10), "pumpkin"),
    ):
        place(b, at, what)
