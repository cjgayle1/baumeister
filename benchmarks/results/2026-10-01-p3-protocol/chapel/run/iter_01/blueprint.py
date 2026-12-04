"""A small stone chapel: buttressed nave, east chancel and a west bell tower with a spire."""

from baumeister.api import (
    Direction,
    MaterialSet,
    Region,
    Ridge,
    RoofPlan,
    apron,
    beam,
    box,
    ceiling,
    door,
    doorway,
    floor,
    framed_opening,
    gable_roof,
    hip_roof,
    ladder,
    light,
    pillar,
    place,
    plinth,
    quoins,
    walls,
    weather,
)
from baumeister.blueprint import BuildContext

API_VERSION = 1

# palette ---------------------------------------------------------------
STONE = MaterialSet.of(
    [("stone_bricks", 6), ("mossy_stone_bricks", 2), ("cracked_stone_bricks", 1)],
    trim="polished_andesite",
)
DRESSED = MaterialSet.of("polished_andesite", secondary="stone_brick_slab")
ROOF = MaterialSet.of("deepslate_tile_stairs", secondary="deepslate_tiles", trim="deepslate_tiles")
BASE = MaterialSet.of("cobblestone", trim="stone_brick_slab")
GROUND = MaterialSet.of("grass_block", secondary="dirt", trim=[("gravel", 3), ("dirt_path", 1)])

# regions -----------------------------------------------------------------
NAVE = Region.corners((0, 1, 0), (14, 6, 8))
CHANCEL = Region.corners((15, 1, 2), (19, 5, 6))
TOWER = Region.corners((-4, 1, 2), (0, 21, 6))
SITE = Region.corners((-4, 0, 0), (19, 0, 8))

BELFRY_Y = 16
SPIRE_PITCH = 4  # deck of the bell chamber
WINDOW_X = (3, 7, 11)
BUTTRESS_X = (5, 9)


def buttress(b: BuildContext, x: int, side: Direction) -> None:
    """A stepped buttress against a long nave wall, rising to a pinnacle past the eave."""
    step = -1 if side == Direction.NORTH else 1
    wall_z = 0 if side == Direction.NORTH else 8
    facing = side.opposite
    z1, z2, z3 = (wall_z + step * n for n in (1, 2, 3))
    pillar(b, Region.corners((x, 1, z3), (x, 2, z3)), STONE)
    place(b, (x, 3, z3), f"stone_brick_stairs[facing={facing}]")
    pillar(b, Region.corners((x, 1, z1), (x, 6, z1)), STONE)
    pillar(b, Region.corners((x, 1, z2), (x, 10, z2)), STONE)
    place(b, (x, 11, z2), "stone_brick_wall")


