"""A two-storey jettied timber-framed house with an attic under a steep gable.

Ground storey on a cobble sill course, plaster panels between dark oak posts that stand
proud of the face; the upper storey jetties out one cell over the long sides, carried on
the joist ends; an attic in the roof lit from the gables and two dormers; a stone stack
on the east gable with a kitchen fireplace.
"""

from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
    Region,
    RoofPlan,
    apron,
    beam,
    chimney,
    door,
    doorway,
    dormer,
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
    replace,
    roof_trim,
    stairwell,
    walls,
    window,
    weather,
)
from baumeister.blueprint import BuildContext

API_VERSION = 1

# --- palette -------------------------------------------------------------------------
PLASTER = "calcite"
TIMBER = "dark_oak_log"
STONE = MaterialSet.of([("cobblestone", 3), ("mossy_cobblestone", 1)])
ROOF = MaterialSet.of("spruce_stairs", trim="dark_oak_planks")
DORMER_ROOF = MaterialSet.of("spruce_stairs", trim="spruce_planks")
ROOF_TRIM = MaterialSet.of("dark_oak_stairs", secondary="dark_oak_slab", trim="dark_oak_planks")
FRAME = MaterialSet.of(TIMBER, secondary="spruce_slab")
SASH = MaterialSet.of(PLASTER, secondary="spruce_slab")  # jambs lost in the panel
SHUTTER = "spruce_trapdoor"
FLOOR_LOW = "oak_planks"
FLOOR_UP = "spruce_planks"
STACK = MaterialSet.of(
    [("cobblestone", 3), ("stone_bricks", 1)],
    secondary="bricks",
    trim="stone_brick_slab",
    accent="bricks",
)

# --- massing -------------------------------------------------------------------------
W, L = 15, 9  # ground footprint, x by z
X0, X1 = 0, W - 1
Z0, Z1 = 0, L - 1

SILL = Region.corners((X0, 0, Z0), (X1, 0, Z1))  # stone sill course / ground deck
GROUND = Region.corners((X0, 1, Z0), (X1, 4, Z1))  # ground storey walls
JETTY_DECK = Region.corners((X0, 5, Z0 - 1), (X1, 5, Z1 + 1))
UPPER = Region.corners((X0, 6, Z0 - 1), (X1, 11, Z1 + 1))  # upper storey + attic knee wall
ATTIC_DECK = Region.corners((X0 + 1, 10, Z0), (X1 - 1, 10, Z1))
BASE = Region.corners((X0, 0, Z0), (X1, 4, Z1))

# posts standing proud of the face, by position along each side
LONG_POSTS = (0, 5, 9, 14)
GROUND_END_POSTS = (0, 4, 8)
UPPER_END_POSTS = (-1, 4, 9)
STACK_Z = (3, 5)
WELL_RAILS = ((3, 6, 1),)


def horizontal_ring(b: BuildContext, y: int, x0: int, z0: int, x1: int, z1: int) -> None:
    """A timber plate or sill beam round a storey, grain laid along each side."""
    beam(b, Region.corners((x0, y, z0), (x1, y, z0)), f"{TIMBER}[axis=x]")
    beam(b, Region.corners((x0, y, z1), (x1, y, z1)), f"{TIMBER}[axis=x]")
    beam(b, Region.corners((x0, y, z0 + 1), (x0, y, z1 - 1)), f"{TIMBER}[axis=z]")
    beam(b, Region.corners((x1, y, z0 + 1), (x1, y, z1 - 1)), f"{TIMBER}[axis=z]")


def proud_posts(b: BuildContext, shell: Region, y0: int, y1: int, end_posts) -> None:
    """Dark oak posts one cell proud of every face of a storey: the frame showing."""
    (x0, _, z0), (x1, _, z1) = shell.min, shell.max
    for x in LONG_POSTS:
        pillar(b, Region.corners((x, y0, z0 - 1), (x, y1, z0 - 1)), TIMBER)
        pillar(b, Region.corners((x, y0, z1 + 1), (x, y1, z1 + 1)), TIMBER)
    for z in end_posts:
        if z in (z0, z1):
            continue  # the long-side corner posts already turn the corner
        pillar(b, Region.corners((x0 - 1, y0, z), (x0 - 1, y1, z)), TIMBER)
        if not (STACK_Z[0] - 1 <= z <= STACK_Z[1] + 1):  # the stack stands on the east gable
            pillar(b, Region.corners((x1 + 1, y0, z), (x1 + 1, y1, z)), TIMBER)


def ground_window(b: BuildContext, a, c, outward: Direction) -> None:
    """A casement in a plaster panel: slab sill and open shutters, no jambs of its own."""
    framed_opening(b, Region.corners(a, c), SASH, outward=outward, shutters=SHUTTER)


