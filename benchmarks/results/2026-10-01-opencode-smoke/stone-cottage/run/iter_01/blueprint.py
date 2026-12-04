"""A stone cottage with a heavy mossy stone roof: timber-edged gables, a north
chimney stack with a hearth, a lean-to wood store and one gabled dormer."""

from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
    Region,
    Ridge,
    Role,
    RoofPlan,
    apron,
    box,
    chimney,
    door,
    dormer,
    doorway,
    floor,
    framed_opening,
    furnish,
    gable_roof,
    hearth,
    interior_wall,
    lean_to,
    light,
    light_rhythm,
    place,
    plinth,
    quoins,
    roof_trim,
    stairwell,
    wall_relief,
    weather,
    window_row,
    walls,
)
from baumeister.blueprint import BuildContext
from baumeister.style import Part, default_style

API_VERSION = 1

STYLE = default_style()
WALL = STYLE.materials(Part.WALL)
ROOF = STYLE.materials(Part.ROOF, alternate="stone")
TRIM = STYLE.materials(Part.TRIM)
PLINTH = STYLE.materials(Part.PLINTH)
FLOOR = STYLE.materials(Part.FLOOR)
FRAME = STYLE.materials(Part.FRAME)
GROUND = STYLE.materials(Part.GROUND)

GLASS_UNUSED = "glass_pane"
SHUTTERS = "dark_oak_trapdoor"

LEAN_TO_SET = MaterialSet.of("spruce_stairs", secondary="dark_oak_slab")
CHIMNEY_SET = MaterialSet.of(
    [("cobblestone", 3), ("stone_bricks", 2), ("mossy_cobblestone", 1)],
    secondary=[("mossy_cobblestone", 3), ("cobbled_deepslate", 2), ("tuff", 1)],
    trim="cobbled_deepslate_slab",
    accent="stone_bricks",
)
HEARTH_SET = MaterialSet.of("dark_oak_log", secondary="andesite", trim="dark_oak_slab")
TABLE_SET = MaterialSet.of("dark_oak_slab", secondary="stripped_spruce_log", trim="spruce_stairs")
BED_SET = MaterialSet.of("red_bed", secondary="barrel", trim="brown_carpet")
COUNTER_SET = MaterialSet.of(
    [("barrel", 2), ("crafting_table", 1)], secondary="spruce_slab"
)

STONE_FIND = ["cobblestone", "mossy_cobblestone", "andesite", "stone", "stone_bricks"]
ROOF_FIND = [
    "cobblestone_stairs",
    "mossy_cobblestone_stairs",
    "mossy_stone_brick_stairs",
    "mossy_cobblestone",
    "cobblestone",
]

GRADE = Region.sized((0, 0, 0), width=11, height=1, length=7)
SHELL = Region.sized((0, 1, 0), width=11, height=8, length=7)
DECK = Region.sized((1, 6, 1), width=9, height=1, length=5)
SCULLERY_FLOOR = Region.sized((1, 0, 1), width=3, height=1, length=5)
PARTITION = Region.sized((4, 1, 1), width=1, height=5, length=5)
STAIR = Region.sized((3, 1, 1), width=6, height=6, length=1)
STACK = Region.sized((8, 0, -2), width=3, height=17, length=3)
HEARTH_FACE = Region.sized((8, 2, 0), width=3, height=2, length=1)
LEANTO_FACE = Region.sized((0, 1, 0), width=7, height=8, length=1)
SOUTH_ROW = Region.sized((0, 3, 6), width=11, height=2, length=1)
SOUTH_DOOR_BAY = Region.sized((4, 1, 6), width=3, height=5, length=1)
WEST_DOOR_BAY = Region.sized((0, 1, 2), width=1, height=5, length=3)
EAST_WINDOW_BAY = Region.sized((10, 1, 2), width=1, height=5, length=3)
EAVE_BAND = Region.sized((-1, 9, -1), width=13, height=1, length=9)
DAMP_RING = Region.sized((-1, 0, -1), width=13, height=1, length=9)