def build(b: BuildContext) -> None:
    # ground and floors
    apron(b, SITE, GROUND, margin=2, path=Direction.WEST, path_width=3)
    floor(b, Region.corners((0, 0, 0), (19, 0, 8)), "polished_andesite")
    floor(b, Region.corners((-4, 0, 2), (0, 0, 6)), "polished_andesite")
    # corners of the site box outside the plan get turf
    floor(b, Region.corners((15, 0, 0), (19, 0, 1)), "grass_block")
    floor(b, Region.corners((15, 0, 7), (19, 0, 8)), "grass_block")
    floor(b, Region.corners((-4, 0, 0), (-1, 0, 1)), "grass_block")
    floor(b, Region.corners((-4, 0, 7), (-1, 0, 8)), "grass_block")
    # nave aisle in spruce
    floor(b, Region.corners((1, 0, 4), (16, 0, 4)), "spruce_planks")

    # nave
    walls(b, NAVE, STONE)
    quoins(b, NAVE, DRESSED)
    for x in BUTTRESS_X:
        buttress(b, x, Direction.NORTH)
        buttress(b, x, Direction.SOUTH)
    for x in WINDOW_X:
        framed_opening(b, Region.corners((x, 2, 0), (x, 4, 0)), DRESSED, outward=Direction.NORTH)
        framed_opening(b, Region.corners((x, 2, 8), (x, 4, 8)), DRESSED, outward=Direction.SOUTH)
    gable_roof(b, NAVE, ROOF, pitch=2, overhang=1, ridge=Ridge.EAST_WEST, ends=STONE)

    # chancel
    walls(b, CHANCEL, STONE)
    quoins(b, CHANCEL, DRESSED)
    framed_opening(b, Region.corners((19, 2, 4), (19, 4, 4)), DRESSED, outward=Direction.EAST)
    framed_opening(b, Region.corners((17, 2, 2), (17, 3, 2)), DRESSED, outward=Direction.NORTH)
    framed_opening(b, Region.corners((17, 2, 6), (17, 3, 6)), DRESSED, outward=Direction.SOUTH)
    gable_roof(b, CHANCEL, ROOF, pitch=2, overhang=1, ridge=Ridge.EAST_WEST, ends=STONE)
    # chancel arch through the doubled wall
    doorway(b, Region.corners((14, 1, 3), (14, 3, 5)))
    doorway(b, Region.corners((15, 1, 3), (15, 3, 5)))

    # tower
    walls(b, TOWER, STONE)
    box(b, TOWER.inset(1, y=0).moved(y=0), "air")
    quoins(b, TOWER, DRESSED)
    # battered base on the three free sides, open at the door
    beam(b, Region.corners((-5, 1, 1), (-1, 1, 1)), BASE)
    beam(b, Region.corners((-5, 1, 7), (-1, 1, 7)), BASE)
    beam(b, Region.corners((-5, 1, 2), (-5, 1, 3)), BASE)
    beam(b, Region.corners((-5, 1, 5), (-5, 1, 6)), BASE)
    # string course between the stages
    walls(b, Region.corners((-5, 15, 1), (1, 15, 7)), "polished_andesite")
    # west door, framed, with a lancet over it
    door(b, (-4, 1, 4), Direction.WEST, "dark_oak_door")
    framed_opening(b, Region.corners((-4, 1, 4), (-4, 2, 4)), DRESSED, outward=Direction.WEST,
                   glazing=None)
    framed_opening(b, Region.corners((-4, 6, 4), (-4, 8, 4)), DRESSED, outward=Direction.WEST)
    framed_opening(b, Region.corners((-2, 6, 2), (-2, 8, 2)), DRESSED, outward=Direction.NORTH)
    framed_opening(b, Region.corners((-2, 6, 6), (-2, 8, 6)), DRESSED, outward=Direction.SOUTH)
    # doorway from the tower into the nave
    doorway(b, Region.corners((0, 1, 4), (0, 2, 4)), "polished_andesite")
    # belfry deck, ladder and bell
    floor(b, Region.corners((-3, BELFRY_Y, 3), (-1, BELFRY_Y, 5)), "spruce_planks")
    box(b, Region.corners((-3, BELFRY_Y, 3), (-3, BELFRY_Y, 3)), "air")
    ladder(b, Region.corners((-3, 1, 3), (-3, BELFRY_Y, 3)), facing=Direction.SOUTH)
    # belfry openings, two lights each face
    for z in (3, 5):
        box(b, Region.corners((-4, 17, z), (-4, 19, z)), "air")
        box(b, Region.corners((0, 17, z), (0, 19, z)), "air")
    for x in (-3, -1):
        box(b, Region.corners((x, 17, 2), (x, 19, 2)), "air")
        box(b, Region.corners((x, 17, 6), (x, 19, 6)), "air")
    place(b, (-2, 17, 4), "bell[attachment=floor,facing=east]")
    # belfry ceiling, then the spire with a solid core so its courses bear on each other
    ceiling(b, Region.corners((-3, TOWER.max.y, 3), (-1, TOWER.max.y, 5)), "spruce_planks")
    walls(b, Region.corners((-5, TOWER.max.y, 1), (1, TOWER.max.y, 7)), "polished_andesite")
    hip_roof(b, TOWER, ROOF, pitch=SPIRE_PITCH, overhang=0)
    spire = RoofPlan.hip(TOWER, pitch=SPIRE_PITCH, overhang=0)
    for x in range(TOWER.min.x, TOWER.max.x + 1):
        for z in range(TOWER.min.z, TOWER.max.z + 1):
            top = spire.skin_y(x, z) - 1
            if top > TOWER.max.y:
                pillar(b, Region.corners((x, TOWER.max.y + 1, z), (x, top, z)), "deepslate_tiles")
    peak = spire.ridge_y
    place(b, (-2, peak + 1, 4), "deepslate_tile_wall")
    place(b, (-2, peak + 2, 4), "iron_bars")

    # interior: pews, altar, lights
    for x in range(3, 12, 2):
        for z in (2, 3, 5, 6):
            place(b, (x, 1, z), "spruce_stairs[facing=west]")
    place(b, (18, 1, 4), "chiseled_stone_bricks")
    place(b, (18, 1, 3), "polished_andesite")
    place(b, (18, 1, 5), "polished_andesite")
    light(b, (18, 2, 3), "lantern")
    light(b, (18, 2, 5), "lantern")
    place(b, (18, 2, 4), "candle[lit=true,candles=3]")
    place(b, (16, 1, 5), "lectern[facing=west]")
    # tie beams with hanging lanterns
    for x in (3, 7, 11):
        beam(b, Region.corners((x, 6, 1), (x, 6, 7)), "dark_oak_log[axis=z]")
        light(b, (x, 5, 4), "lantern[hanging=true]")
    light(b, (-1, BELFRY_Y + 1, 5), "lantern")
    light(b, (-2, 1, 5), "lantern")

    weather(b, Region.corners((-5, 1, -1), (20, 3, 9)), "mossy_cobblestone", chance=0.3, cluster=1,
            find="cobblestone")
