"""A two-storey stone farmhouse with a larger barn on its east gable, ridges crossing."""

from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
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
    furnish,
    gable_roof,
    hearth,
    replace,
    light,
    light_rhythm,
    pillar,
    place,
    plinth,
    quoins,
    roof_trim,
    stairwell,
    wall_relief,
    walls,
    weather,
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

FLOOR_ACCENT = Role.ACCENT
TRIM_ROLE = Role.TRIM
SECOND = Role.SECONDARY
ACCENT = Role.ACCENT

TABLE = MaterialSet.of("spruce_slab", secondary="dark_oak_fence", trim="spruce_stairs")
COUNTER = MaterialSet.of([("barrel", 3), ("crafting_table", 1)], secondary="spruce_slab")
HEARTH = MaterialSet.of("dark_oak_log", secondary="cobbled_deepslate", trim="dark_oak_slab")
BED_A = MaterialSet.of("red_bed", secondary="barrel", trim="brown_carpet")
BED_B = MaterialSet.of("blue_bed", secondary="barrel", trim="brown_carpet")

CLEAN = MaterialSet.of([("cobblestone", 10), ("andesite", 3), ("stone", 2)])

PITCH = 1
OVERHANG = 1

# House: 13 x 9, two storeys, ridge east-west.
HOUSE = Region.corners((0, 0, 0), (12, 8, 8))
HOUSE_IN = HOUSE.inset(1, y=0)
HOUSE_GROUND = Region.corners((1, 1, 1), (11, 4, 7))
HOUSE_DECK = Region.corners((1, 5, 1), (11, 5, 7))
HOUSE_UPPER = Region.corners((1, 6, 1), (11, 7, 7))
HOUSE_DOOR = Region.corners((6, 1, 8), (6, 2, 8))

# Barn: 11 x 13 on the house's east gable, sharing its wall at x=12, ridge north-south.
BARN = Region.corners((12, 0, -2), (22, 8, 10))
BARN_IN = Region.corners((13, 1, -1), (21, 7, 9))
BARN_LOFT = Region.corners((13, 5, -1), (21, 5, 9))
BARN_DOOR = Region.corners((15, 1, 10), (19, 4, 10))
BYRE_DOOR = Region.corners((17, 1, -2), (17, 2, -2))
LOFT_DOOR = Region.corners((17, 6, 10), (17, 7, 10))

STACK = Region.corners((-1, 0, 3), (1, 16, 5))

HOUSE_PLAN = RoofPlan.gable(HOUSE, pitch=PITCH, overhang=OVERHANG)
BARN_PLAN = RoofPlan.gable(BARN, pitch=PITCH, overhang=OVERHANG)


def carve_roof_overlap(b: BuildContext) -> None:
    """Cut each roof back where it runs under the other one."""
    hr, br = HOUSE_PLAN.region, BARN_PLAN.region
    # Barn skin hanging into the house attic, west of the shared wall.
    for x in range(br.min.x, HOUSE.max.x):
        for z in range(HOUSE.min.z, HOUSE.max.z + 1):
            top = HOUSE_PLAN.skin_y(x, z)
            if top is not None and top > HOUSE.max.y + 1:
                box(b, Region.corners((x, HOUSE.max.y + 1, z), (x, top - 1, z)), "air")
    # House skin and fascia hanging into the barn attic, east of the shared wall.
    for x in range(HOUSE.max.x + 1, hr.max.x + 1):
        for z in range(hr.min.z, hr.max.z + 1):
            top = BARN_PLAN.skin_y(x, z)
            if top is not None and top > HOUSE.max.y:
                box(b, Region.corners((x, HOUSE.max.y, z), (x, top - 1, z)), "air")


