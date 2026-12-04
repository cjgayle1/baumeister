"""A stone well house over a lined well shaft with a windlass, and a timber storage shed beside it."""

from baumeister.api import (
    Direction,
    MaterialSet,
    Region,
    Ridge,
    Role,
    lean_to,
    apron,
    beam,
    box,
    door,
    doorway,
    floor,
    framed_opening,
    furnish,
    Cluster,
    gable_roof,
    light,
    pillar,
    place,
    plinth,
    roof_trim,
    walls,
    weather,
)
from baumeister.blueprint import BuildContext

API_VERSION = 1

# Palette, chosen part by part.
STONE = MaterialSet.of(
    [("cobblestone", 4), ("mossy_cobblestone", 1), ("andesite", 1)],
    trim="stripped_spruce_log",
)
BASE = MaterialSet.of("stone_bricks", trim="stone_brick_slab")
WELL_STONE = MaterialSet.of([("stone_bricks", 3), ("mossy_stone_bricks", 1), ("cracked_stone_bricks", 1)])
TIMBER = "stripped_spruce_log"
SHED_BOARDS = "spruce_planks"
SLATE = MaterialSet.of("deepslate_tile_stairs", secondary="deepslate_tile_slab", trim="deepslate_tile_slab")
SLATE_TRIM = MaterialSet.of("spruce_stairs", secondary="spruce_slab", trim="deepslate_tiles")
ROOF = MaterialSet.of("spruce_stairs", secondary="spruce_slab", trim="spruce_slab")
FRAME = MaterialSet.of("stripped_spruce_log", secondary="spruce_slab")
TRIM = MaterialSet.of("dark_oak_stairs", secondary="spruce_slab", trim="dark_oak_slab")
SILL = MaterialSet.of("stone_bricks", secondary="stone_brick_slab")
GROUND = MaterialSet.of(
    [("grass_block", 6), ("coarse_dirt", 1)], secondary="dirt", trim=[("gravel", 2), ("dirt_path", 3)]
)

# Well house: 7 x 7, walls y 0..4 standing on a stone floor at grade.
WELL = Region.sized((0, 0, 0), width=7, height=5, length=7)
# Shed: 5 x 5, east of the well house across a three-cell yard.
SHED = Region.sized((11, 0, 1), width=5, height=5, length=5)


def build(b: BuildContext) -> None:
    # Ground around both buildings, one apron each so the path leaves each door.
    apron(b, WELL, GROUND, margin=2, depth=2, path=Direction.SOUTH, path_width=3)
    apron(b, SHED, GROUND, margin=3, depth=2, path=Direction.WEST, path_width=1)

    # ---- Well house -------------------------------------------------------
    # Half-open: a stone parapet a course and a half high, posts carrying a timber plate,
    # and open bays between them so the well and its windlass read from outside.
    floor(b, WELL, "stone_bricks")
    shell = Region.corners((0, 1, 0), (6, 5, 6))
    walls(b, Region.corners((0, 1, 0), (6, 1, 6)), BASE)
    walls(b, Region.corners((0, 2, 0), (6, 2, 6)), "stone_brick_slab")
    walls(b, shell.face(Direction.UP), TIMBER)
    posts = [(0, 0), (6, 0), (0, 6), (6, 6), (3, 0), (0, 3), (6, 3), (2, 6), (4, 6)]
    for x, z in posts:
        pillar(b, Region.corners((x, 1, z), (x, 4, z)), TIMBER)
    # The way in: a gap in the south parapet between two posts, with a step.
    entrance = Region.corners((3, 1, 6), (3, 2, 6))
    doorway(b, entrance)

    roof = gable_roof(b, shell, SLATE, pitch=1, overhang=1, ridge=Ridge.NORTH_SOUTH, ends=STONE)
    roof_trim(b, roof, SLATE_TRIM)

    # The well: a lined shaft down into the ground, a curb above the floor, water in the eye.
    box(b, Region.corners((2, -2, 2), (4, 2, 4)), WELL_STONE)
    box(b, Region.corners((3, 0, 3), (3, 2, 3)), "air")
    box(b, Region.corners((3, -2, 3), (3, -1, 3)), "water")
    # Windlass: two posts on the curb carrying a log axle, a chain dropping into the eye.
    pillar(b, Region.corners((2, 3, 3), (2, 4, 3)), "spruce_fence")
    pillar(b, Region.corners((4, 3, 3), (4, 4, 3)), "spruce_fence")
    beam(b, Region.corners((0, 5, 3), (6, 5, 3)), "stripped_spruce_log")
    place(b, (3, 4, 3), "iron_chain")
    # Lanterns hang from the axle either side of the windlass.
    light(b, (1, 4, 3), "lantern[hanging=true]")
    light(b, (5, 4, 3), "lantern[hanging=true]")
    # A trough by the entrance and a barrel and a composter in the yard.
    place(b, (5, 1, 7), "water_cauldron")
    place(b, (10, 1, 6), "barrel")
    place(b, (10, 1, 0), "composter")

    # ---- Shed -------------------------------------------------------------
    floor(b, SHED, "spruce_planks")
    shed_shell = Region.corners((11, 1, 1), (15, 4, 5))
    walls(b, shed_shell, SHED_BOARDS)
    walls(b, shed_shell.face(Direction.DOWN), STONE)
    walls(b, shed_shell.face(Direction.UP), TIMBER)
    for post in shed_shell.corners_at():
        pillar(b, post, "spruce_log")
    door(b, (11, 1, 3), Direction.WEST, "spruce_door")
    framed_opening(b, Region.corners((11, 1, 3), (11, 2, 3)), FRAME, outward=Direction.WEST,
                   glazing=None)
    framed_opening(b, Region.corners((13, 2, 1), (13, 2, 1)), FRAME, outward=Direction.NORTH)
    framed_opening(b, Region.corners((13, 2, 5), (13, 2, 5)), FRAME, outward=Direction.SOUTH)
    shed_roof_region = gable_roof(b, shed_shell, ROOF, pitch=1, overhang=1, ends=SHED_BOARDS)
    roof_trim(b, shed_roof_region, TRIM)
    furnish(b, Region.corners((14, 1, 2), (14, 2, 4)), MaterialSet.of(["barrel", "barrel", "composter"], secondary="spruce_slab"),
            cluster=Cluster.COUNTER, facing=Direction.WEST)
    light(b, (14, 3, 3), "lantern")
    # A log store leaning on the shed's east wall, with the split wood stacked under it.
    lean_to(b, shed_shell.face(Direction.EAST), ROOF, outward=Direction.EAST, depth=2,
            posts="spruce_fence", plate=False)
    for z in (2, 3, 4):
        pillar(b, Region.corners((16, 1, z), (16, 2, z)), "oak_log")
