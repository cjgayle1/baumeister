"""A stone cottage with a mossy roof: a cobblestone hall under a mossy stone
roof edged in dark oak, a hearth stack straddling the west gable, a lean-to
woodstore on the north side and a dormer lighting the south slope."""

from baumeister.blueprint import BuildContext
from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
    Region,
    Role,
    RoofPlan,
    apron,
    chimney,
    door,
    dormer,
    doorway,
    floor,
    framed_opening,
    furnish,
    gable_roof,
    hearth,
    lean_to,
    light,
    light_rhythm,
    place,
    plinth,
    quoins,
    roof_trim,
    walls,
    weather,
)
from baumeister.style import Part, default_style

API_VERSION = 1

STYLE = default_style()
WALL = STYLE.materials(Part.WALL)
ROOF = STYLE.materials(Part.ROOF, alternate="stone")
TRIM = STYLE.materials(Part.TRIM)
PLINTH = STYLE.materials(Part.PLINTH)
FLAGS = STYLE.materials(Part.FLOOR)
FRAME = STYLE.materials(Part.FRAME)
GROUND = STYLE.materials(Part.GROUND)

CHIMNEY = MaterialSet.of(WALL, trim="cobbled_deepslate_slab", accent="mossy_cobblestone")
HEARTH = MaterialSet.of(FRAME, secondary="cobbled_deepslate")
BED = MaterialSet.of("red_bed", secondary="barrel", trim="brown_carpet")
TABLE = MaterialSet.of("dark_oak_slab", secondary="dark_oak_log", trim="spruce_stairs")
COUNTER = MaterialSet.of(
    [("barrel", 2), ("crafting_table", 1), ("furnace", 1)], secondary="spruce_slab"
)

STONE_STAIRS = [
    "mossy_cobblestone_stairs",
    "cobblestone_stairs",
    "mossy_stone_brick_stairs",
]
PLAIN_STONE = ["cobblestone", "andesite", "stone"]

WALLS = Region.sized((0, 1, 0), width=11, height=5, length=7)
ROOM_FLOOR = Region.sized((1, 1, 1), width=9, height=1, length=5)
LOW_BAND = Region.sized((0, 1, 0), width=11, height=2, length=7)
DOOR_HOLE = Region.sized((5, 2, 6), width=1, height=2, length=1)
DOOR_BAY = DOOR_HOLE.outset(1, y=0)
EAST_HOLE = Region.sized((10, 2, 3), width=1, height=2, length=1)
NORTH_BAND = Region.sized((2, 1, 0), width=7, height=5, length=1)
BACK_DOOR = Region.sized((4, 2, 0), width=1, height=2, length=1)
PORCH_BAND = Region.sized((4, 1, 6), width=3, height=5, length=1)
DORMER_FACE = Region.sized((4, 7, 7), width=3, height=2, length=1)
STACK = Region.sized((-1, 1, 1), width=3, height=13, length=5)
STACK_FOOT = Region.sized((-1, 1, 1), width=3, height=6, length=5)
HEARTH_FACE = Region.sized((1, 2, 1), width=1, height=4, length=5)
TURF = Region.sized((-3, 1, -3), width=17, height=1, length=13)
LIGHT_ZONE = Region.sized((1, 2, 1), width=6, height=3, length=5)
BED_NOOK = Region.sized((7, 2, 1), width=2, height=1, length=3)
TABLE_SPOT = Region.sized((3, 2, 3), width=2, height=2, length=3)
COUNTER_RUN = Region.sized((9, 2, 1), width=1, height=2, length=4)


