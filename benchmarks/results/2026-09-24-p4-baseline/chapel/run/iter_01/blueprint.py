"""A small stone chapel: an 11 by 7 nave under a steep timber roof, with a bell tower at its
south-west corner carrying an open belfry and a pyramid spire."""

from baumeister.api import (
    Direction,
    Region,
    Role,
    RoofPlan,
    apron,
    beam,
    box,
    chimney,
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
    replace,
    roof_trim,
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
OVERHANG = STYLE.proportions.overhang

# The nave: one tall hall, ridge east-west, altar at the east end.
NAVE_DECK = Region.corners((0, 0, 0), (10, 0, 6))
NAVE = Region.corners((0, 1, 0), (10, 9, 6))
NAVE_IN = NAVE.inset(1, y=0)

# The tower: 5 by 5 against the west gable, projecting two past the south wall so its faces
# never line up with the nave's eave or ridge. TZ is its north wall.
TZ = 4
TOWER_DECK = Region.corners((-5, 0, TZ), (-1, 0, TZ + 4))
TOWER = Region.corners((-5, 1, TZ), (-1, 24, TZ + 4))
TOWER_IN = TOWER.inset(1, y=0)
CHAMBER_Y = 6
UPPER_Y = 12
BELFRY_Y = 19
LADDER_X, LADDER_Z = -4, TZ + 1

# The whole footprint the ground is laid around.
SITE = Region.corners((-5, 0, 0), (15, 0, TZ + 4))

# The chancel: lower and narrower than the nave, off its east gable, holding the altar.
CHANCEL_DECK = Region.corners((11, 0, 1), (15, 0, 5))
CHANCEL = Region.corners((11, 1, 1), (15, 6, 5))
CHANCEL_ARCH = Region.corners((10, 1, 2), (10, 5, 4))
PRIEST_DOOR = (13, 1, 5)
PRIEST_BAY = Region.corners((12, 1, 5), (14, 3, 5))

DOOR_AT = (-3, 1, TZ + 4)
DOOR_HOLE = Region.corners((-3, 1, TZ + 4), (-3, 2, TZ + 4))
DOOR_BAY = DOOR_HOLE.outset(1, z=0)

WALL_BLOCKS = list(WALL.blocks(Role.PRIMARY))


def buttress(b: BuildContext, x: int, z: int, out: Direction) -> None:
    """A two-stage buttress against a long wall: two cells proud at the foot, one above."""
    dx, _, dz = out.step
    pillar(b, Region.corners((x, 1, z), (x, 7, z)), WALL, role=Role.TRIM)
    pillar(b, Region.corners((x + dx, 1, z + dz), (x + dx, 3, z + dz)), WALL, role=Role.TRIM)
    cap = f"stone_brick_stairs[facing={out.opposite}]"
    place(b, (x, 8, z), cap)
    place(b, (x + dx, 4, z + dz), cap)


def darken_eave(b: BuildContext, roof: Region) -> None:
    """Keep the roof's field spruce and gather the dark oak into the eave course."""
    replace(b, roof, "dark_oak_stairs", "spruce_stairs")
    replace(b, roof, "dark_oak_planks", "spruce_planks")
    eave = Region.corners((roof.min.x, roof.min.y, roof.min.z), (roof.max.x, roof.min.y, roof.max.z))
    replace(b, eave, "spruce_stairs", "dark_oak_stairs")


def build(b: BuildContext) -> None:
    # Ground and decks.
    apron(b, SITE, GROUND, margin=2)
    floor(b, Region.corners((-5, 0, 0), (-1, 0, TZ - 1)), GROUND)
    floor(b, Region.corners((-4, 0, TZ + 5), (-2, 0, TZ + 6)), GROUND, role=Role.TRIM)
    floor(b, Region.corners((0, 0, 7), (10, 0, TZ + 4)), GROUND)
    floor(b, Region.corners((11, 0, 0), (15, 0, 0)), GROUND)
    floor(b, Region.corners((11, 0, 6), (15, 0, TZ + 4)), GROUND)
    floor(b, CHANCEL_DECK, FLOOR)
    floor(b, NAVE_DECK, FLOOR)
    floor(b, Region.corners((1, 0, 3), (8, 0, 3)), FLOOR, role=Role.SECONDARY)
    floor(b, TOWER_DECK, FLOOR)

    # Base course, then the nave and its roof, then the tower through the roof's west overhang.
    plinth(b, NAVE, PLINTH)
    plinth(b, TOWER, PLINTH, reserve=DOOR_BAY)
    plinth(b, CHANCEL, PLINTH, reserve=PRIEST_BAY)
    walls(b, CHANCEL, WALL)
    chancel_roof = gable_roof(b, CHANCEL, ROOF, pitch=PITCH, overhang=OVERHANG, ends=WALL)
    darken_eave(b, chancel_roof)
    roof_trim(b, chancel_roof, TRIM)
    walls(b, NAVE, WALL)
    nave_roof = gable_roof(b, NAVE, ROOF, pitch=PITCH, overhang=OVERHANG, ends=WALL)
    darken_eave(b, nave_roof)
    roof_trim(b, nave_roof, TRIM)
    walls(b, TOWER, WALL)
    floor(b, TOWER_IN.moved(y=CHAMBER_Y - 1), FLOOR, role=Role.SECONDARY)
    floor(b, TOWER_IN.moved(y=UPPER_Y - 1), FLOOR, role=Role.SECONDARY)
    floor(b, TOWER_IN.moved(y=BELFRY_Y - 1), FLOOR, role=Role.SECONDARY)
    # Fill under each ring of the spire so every course rests on the one below.
    top = TOWER.max.y
    # A slim spire straight off the wall head, over a dark oak cornice oversailing by one.
    walls(b, TOWER.face(Direction.UP).outset(1, y=0), "dark_oak_slab[type=top]")
    for i in range(2):
        box(b, Region.corners((-4 + i, top + 1 + 2 * i, TZ + 1 + i), (-2 - i, top + 2 + 2 * i, TZ + 3 - i)),
            ROOF, role=Role.SECONDARY)
    spire = hip_roof(b, TOWER, ROOF, pitch=PITCH, overhang=0)
    darken_eave(b, spire)
    place(b, (-3, spire.max.y + 1, TZ + 2), "dark_oak_fence")
    roof_trim(b, spire, TRIM)
    # A hatch beside the ladder in every tower deck.
    for deck in (CHAMBER_Y, UPPER_Y, BELFRY_Y):
        box(b, Region.corners((LADDER_X + 1, deck, LADDER_Z), (LADDER_X + 1, deck, LADDER_Z)), "air")

    quoins(b, NAVE, WALL, role=Role.TRIM)
    quoins(b, CHANCEL, WALL, role=Role.TRIM)
    quoins(b, TOWER, WALL, role=Role.TRIM, reserve=DOOR_BAY)

    # Nave openings: two lancets each side, one behind the altar, a light in the east gable.
    for x in (3, 7):
        framed_opening(b, Region.corners((x, 3, 6), (x, 6, 6)), FRAME, outward=Direction.SOUTH)
        framed_opening(b, Region.corners((x, 3, 0), (x, 6, 0)), FRAME, outward=Direction.NORTH)
    framed_opening(b, Region.corners((10, 13, 3), (10, 13, 3)), FRAME, outward=Direction.EAST,
                   sill=False)
    for x in (1, 5, 9):
        buttress(b, x, 7, Direction.SOUTH)
    for x in (1, 9):
        buttress(b, x, -1, Direction.NORTH)
    # A vestry stove stack up the middle of the north wall, clear of the ridge.
    ridge = RoofPlan.gable(NAVE, pitch=PITCH, overhang=OVERHANG).ridge_y
    chimney(b, Region.corners((5, 1, -2), (6, ridge + 3, -1)), WALL, batter=0)
    # The chancel arch through the nave's east wall, its east window and a light each side.
    doorway(b, CHANCEL_ARCH, FRAME)
    box(b, CHANCEL_ARCH.moved(x=1), "air")
    framed_opening(b, Region.corners((15, 2, 3), (15, 4, 3)), FRAME, outward=Direction.EAST)
    door(b, PRIEST_DOOR, Direction.SOUTH, "spruce_door")
    framed_opening(b, Region.corners(PRIEST_DOOR, (13, 2, 5)), FRAME, outward=Direction.SOUTH,
                   glazing=None)
    framed_opening(b, Region.corners((13, 2, 1), (13, 4, 1)), FRAME, outward=Direction.NORTH)

    # Tower: door south, slits to the porch and ringing chamber, an open belfry on all four faces.
    door(b, DOOR_AT, Direction.SOUTH, "spruce_door")
    framed_opening(b, DOOR_HOLE, FRAME, outward=Direction.SOUTH, glazing=None)
    mid = TZ + 2
    # The shaft stays blank stone but for one slit a stage; the belfry opens wide on every face.
    framed_opening(b, Region.corners((-5, 2, mid), (-5, 3, mid)), FRAME, outward=Direction.WEST)
    framed_opening(b, Region.corners((-3, CHAMBER_Y + 2, TZ + 4), (-3, CHAMBER_Y + 3, TZ + 4)),
                   FRAME, outward=Direction.SOUTH)
    framed_opening(b, Region.corners((-5, UPPER_Y + 2, mid), (-5, UPPER_Y + 3, mid)), FRAME,
                   outward=Direction.WEST)
    framed_opening(b, Region.corners((-3, CHAMBER_Y + 2, TZ), (-3, CHAMBER_Y + 3, TZ)), FRAME,
                   outward=Direction.NORTH)
    # East face, where it clears the nave roof.
    framed_opening(b, Region.corners((-1, UPPER_Y + 2, TZ + 2), (-1, UPPER_Y + 3, TZ + 2)), FRAME,
                   outward=Direction.EAST)
    # A proud string course at each stage line on the three faces clear of the nave.
    course = "stone_brick_slab[type=top]"
    for y in (CHAMBER_Y, UPPER_Y):
        beam(b, Region.corners((-6, y, TZ - 1), (-1, y, TZ - 1)), course)
        beam(b, Region.corners((-6, y, TZ), (-6, y, TZ + 4)), course)
        beam(b, Region.corners((-6, y, TZ + 5), (0, y, TZ + 5)), course)
    belfry = BELFRY_Y + 1
    for hole, out in (
        (Region.corners((-4, belfry, TZ + 4), (-2, belfry + 2, TZ + 4)), Direction.SOUTH),
        (Region.corners((-4, belfry, TZ), (-2, belfry + 2, TZ)), Direction.NORTH),
        (Region.corners((-5, belfry, TZ + 1), (-5, belfry + 2, TZ + 3)), Direction.WEST),
        (Region.corners((-1, belfry, TZ + 1), (-1, belfry + 2, TZ + 3)), Direction.EAST),
    ):
        box(b, hole, "air")
        framed_opening(b, hole, FRAME, outward=out, glazing=None)

    # From the tower porch through into the nave.
    box(b, Region.corners((-1, 1, 5), (0, 2, 5)), "air")
    door(b, (0, 1, 5), Direction.EAST, "spruce_door")

    # Tower interior: one ladder up the north-west corner, a lamp per storey, the bell on a beam.
    ladder(b, Region.corners((LADDER_X, 1, LADDER_Z), (LADDER_X, BELFRY_Y, LADDER_Z)),
           facing=Direction.EAST)
    light(b, (-3, CHAMBER_Y - 1, mid), "lantern[hanging=true]")
    light(b, (-2, CHAMBER_Y + 1, TZ + 3), "lantern")
    light(b, (-2, UPPER_Y + 1, TZ + 3), "lantern")
    light(b, (-2, BELFRY_Y + 1, TZ + 3), "lantern")
    beam(b, Region.corners((-4, BELFRY_Y + 4, mid), (-2, BELFRY_Y + 4, mid)), FLOOR, role=Role.TRIM)
    place(b, (-3, BELFRY_Y + 3, mid), "bell[attachment=ceiling,facing=east]")

    # Nave interior: tie beams with lanterns, pews either side of a carpeted aisle, the altar.
    for x in (3, 7):
        beam(b, Region.corners((x, 9, 1), (x, 9, 5)), FLOOR, role=Role.TRIM)
        light(b, (x, 8, 2), "lantern[hanging=true]")
        light(b, (x, 8, 4), "lantern[hanging=true]")
    for x in (2, 4, 6):
        for z in (1, 2, 4, 5):
            place(b, (x, 1, z), "spruce_stairs[facing=west]")
    for z in (2, 3, 4):
        place(b, (14, 1, z), "stone_bricks")
    light(b, (14, 2, 2), "candle")
    light(b, (14, 2, 4), "candle")
    place(b, (9, 1, 1), "lectern", facing=Direction.WEST)
    for z in (2, 3, 4):
        place(b, (13, 1, z), "stone_brick_slab")

    # Age it where water sits: the lowest two courses and the roof's eaves.
    # Clean and light above the damp courses, so the stone fades from mossy at the foot.
    upper = Region.corners((-7, 3, -2), (17, TOWER.max.y, TZ + 6))
    replace(b, upper, "mossy_stone_bricks", "stone_bricks")
    replace(b, upper, "mossy_cobblestone", "cobblestone")
    weather(b, Region.corners((-6, 1, -1), (16, 2, TZ + 5)), WALL, chance=0.3, cluster=2,
            find=WALL_BLOCKS, role=Role.SECONDARY)
    # Cracked stone where the belfry arches take the weather.
    weather(b, Region.corners((-5, BELFRY_Y, TZ), (-1, TOWER.max.y, TZ + 4)), WALL, chance=0.2,
            cluster=1, find=WALL_BLOCKS, role=Role.ACCENT)
    weather(b, Region.corners((-1, 10, -1), (11, 11, 7)), ROOF, chance=0.25, cluster=2,
            find=list(ROOF.blocks(Role.PRIMARY)), reshape=True, role=Role.ACCENT)
