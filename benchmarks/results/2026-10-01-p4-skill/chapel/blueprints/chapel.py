"""A small stone chapel: a nave with a chancel off its north gable and a bell tower on the south-west corner."""

from baumeister.api import (
    Direction,
    RoofPlan,
    MaterialSet,
    Region,
    Ridge,
    Role,
    apron,
    beam,
    box,
    door,
    doorway,
    floor,
    framed_opening,
    gable_roof,
    hip_roof,
    lean_to,
    ladder,
    light,
    light_rhythm,
    pillar,
    place,
    plinth,
    quoins,
    replace,
    roof_trim,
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

PITCH = 2
OVERHANG = 1
# The tower's cap is a pyramid of stair courses at 45 degrees with a one-cell eave, so every
# face of it is a sloped stair skin rather than stacked board.
SPIRE_PITCH = 1
SPIRE_OVERHANG = 1

# Nave: 9 x 13, seven courses of wall on a flagged floor at y 0.
NAVE = Region.corners((0, 1, 0), (8, 7, 12))
NAVE_IN = NAVE.inset(1, y=0)
NAVE_FOOT = Region.corners((0, 0, 0), (8, 0, 12))

# Chancel: 5 x 5 off the north gable, lower, with the altar against its north wall.
CHANCEL = Region.corners((2, 1, -5), (6, 5, -1))
CHANCEL_IN = Region.corners((3, 1, -4), (5, 4, -1))
CHANCEL_FOOT = Region.corners((2, 0, -5), (6, 0, -1))
CHANCEL_ARCH = Region.corners((3, 1, 0), (5, 4, 0))

# Tower: 5 x 5 against the middle of the west wall, sharing it, rising a storey clear of the ridge.
TOWER = Region.corners((-4, 1, 4), (0, 25, 8))
TOWER_IN = Region.corners((-3, 1, 5), (-1, 25, 7))
TOWER_FOOT = Region.corners((-4, 0, 4), (0, 0, 8))
TOWER_DECKS = (Region.corners((-3, 10, 5), (-1, 10, 7)), Region.corners((-3, 20, 5), (-1, 20, 7)))
TOWER_DOOR = Region.corners((0, 1, 6), (0, 2, 6))
BELFRY_ARCHES = (
    (Region.corners((-2, 21, 4), (-2, 23, 4)), Direction.NORTH),
    (Region.corners((-2, 21, 8), (-2, 23, 8)), Direction.SOUTH),
    (Region.corners((-4, 21, 6), (-4, 23, 6)), Direction.WEST),
    (Region.corners((0, 21, 6), (0, 23, 6)), Direction.EAST),
)

# A timber entrance porch leaning on the south gable over the door.
PORCH_WALL = Region.corners((2, 1, 12), (6, 4, 12))
LEAN = MaterialSet.of([("spruce_stairs", 5), ("dark_oak_stairs", 2)], secondary="dark_oak_slab")
# Every roof skin in the roof table's spruce alone, so each slope reads as one plane; the dark
# oak goes to the edges, as roof_trim's verges, fascia and ridge.
FIELD = MaterialSet.of("spruce_stairs", secondary="spruce_planks", trim="dark_oak_slab")

# Openings.
FRONT_DOOR = Region.corners((4, 1, 12), (4, 2, 12))
FRONT_BAY = Region.corners((3, 1, 12), (5, 3, 12))
LANCETS = (
    (Region.corners((8, 3, 2), (8, 6, 2)), Direction.EAST),
    (Region.corners((8, 3, 6), (8, 6, 6)), Direction.EAST),
    (Region.corners((8, 3, 10), (8, 6, 10)), Direction.EAST),
    (Region.corners((0, 3, 2), (0, 6, 2)), Direction.WEST),
    (Region.corners((0, 3, 10), (0, 6, 10)), Direction.WEST),
    (Region.corners((4, 6, 12), (4, 8, 12)), Direction.SOUTH),
    (Region.corners((4, 3, -5), (4, 4, -5)), Direction.NORTH),
    (Region.corners((-4, 3, 6), (-4, 5, 6)), Direction.WEST),
    (Region.corners((-4, 13, 6), (-4, 15, 6)), Direction.WEST),
    (Region.corners((-2, 13, 8), (-2, 15, 8)), Direction.SOUTH),
)


# Stepped buttresses between the east lancets: (x of the wall face outside, z).
BUTTRESSES = ((9, 4), (9, 8))


def buttress(b: BuildContext, x: int, z: int) -> None:
    """Two deep at the foot to clear the plinth, one deep above, each step capped with a stair."""
    pillar(b, Region.corners((x, 1, z), (x + 1, 3, z)), WALL, role=Role.TRIM)
    pillar(b, Region.corners((x, 4, z), (x, 6, z)), WALL, role=Role.TRIM)
    place(b, (x + 1, 4, z), "stone_brick_stairs[facing=west]")
    place(b, (x, 7, z), "stone_brick_stairs[facing=west]")


def rest_spire(b: BuildContext) -> None:
    """Fill under the steep hip's stepped rings, so the spire is solid down to the shaft."""
    plan = RoofPlan.hip(TOWER, pitch=SPIRE_PITCH, overhang=SPIRE_OVERHANG)
    for x in range(plan.region.min.x, plan.region.max.x + 1):
        for z in range(plan.region.min.z, plan.region.max.z + 1):
            top = plan.skin_y(x, z)
            if top is None:
                continue
            for y in range(TOWER.max.y + 1, top):
                if b.get_block(x, y, z).name.endswith("air"):
                    box(b, Region.corners((x, y, z), (x, y, z)), FIELD, role=Role.SECONDARY)


def build(b: BuildContext) -> None:
    # Ground first, so the floors overwrite the turf rings that reach into neighbouring footprints.
    apron(b, TOWER_FOOT, GROUND, margin=2)
    apron(b, CHANCEL_FOOT, GROUND, margin=2)
    apron(b, NAVE_FOOT, GROUND, margin=2, path=Direction.SOUTH, path_width=3)

    floor(b, NAVE_FOOT, FLOOR)
    floor(b, CHANCEL_FOOT, FLOOR)
    floor(b, TOWER_FOOT, FLOOR)

    # Shells.
    walls(b, NAVE, WALL)
    walls(b, CHANCEL, WALL)
    quoins(b, NAVE, WALL, role=Role.TRIM)

    # Roofs: chancel first so the nave's gable end closes over its back.
    chancel_roof = gable_roof(b, CHANCEL, FIELD, pitch=PITCH, overhang=OVERHANG,
                              ridge=Ridge.NORTH_SOUTH, ends=WALL)
    nave_roof = gable_roof(b, NAVE, FIELD, pitch=PITCH, overhang=OVERHANG,
                           ridge=Ridge.NORTH_SOUTH, ends=WALL)

    # Tower over the nave roof's corner, then hollowed.
    walls(b, TOWER, WALL)
    quoins(b, TOWER, WALL, role=Role.TRIM)

    # Plinths, then clear what their rings pushed into neighbouring rooms.
    plinth(b, NAVE, PLINTH, reserve=FRONT_BAY)
    plinth(b, CHANCEL, PLINTH)
    plinth(b, TOWER, PLINTH)
    box(b, TOWER_IN, "air")
    box(b, CHANCEL_IN, "air")
    box(b, Region.corners((1, 1, 3), (1, 2, 9)), "air")

    # String course round the belfry stage, on the three free faces.
    beam(b, Region.corners((-5, 19, 3), (-5, 19, 9)), PLINTH, role=Role.TRIM)
    beam(b, Region.corners((-4, 19, 3), (0, 19, 3)), PLINTH, role=Role.TRIM)
    beam(b, Region.corners((-4, 19, 9), (0, 19, 9)), PLINTH, role=Role.TRIM)

    tower_roof = hip_roof(b, TOWER, FIELD, pitch=SPIRE_PITCH, overhang=SPIRE_OVERHANG)
    rest_spire(b)
    # A timber cross on the spire's point.
    peak = RoofPlan.hip(TOWER, pitch=SPIRE_PITCH, overhang=SPIRE_OVERHANG).ridge_y
    for dy in (1, 2, 3):
        place(b, (-2, peak + dy, 6), "dark_oak_fence")
    for dx in (-1, 1):
        place(b, (-2 + dx, peak + 2, 6), "dark_oak_fence")

    for roof in (chancel_roof, nave_roof, tower_roof):
        roof_trim(b, roof, TRIM)

    # Close the nave's north gable where the chancel roof's back edge ran into it, so the gable
    # reads as one stone face behind the chancel ridge.
    nave_plan = RoofPlan.gable(NAVE, pitch=PITCH, overhang=OVERHANG, ridge=Ridge.NORTH_SOUTH)
    for x in range(CHANCEL.min.x - 1, CHANCEL.max.x + 2):
        for y in range(NAVE.max.y + 1, nave_plan.skin_y(x, 0) - 1):
            if not b.get_block(x, y, 0).name.endswith(("cobblestone", "stone", "andesite", "bricks")):
                box(b, Region.corners((x, y, 0), (x, y, 0)), WALL)

    # Dark oak laid into the nave skin in two whole courses, so each slope reads banded.
    for band in (NAVE.max.y + 4, NAVE.max.y + 8):
        replace(b, Region.corners((-1, band, -1), (9, band, 13)), "spruce_stairs", "dark_oak_stairs")

    for x, z in BUTTRESSES:
        buttress(b, x, z)
    lean_to(b, PORCH_WALL, LEAN, outward=Direction.SOUTH, depth=2, posts=FRAME)
    wall_relief(b, Region.corners((0, 1, 12), (8, 9, 12)), WALL, outward=Direction.SOUTH,
                reserve=FRONT_BAY, role=Role.TRIM)

    # Openings.
    doorway(b, CHANCEL_ARCH, "stone_bricks")
    box(b, FRONT_DOOR, "air")
    door(b, (4, 1, 12), Direction.SOUTH, "spruce_door")
    framed_opening(b, FRONT_DOOR, FRAME, outward=Direction.SOUTH, glazing=None)
    doorway(b, TOWER_DOOR, FRAME)
    for hole, out in LANCETS:
        framed_opening(b, hole, FRAME, outward=out)
    for hole, out in BELFRY_ARCHES:
        box(b, hole, "air")
        framed_opening(b, hole, FRAME, outward=out, glazing=None)

    # Tower: belfry deck, ladder, bell.
    for deck in TOWER_DECKS:
        floor(b, deck, FLOOR, role=Role.SECONDARY)
        box(b, Region.corners((-2, deck.min.y, 5), (-2, deck.min.y, 5)), "air")  # hatch by the ladder
    ladder(b, Region.corners((-3, 1, 5), (-3, 20, 5)), facing=Direction.EAST)
    place(b, (-2, 21, 6), "bell[attachment=floor,facing=north]")
    for y in (1, 11, 21):
        light(b, (-1, y, 7), "lantern")

    # Nave: a red runner up the aisle, two banks of pews facing the altar.
    for z in (3, 5, 7, 9):
        for x in (1, 2, 3, 5, 6):
            place(b, (x, 1, z), "spruce_stairs[facing=south]")
    light_rhythm(b, Region.corners((1, 1, 1), (7, 4, 11)), "wall_torch", pitch=4)

    # Chancel: a stone altar under the north window with candles, a lectern beside the step.
    beam(b, Region.corners((3, 1, -4), (5, 1, -4)), FRAME, role=Role.TRIM)
    light(b, (3, 2, -4), "candle[lit=true]")
    light(b, (5, 2, -4), "candle[lit=true]")
    place(b, (6, 1, 1), "lectern[facing=south]")

    # Ageing: clean stone above the damp courses, then damp at the wall foot and under the eaves,
    # cracks in the dressed stone, moss along the roof eaves, damp ground at the foot.
    upper = Region.corners((-6, 4, -7), (11, 40, 15))
    replace(b, upper, "mossy_cobblestone", "cobblestone")
    replace(b, upper, "mossy_stone_bricks", "stone_bricks")
    for shell in (NAVE, CHANCEL, TOWER):
        weather(b, Region.corners((shell.min.x, shell.max.y - 1, shell.min.z), shell.max),
                WALL, role=Role.SECONDARY, chance=0.3, cluster=2, find=list(WALL.blocks()))
    weather(b, Region.corners((-6, 1, -7), (11, 30, 15)), WALL, role=Role.ACCENT,
            chance=0.15, cluster=1, find="stone_bricks")
    for shell in (NAVE, CHANCEL, TOWER):
        weather(b, Region.corners((shell.min.x - 1, 1, shell.min.z - 1),
                                  (shell.max.x + 1, 2, shell.max.z + 1)),
                WALL, role=Role.SECONDARY, chance=0.4, cluster=2, find=list(WALL.blocks()))
    for x in (-1, 9):
        weather(b, Region.corners((x, 8, -1), (x, 8, 13)), ROOF, role=Role.ACCENT,
                chance=0.25, cluster=1, reshape=True)
    weather(b, Region.corners((-6, 0, -5), (10, 0, 15)), GROUND, role=Role.ACCENT,
            chance=0.12, cluster=2, find="grass_block")