def build(b: BuildContext) -> None:
    plan = RoofPlan.gable(WALLS, pitch=1, overhang=1)
    print("roof eave", plan.eave_y, "ridge", plan.ridge_y, "skin at z5", plan.skin_y(5, 5))

    apron(b, WALLS, GROUND, margin=3, depth=1, path=Direction.SOUTH, path_width=3)
    walls(b, WALLS, WALL)
    quoins(b, WALLS, WALL, role=Role.TRIM)
    weather(b, LOW_BAND, WALL, chance=0.65, cluster=2, role=Role.SECONDARY, find=PLAIN_STONE)
    plinth(b, WALLS, PLINTH, courses=1, reserve=DOOR_BAY)
    floor(b, ROOM_FLOOR, FLAGS)

    door(b, (5, 2, 6), Direction.SOUTH, "spruce_door", opened=True)
    framed_opening(b, DOOR_HOLE, FRAME, outward=Direction.SOUTH, glazing=None, sill=True)
    framed_opening(b, Region.sized((2, 2, 6), width=1, height=2, length=1), FRAME,
                   outward=Direction.SOUTH, shutters="dark_oak_trapdoor")
    framed_opening(b, Region.sized((8, 2, 6), width=1, height=2, length=1), FRAME,
                   outward=Direction.SOUTH, shutters="dark_oak_trapdoor")
    framed_opening(b, EAST_HOLE, FRAME, outward=Direction.EAST,
                   shutters="dark_oak_trapdoor")

    roof = gable_roof(b, WALLS, ROOF, pitch=1, overhang=1, ends=WALL)
    roof_trim(b, roof, TRIM)
    dormer(b, DORMER_FACE, ROOF, outward=Direction.SOUTH, walls=WALL, overhang=1)

    chimney(b, STACK, CHIMNEY, batter=1, firebox=Direction.EAST, hearth=2, fire=None)
    hearth(b, HEARTH_FACE, HEARTH, outward=Direction.EAST, fire="campfire")
    lean_to(b, NORTH_BAND, TRIM, outward=Direction.NORTH, depth=3, posts=FRAME)
    doorway(b, BACK_DOOR, FRAME)
    lean_to(b, PORCH_BAND, TRIM, outward=Direction.SOUTH, depth=2, posts=FRAME,
            plate=False)

    furnish(b, BED_NOOK, BED, cluster=Cluster.BED, facing=Direction.SOUTH)
    furnish(b, TABLE_SPOT, TABLE, cluster=Cluster.TABLE, facing=Direction.NORTH)
    furnish(b, COUNTER_RUN, COUNTER, cluster=Cluster.COUNTER, facing=Direction.WEST)
    light_rhythm(b, LIGHT_ZONE, "lantern", pitch=4, margin=1)
    light(b, (8, 2, 4), "lantern")
    place(b, (6, 2, 5), "wall_torch", facing=Direction.NORTH)

    place(b, (4, 2, -2), "hay_block")
    place(b, (5, 2, -2), "hay_block")
    place(b, (3, 2, -2), "spruce_log[axis=z]")
    place(b, (3, 3, -2), "spruce_log[axis=z]")

    weather(b, roof, ROOF, chance=0.16, cluster=2, find=STONE_STAIRS, reshape=True,
            role=Role.ACCENT)
    weather(b, roof.face(Direction.DOWN), ROOF, chance=0.55, cluster=2, find=STONE_STAIRS,
            reshape=True, role=Role.ACCENT)
    weather(b, STACK_FOOT, CHIMNEY, chance=0.3, cluster=2, role=Role.SECONDARY,
            find=PLAIN_STONE + ["stone_bricks", "mossy_cobblestone"])
    weather(b, WALLS, WALL, chance=0.06, cluster=1, role=Role.ACCENT,
            find=PLAIN_STONE + ["stone_bricks"])
    weather(b, TURF, GROUND, chance=0.1, cluster=2, find="grass_block", role=Role.ACCENT)

    place(b, (12, 2, 2), "short_grass")
    place(b, (-2, 2, 8), "fern")
    place(b, (9, 2, 8), "poppy")
    place(b, (-3, 2, 6), "dandelion")
    place(b, (12, 2, 6), "cornflower")
    place(b, (7, 2, 9), "oak_fence")
    light(b, (7, 3, 9), "lantern")