def upper_window(b: BuildContext, a, c) -> None:
    """A light set straight into the panel between two studs, under the top plate."""
    window(b, Region.corners(a, c), "glass_pane")


def build(b: BuildContext) -> None:
    # ground, stone sill course and the ground-storey shell
    apron(
        b,
        BASE,
        MaterialSet.of("grass_block", secondary="dirt", trim="dirt_path"),
        margin=3,
        path=Direction.SOUTH,
        path_width=3,
    )
    walls(b, SILL, STONE)
    floor(b, SILL.inset(1, y=0), FLOOR_LOW)
    walls(b, GROUND, PLASTER)

    # ground openings, before the plates so the top plate is their lintel
    door(b, (7, 1, Z1), Direction.SOUTH, "spruce_door")
    framed_opening(
        b, Region.corners((7, 1, Z1), (7, 2, Z1)), FRAME, outward=Direction.SOUTH, glazing=None
    )
    door(b, (11, 1, Z0), Direction.NORTH, "spruce_door")
    framed_opening(
        b, Region.corners((11, 1, Z0), (11, 2, Z0)), FRAME, outward=Direction.NORTH, glazing=None
    )
    ground_window(b, (2, 2, Z1), (3, 3, Z1), Direction.SOUTH)
    ground_window(b, (11, 2, Z1), (12, 3, Z1), Direction.SOUTH)
    ground_window(b, (2, 2, Z0), (3, 3, Z0), Direction.NORTH)
    ground_window(b, (X0, 2, 2), (X0, 3, 2), Direction.WEST)
    ground_window(b, (X0, 2, 6), (X0, 3, 6), Direction.WEST)
    horizontal_ring(b, 4, X0, Z0, X1, Z1)  # top plate

    # jettied first floor: deck oversails north and south, joist ends in log
    floor(b, JETTY_DECK, FLOOR_UP)
    horizontal_ring(b, 5, X0, Z0 - 1, X1, Z1 + 1)
    walls(b, UPPER, PLASTER)
    horizontal_ring(b, 9, X0, Z0 - 1, X1, Z1 + 1)  # top plate / attic girt
    floor(b, ATTIC_DECK, FLOOR_UP)

    zn, zs = Z0 - 1, Z1 + 1
    for x0, x1 in ((2, 3), (11, 12)):
        upper_window(b, (x0, 6, zs), (x1, 8, zs))
        upper_window(b, (x0, 6, zn), (x1, 8, zn))
    upper_window(b, (7, 6, zs), (7, 8, zs))
    upper_window(b, (7, 6, zn), (7, 8, zn))
    upper_window(b, (X0, 6, 1), (X0, 8, 2))
    upper_window(b, (X0, 6, 6), (X0, 8, 7))
    upper_window(b, (X1, 6, 0), (X1, 8, 0))
    upper_window(b, (X1, 6, 8), (X1, 8, 8))

    # the frame standing proud
    proud_posts(b, GROUND, 1, 4, GROUND_END_POSTS)
    proud_posts(b, UPPER, 6, 11, UPPER_END_POSTS)

    # roof
    roof = gable_roof(b, UPPER, ROOF, pitch=1, overhang=1, ends=PLASTER)
    plan = RoofPlan.gable(UPPER, pitch=1, overhang=1)
    # king post and collar in the west gable, collar in the east
    pillar(b, Region.corners((X0, 12, 4), (X0, plan.ridge_y - 1, 4)), TIMBER)
    for x in (X0, X1):
        beam(b, Region.corners((x, 14, 1), (x, 14, 7)), f"{TIMBER}[axis=z]")
    ground_window(b, (X0, 12, 2), (X0, 13, 2), Direction.WEST)
    ground_window(b, (X0, 12, 6), (X0, 13, 6), Direction.WEST)
    roof_trim(b, roof, ROOF_TRIM, fascia=False)

    # wall dormers standing on the eave over the outer bays, two to a slope
    for z, d in ((zs + 1, Direction.SOUTH), (zn - 1, Direction.NORTH)):
        for x0 in (2, 10):
            y = plan.skin_y(x0 + 1, z) + 1
            dormer(
                b,
                Region.corners((x0, y, z), (x0 + 2, y + 2, z)),
                DORMER_ROOF,
                outward=d,
                walls=PLASTER,
            )
            for x in (x0, x0 + 2):  # corner studs on the dormer front
                replace(b, Region.corners((x, y, z), (x, y + 2, z)), PLASTER, TIMBER)

    # chimney on the east gable with the kitchen fire
    stack = Region.corners((X1 - 1, 0, STACK_Z[0]), (X1 + 1, plan.ridge_y + 3, STACK_Z[1]))
    chimney(b, stack, STACK, batter=1, firebox=Direction.WEST, hearth=1)
    hearth(
        b,
        Region.corners((X1 - 1, 1, STACK_Z[0]), (X1 - 1, 3, STACK_Z[1])),
        MaterialSet.of(TIMBER, secondary="bricks", trim="spruce_slab"),
        outward=Direction.WEST,
    )
    # the firebox back is the stack's outer face too: dress it as the shaft is
    replace(
        b,
        Region.corners((X1 + 1, 1, STACK_Z[0]), (X1 + 1, 3, STACK_Z[1])),
        "bricks",
        "stone_bricks",
    )

    # stone plinth round the ground storey, the doors kept clear
    plinth(
        b,
        BASE,
        STONE,
        courses=1,
        reserve=[
            Region.corners((6, 0, Z1), (8, 3, Z1)),
            Region.corners((10, 0, Z0), (12, 3, Z0)),
        ],
    )

    # --- interior -------------------------------------------------------------------
    # ground: hall with the stair (west), kitchen (east)
    interior_wall(b, Region.corners((9, 1, 1), (9, 4, 7)), PLASTER)
    doorway(b, Region.corners((9, 1, 5), (9, 2, 5)), TIMBER)
    stairwell(
        b,
        Region.corners((2, 1, 1), (6, 5, 1)),
        MaterialSet.of("spruce_stairs", secondary="spruce_planks"),
        facing=Direction.EAST,
    )
    furnish(
        b,
        Region.corners((2, 1, 4), (4, 2, 5)),
        MaterialSet.of("spruce_slab", secondary="dark_oak_fence", trim="spruce_stairs"),
        cluster=Cluster.TABLE,
        facing=Direction.EAST,
    )
    furnish(
        b,
        Region.corners((10, 1, 7), (12, 2, 7)),
        MaterialSet.of(
            [("barrel", 2), ("crafting_table", 1), ("smoker", 1)], secondary="spruce_slab"
        ),
        cluster=Cluster.COUNTER,
        facing=Direction.NORTH,
    )
    light_rhythm(b, Region.corners((1, 1, 2), (8, 4, 7)), pitch=4)
    light_rhythm(b, Region.corners((10, 1, 1), (12, 4, 7)), pitch=4)

    # upper: landing along the north, two chambers to the south
    interior_wall(b, Region.corners((1, 6, 2), (13, 9, 2)), PLASTER)
    interior_wall(b, Region.corners((7, 6, 3), (7, 9, 8)), PLASTER)
    doorway(b, Region.corners((4, 6, 2), (4, 7, 2)), TIMBER)
    doorway(b, Region.corners((10, 6, 2), (10, 7, 2)), TIMBER)
    stairwell(
        b,
        Region.corners((8, 6, 0), (12, 10, 0)),
        MaterialSet.of("spruce_stairs", secondary="spruce_planks"),
        facing=Direction.EAST,
    )
    furnish(
        b,
        Region.corners((2, 6, 7), (3, 6, 8)),
        MaterialSet.of("red_bed", secondary="barrel"),
        cluster=Cluster.BED,
        facing=Direction.NORTH,
    )
    furnish(
        b,
        Region.corners((9, 6, 7), (10, 6, 8)),
        MaterialSet.of("blue_bed", secondary="barrel"),
        cluster=Cluster.BED,
        facing=Direction.NORTH,
    )
    light_rhythm(b, Region.corners((1, 6, 3), (6, 9, 8)), pitch=4)
    light_rhythm(b, Region.corners((8, 6, 3), (12, 9, 8)), pitch=4)
    light(b, (2, 9, 1), "lantern[hanging=true]")

    # attic: a loft under the ridge
    furnish(
        b,
        Region.corners((1, 11, 3), (3, 11, 4)),
        MaterialSet.of("white_bed", secondary="barrel", trim="brown_carpet"),
        cluster=Cluster.BED,
        facing=Direction.EAST,
    )
    place(b, (6, 11, 4), "chest")
    light_rhythm(b, Region.corners((2, 11, 2), (11, 13, 6)), "lantern", pitch=4)

    # rails along the open edges of the two wells, the landings left open
    for at in WELL_RAILS:
        place(b, at, "dark_oak_fence")

    # age the stone a little
    weather(
        b,
        Region.corners((X0 - 2, 0, Z0 - 2), (X1 + 2, 0, Z1 + 2)),
        "mossy_cobblestone",
        chance=0.2,
        cluster=1,
        find="cobblestone",
    )