def build(b: BuildContext) -> None:
    plan = RoofPlan.gable(SHELL, pitch=1, overhang=1, ridge=Ridge.EAST_WEST)

    floor(b, GRADE, FLOOR)
    box(b, SCULLERY_FLOOR, "packed_mud")
    walls(b, SHELL, WALL)
    quoins(b, SHELL, WALL, role=Role.TRIM)
    plinth(
        b,
        SHELL,
        PLINTH,
        courses=1,
        reserve=[SOUTH_DOOR_BAY, WEST_DOOR_BAY, EAST_WINDOW_BAY],
    )
    floor(b, DECK, FLOOR, role=Role.SECONDARY)
    interior_wall(b, PARTITION, WALL)
    doorway(b, Region.sized((4, 1, 3), width=1, height=2, length=1), FRAME)
    stairwell(
        b,
        STAIR,
        "spruce_stairs",
        facing=Direction.WEST,
        railing="spruce_fence",
        stringer="spruce_planks",
    )

    roof = gable_roof(b, SHELL, ROOF, pitch=1, overhang=1, ridge=Ridge.EAST_WEST, ends=WALL)
    roof_trim(b, roof, TRIM)
    dormer(
        b,
        Region.sized((2, plan.skin_y(3, 7) + 1, 7), width=3, height=2, length=1),
        ROOF,
        outward=Direction.SOUTH,
        walls=WALL,
        overhang=1,
    )
    lean_to(
        b,
        LEANTO_FACE,
        LEAN_TO_SET,
        outward=Direction.NORTH,
        depth=3,
        overhang=1,
        posts="dark_oak_log",
        plate=True,
    )
    dormer(
        b,
        Region.sized((5, plan.skin_y(7, -1) + 1, -1), width=3, height=2, length=1),
        ROOF,
        outward=Direction.NORTH,
        walls=WALL,
        overhang=1,
    )

    apron(b, GRADE, GROUND, margin=3, path=Direction.SOUTH, path_width=3)
    chimney(b, STACK, CHIMNEY_SET, batter=1, flue=False)
    hearth(b, HEARTH_FACE, HEARTH_SET, outward=Direction.SOUTH, fire="campfire")

    door(b, (5, 1, 6), Direction.SOUTH, material="spruce_door")
    framed_opening(
        b,
        Region.sized((5, 1, 6), width=1, height=2, length=1),
        FRAME,
        outward=Direction.SOUTH,
        glazing=None,
    )
    door(b, (0, 1, 3), Direction.WEST, material="spruce_door")
    framed_opening(
        b,
        Region.sized((0, 1, 3), width=1, height=2, length=1),
        FRAME,
        outward=Direction.WEST,
        glazing=None,
    )
    for hole, outward in [
        (Region.sized((1, 4, 6), width=1, height=2, length=1), Direction.SOUTH),
        (Region.sized((9, 4, 6), width=1, height=2, length=1), Direction.SOUTH),
        (Region.sized((0, 7, 3), width=1, height=2, length=1), Direction.WEST),
        (Region.sized((10, 7, 3), width=1, height=2, length=1), Direction.EAST),
        (Region.sized((1, 7, 6), width=1, height=2, length=1), Direction.SOUTH),
        (Region.sized((10, 4, 3), width=1, height=2, length=1), Direction.EAST),
        (Region.sized((0, 4, 5), width=1, height=2, length=1), Direction.WEST),
    ]:
        framed_opening(b, hole, FRAME, outward=outward, shutters=SHUTTERS)
    wall_relief(
        b,
        SHELL.face(Direction.SOUTH),
        WALL,
        outward=Direction.SOUTH,
        reserve=[
            Region.sized((0, 1, 6), width=3, height=8, length=1),
            Region.sized((4, 1, 6), width=3, height=8, length=1),
            Region.sized((8, 1, 6), width=3, height=8, length=1),
        ],
        outset=1,
        pitch=4,
        margin=0,
        role=Role.TRIM,
    )
    wall_relief(
        b,
        SHELL.face(Direction.EAST),
        WALL,
        outward=Direction.EAST,
        reserve=Region.sized((10, 1, 2), width=1, height=8, length=3),
        outset=1,
        pitch=4,
        margin=0,
        role=Role.TRIM,
    )

    furnish(
        b,
        Region.sized((6, 1, 2), width=3, height=2, length=2),
        TABLE_SET,
        cluster=Cluster.TABLE,
        facing=Direction.EAST,
    )
    furnish(
        b,
        Region.sized((1, 7, 3), width=2, height=1, length=3),
        BED_SET,
        cluster=Cluster.BED,
        facing=Direction.NORTH,
    )
    furnish(
        b,
        Region.sized((1, 1, 1), width=3, height=2, length=1),
        COUNTER_SET,
        cluster=Cluster.COUNTER,
        facing=Direction.SOUTH,
    )

    light_rhythm(b, Region.sized((5, 1, 1), width=5, height=5, length=5))
    light(b, (9, 5, 5), "lantern[hanging=true]")
    light_rhythm(b, Region.sized((1, 7, 1), width=9, height=2, length=5), "lantern")
    light(b, (2, 5, 3), "lantern[hanging=true]")

    place(b, (10, 1, 8), "spruce_fence")
    place(b, (10, 2, 8), "spruce_fence")
    place(b, (10, 3, 8), "lantern")
    place(b, (4, 8, 7), "lantern[hanging=true]")
    place(b, (1, 1, -2), "oak_log[axis=z]")
    place(b, (1, 2, -2), "oak_log[axis=z]")
    place(b, (3, 1, -2), "barrel")
    place(b, (8, 1, 1), "potted_fern")
    place(b, (2, 7, 5), "potted_dandelion")
    for at, plant in [
        ((-2, 1, 3), "fern"),
        ((-1, 1, 6), "poppy"),
        ((3, 1, 8), "short_grass"),
        ((7, 1, 8), "dandelion"),
        ((12, 1, 2), "short_grass"),
        ((11, 1, -2), "fern"),
    ]:
        place(b, at, plant)

    for cell in [
        (5, 9, 7),
        (9, 9, 7),
        (11, 9, 1),
        (11, 9, 5),
        (-1, 9, 1),
        (-1, 9, 5),
        (3, 9, -1),
        (3, 8, -1),
        (5, 8, 7),
        (9, 8, 7),
        (11, 8, 1),
        (11, 8, 5),
        (-1, 8, 1),
        (-1, 8, 5),
    ]:
        box(b, Region.sized(cell, width=1, height=1, length=1), "air")

    weather(
        b,
        Region.sized((0, 1, 0), width=11, height=2, length=7),
        WALL,
        chance=0.6,
        cluster=2,
        find=STONE_FIND,
        role=Role.SECONDARY,
    )
    weather(b, SHELL, WALL, chance=0.05, cluster=1, find=STONE_FIND, role=Role.ACCENT)
    weather(
        b,
        EAVE_BAND,
        ROOF,
        chance=0.55,
        cluster=2,
        reshape=True,
        find=ROOF_FIND,
        role=Role.ACCENT,
    )
    weather(
        b,
        roof,
        ROOF,
        chance=0.12,
        cluster=2,
        reshape=True,
        find=ROOF_FIND,
        role=Role.ACCENT,
    )
    weather(
        b,
        DAMP_RING,
        GROUND,
        chance=0.35,
        cluster=2,
        find="grass_block",
        role=Role.ACCENT,
    )