def build(b: BuildContext) -> None:
    # Ground first, so floors and walls overwrite the turf rings inside the other footprint.
    apron(b, BARN.face(Direction.DOWN), GROUND, path=Direction.SOUTH, path_width=3)
    apron(b, HOUSE.face(Direction.DOWN), GROUND, path=Direction.SOUTH, path_width=3)
    plinth(b, BARN, PLINTH, reserve=BARN_DOOR.outset(1, y=0, z=0))
    plinth(b, HOUSE, PLINTH, reserve=HOUSE_DOOR.outset(1, y=0, z=0))

    # Barn shell and roof.
    floor(b, BARN, FLOOR, role=FLOOR_ACCENT)
    walls(b, BARN, WALL)
    quoins(b, BARN, WALL, role=TRIM_ROLE)
    barn_roof = gable_roof(b, BARN, ROOF, pitch=PITCH, overhang=OVERHANG, ends=WALL)

    # House shell and roof.
    floor(b, HOUSE, FLOOR)
    walls(b, HOUSE, WALL)
    quoins(b, HOUSE, WALL, role=TRIM_ROLE)
    beam(b, Region.corners((0, 9, 0), (12, 9, 0)), FRAME, role=TRIM_ROLE)
    beam(b, Region.corners((0, 9, 8), (12, 9, 8)), FRAME, role=TRIM_ROLE)
    house_roof = gable_roof(b, HOUSE, ROOF, pitch=PITCH, overhang=OVERHANG, ends=WALL)
    roof_trim(b, barn_roof, TRIM)
    roof_trim(b, house_roof, TRIM)
    carve_roof_overlap(b)

    # Clear the plinth drips and turf that landed inside the other building.
    box(b, HOUSE_GROUND, "air")
    box(b, Region.corners((13, 1, -1), (21, 4, 9)), "air")

    # Upper deck and stair.
    floor(b, HOUSE_DECK, FLOOR, role=SECOND)
    stairwell(
        b,
        Region.corners((5, 1, 1), (9, 5, 1)),
        "spruce_stairs",
        facing=Direction.EAST,
        railing="dark_oak_fence",
    )

    # Chimney on the west gable, firebox into the hall.
    chimney(b, STACK, WALL, firebox=Direction.EAST, hearth=1)
    hearth(b, Region.corners((1, 1, 3), (1, 2, 5)), HEARTH, outward=Direction.EAST)

    # House openings.
    door(b, HOUSE_DOOR.min, Direction.SOUTH, "spruce_door")
    framed_opening(b, HOUSE_DOOR, FRAME, outward=Direction.SOUTH, glazing=None)
    beam(b, Region.corners((5, 4, 9), (7, 4, 9)), "dark_oak_slab")
    light(b, (7, 3, 9), "lantern[hanging=true]")
    for x in (2, 3):
        place(b, (x, 1, 10), "spruce_stairs[facing=north]")
    window_row(
        b,
        Region.corners((0, 2, 8), (12, 3, 8)),
        FRAME,
        outward=Direction.SOUTH,
        reserve=Region.corners((5, 2, 8), (7, 3, 8)),
        shutters="dark_oak_trapdoor",
    )
    # Upper windows stand over the ground-floor pair; the north face matches the south.
    for x in (2, 10):
        framed_opening(b, Region.corners((x, 6, 8), (x, 7, 8)), FRAME, outward=Direction.SOUTH,
                       shutters="dark_oak_trapdoor")
        framed_opening(b, Region.corners((x, 2, 0), (x, 3, 0)), FRAME, outward=Direction.NORTH,
                       shutters="dark_oak_trapdoor")
        framed_opening(b, Region.corners((x, 6, 0), (x, 7, 0)), FRAME, outward=Direction.NORTH)
    framed_opening(b, Region.corners((6, 2, 0), (6, 3, 0)), FRAME, outward=Direction.NORTH,
                   shutters="dark_oak_trapdoor")
    framed_opening(b, Region.corners((6, 6, 0), (6, 7, 0)), FRAME, outward=Direction.NORTH)
    framed_opening(b, Region.corners((0, 2, 7), (0, 3, 7)), FRAME, outward=Direction.WEST)
    framed_opening(b, Region.corners((0, 2, 1), (0, 3, 1)), FRAME, outward=Direction.WEST)
    # Floor-line girts standing proud on both long faces.
    beam(b, Region.corners((0, 5, -1), (12, 5, -1)), FRAME, role=TRIM_ROLE)
    beam(b, Region.corners((0, 5, 9), (12, 5, 9)), FRAME, role=TRIM_ROLE)
    # Proud posts up both long faces, between the openings.
    for x in (0, 4, 8, 11):
        for z in (-1, 9):
            pillar(b, Region.corners((x, 1, z), (x, 8, z)), FRAME)

    # House to barn.
    doorway(b, Region.corners((12, 1, 6), (12, 2, 6)), FRAME)
    door(b, (12, 1, 6), Direction.EAST, "spruce_door")

    # House ground floor: hearth west, table, counter east, lamps under the deck.
    furnish(b, Region.corners((5, 1, 4), (6, 2, 6)), TABLE, cluster=Cluster.TABLE,
            facing=Direction.NORTH)
    furnish(b, Region.corners((11, 1, 1), (11, 2, 4)),
            COUNTER,
            cluster=Cluster.COUNTER, facing=Direction.WEST)
    light_rhythm(b, HOUSE_GROUND, "lantern[hanging=true]", pitch=4)

    # House upper floor: two bed nooks on the south wall.
    furnish(b, Region.corners((3, 6, 5), (4, 6, 7)), BED_A, cluster=Cluster.BED, facing=Direction.NORTH)
    furnish(b, Region.corners((8, 6, 5), (9, 6, 7)), BED_B, cluster=Cluster.BED, facing=Direction.NORTH)
    light(b, (6, 6, 7), "lantern")
    light(b, (7, 7, 2), "lantern")

    # Barn openings.
    # Cart entry five wide and four tall, leaves standing open, under a proud lintel.
    doorway(b, BARN_DOOR, FRAME)
    door(b, (15, 1, 10), Direction.SOUTH, "spruce_door", opened=True)
    door(b, (19, 1, 10), Direction.SOUTH, "spruce_door", opened=True)
    beam(b, Region.corners((14, 5, 11), (20, 5, 11)), FRAME)
    place(b, (14, 1, 11), "dark_oak_fence")
    light(b, (14, 2, 11), "lantern")
    doorway(b, LOFT_DOOR)
    framed_opening(b, LOFT_DOOR, FRAME, outward=Direction.SOUTH, glazing=None,
                   shutters="spruce_trapdoor", sill=False)
    # Both gables framed in dark oak: tie beam at the wall head, posts and a king post.
    for z in (11, -3):
        beam(b, Region.corners((12, 8, z), (22, 8, z)), FRAME)
        for x in (15, 19):
            pillar(b, Region.corners((x, 5, z), (x, BARN_PLAN.skin_y(x, z) - 1, z)), FRAME)
        pillar(b, Region.corners((17, 9, z), (17, BARN_PLAN.skin_y(17, z) - 1, z)), FRAME)
    beam(b, Region.corners((14, 0, 11), (20, 0, 11)), PLINTH)
    place(b, (17, 9, 12), "dark_oak_fence")
    # A worn path from the house door along the front to the cart entry.
    for x, z in [(7, 10), (8, 10), (9, 10), (10, 10), (11, 10), (11, 11), (12, 12), (13, 12),
                 (14, 12), (15, 12)]:
        place(b, (x, 0, z), GROUND.pick(b.rng, Role.TRIM))
    framed_opening(b, Region.corners((17, 5, -2), (17, 6, -2)), FRAME, outward=Direction.NORTH,
                   glazing="spruce_fence", shutters="dark_oak_trapdoor")
    # North gable: byre door, posts either side of the loft light, girt at the loft line.
    door(b, BYRE_DOOR.min, Direction.NORTH, "spruce_door")
    framed_opening(b, BYRE_DOOR, FRAME, outward=Direction.NORTH, glazing=None)
    wall_relief(b, BARN.face(Direction.NORTH), FRAME, outward=Direction.NORTH, pitch=4,
                reserve=Region.corners((16, 0, -2), (18, 7, -2)))
    beam(b, Region.corners((12, 4, -3), (22, 4, -3)), FRAME, role=TRIM_ROLE)
    for z in (2, 6):
        framed_opening(b, Region.corners((22, 2, z), (22, 3, z)), FRAME, outward=Direction.EAST,
                       glazing="spruce_fence", shutters="dark_oak_trapdoor")
    wall_relief(b, BARN.face(Direction.EAST), FRAME, outward=Direction.EAST,
                pitch=4)

    # Barn inside: hayloft on posts, ladder, stalls, hay.
    floor(b, BARN_LOFT, FLOOR, role=SECOND)
    beam(b, Region.corners((13, 5, 3), (21, 5, 3)), FLOOR, role=TRIM_ROLE)
    for x in (15, 19):
        pillar(b, Region.corners((x, 1, 3), (x, 4, 3)), FRAME)
        pillar(b, Region.corners((x, 1, 7), (x, 4, 7)), FRAME)
    beam(b, Region.corners((13, 5, 7), (20, 5, 7)), FLOOR, role=TRIM_ROLE)
    stairwell(b, Region.corners((21, 1, 4), (21, 5, 8)), "spruce_stairs", facing=Direction.NORTH,
              railing="spruce_fence")
    beam(b, Region.corners((15, 1, 7), (15, 1, 9)), "spruce_fence")
    place(b, (14, 1, 9), "hay_block")
    place(b, (13, 1, 8), "composter")
    place(b, (13, 1, 9), "water_cauldron")
    for x, z in [(14, -1), (15, -1), (14, 0)]:
        place(b, (x, 1, z), "hay_block")
    place(b, (14, 2, -1), "hay_block")
    # Two stalls under the loft on the east wall: rail, gates, manger and trough.
    beam(b, Region.corners((19, 1, 1), (21, 1, 1)), "spruce_fence")
    beam(b, Region.corners((18, 1, -1), (18, 1, 3)), "spruce_fence")
    place(b, (18, 1, 2), "spruce_fence_gate[facing=west,open=true]")
    box(b, Region.corners((18, 1, 0), (18, 1, 0)), "air")
    place(b, (21, 1, -1), "hay_block")
    place(b, (21, 1, 0), "water_cauldron")
    place(b, (21, 1, 3), "hay_block")
    place(b, (21, 1, 2), "composter")
    light(b, (18, 2, 1), "lantern")
    light(b, (18, 2, -1), "lantern")
    for x, z in [(14, -1), (15, -1), (16, -1), (14, 0), (15, 0), (20, -1), (21, -1),
                 (14, 8), (14, 9), (15, 9), (19, 9), (18, 8)]:
        place(b, (x, 6, z), "hay_block")
    place(b, (14, 7, 9), "hay_block")
    light(b, (16, 6, 5), "lantern")
    place(b, (13, 1, -1), "barrel")
    place(b, (13, 1, 0), "barrel")
    light(b, (17, 4, 1), "lantern[hanging=true]")
    light(b, (15, 2, 7), "lantern")
    light(b, (19, 6, 1), "lantern")

    # Ageing: damp at the wall foot, moss along the eaves, clean stone above the ground storey.
    for shell in (HOUSE, BARN):
        upper = Region.corners((shell.min.x - 1, 3, shell.min.z - 1), (shell.max.x + 1, 16, shell.max.z + 1))
        replace(b, upper, ["mossy_cobblestone", "cracked_stone_bricks"], CLEAN)
        replace(b, upper, "mossy_stone_bricks", "stone_bricks")
    for shell in (HOUSE, BARN):
        weather(b, Region.corners(shell.min, (shell.max.x, 1, shell.max.z)), WALL, chance=0.4,
                cluster=2, find=list(WALL.blocks()), role=SECOND)
    for roof in (house_roof, barn_roof):
        eaves = Region.corners(roof.min, (roof.max.x, roof.min.y + 1, roof.max.z))
        weather(b, eaves, ROOF, chance=0.3, cluster=2, find=list(ROOF.blocks()), reshape=True,
                role=ACCENT)
