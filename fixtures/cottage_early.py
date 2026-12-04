"""A stone cottage with a mossy roof.

Rustic medieval, one and a half storeys: rubble stone walls on a battered plinth,
a gable-end hearth with a stack that clears the ridge, a plank loft under the
rafters reached by a spruce flight, and a lean-to woodstore against the north wall.
"""

from baumeister.api import (
    Direction,
    MaterialSet,
    Region,
    Role,
    beam,
    box,
    door,
    floor,
    gable_roof,
    interior_wall,
    light,
    pillar,
    place,
    scatter,
    stair_run,
    walls,
    window,
)
from baumeister.blueprint import BuildContext

API_VERSION = 1

# ---------------------------------------------------------------- palette ---
# Grey rubble in four values, one dark timber, one warm plank, moss for the roof.

RUBBLE = MaterialSet.of(
    [("cobblestone", 6), ("mossy_cobblestone", 3), ("stone", 2), ("andesite", 1)],
    secondary="stone_bricks",
    trim="dark_oak_log",
)
FOOTING = MaterialSet.of(
    [("mossy_cobblestone", 4), ("cobblestone", 4), ("andesite", 2), ("stone", 1)]
)
GABLE = MaterialSet.of(
    [("cobblestone", 4), ("stone", 3), ("andesite", 2), ("mossy_cobblestone", 1)]
)
ROOF = MaterialSet.of(
    [
        ("mossy_cobblestone_stairs", 5),
        ("cobblestone_stairs", 3),
        ("mossy_stone_brick_stairs", 2),
    ],
    trim=[("moss_block", 2), ("mossy_cobblestone", 2), ("cobblestone", 1)],
)
BOARDS = MaterialSet.of([("spruce_planks", 6), ("dark_oak_planks", 1)])
FLIGHT = MaterialSet.of("spruce_stairs", secondary="spruce_planks")
TIMBER = "dark_oak_log"
GLASS = "glass_pane"
SOD = MaterialSet.of([("grass_block", 9), ("coarse_dirt", 1)])
STONE_FINDS = ["cobblestone", "stone", "andesite", "stone_bricks"]

# -------------------------------------------------------------- the boxes ---
# One footprint, named once, and everything else measured off it.

GRADE = 0  # top of the turf
DECK = 1  # the floor you walk on inside
SILL = 2  # lowest wall course
EAVES = 7  # highest wall course
LOFT = 6  # the loft deck, two courses under the wall head

PAD = Region.corners((-6, -2, -6), (16, GRADE, 12))
SHELL = Region.corners((0, SILL, 0), (12, EAVES, 8))
PLINTH = Region.corners((-1, GRADE, -1), (13, DECK, 9))
GROUND_ROOM = Region.corners((1, DECK, 1), (11, DECK, 7))
HEARTH_Z = (3, 5)  # the bay of the west wall the fire opens through


def build(b: BuildContext) -> None:
    ground(b)
    shell(b)
    frame_and_floors(b)
    openings(b)
    roof = gable_roof(b, SHELL, ROOF, pitch=1, overhang=1, ends=GABLE)
    weather_the_roof(b, roof)
    gable_window(b)
    chimney(b)
    furnish_ground(b)
    furnish_loft(b)
    woodstore(b)
    garden(b)


# ------------------------------------------------------------------ ground ---


def ground(b: BuildContext) -> None:
    """Turf on subsoil, a worn path to the door, and the cottage's own footing."""
    box(b, Region.corners((PAD.min.x, -2, PAD.min.z), (PAD.max.x, -1, PAD.max.z)), "dirt")
    turf = floor(b, Region.corners((PAD.min.x, GRADE, PAD.min.z), PAD.max), SOD)
    scatter(b, turf, "moss_block", chance=0.05, find="grass_block")

    floor(
        b,
        Region.corners((5, GRADE, 9), (7, GRADE, 12)),
        [("dirt_path", 5), ("coarse_dirt", 2), ("gravel", 1)],
    )

    box(b, PLINTH, FOOTING)
    scatter(b, PLINTH, "mossy_cobblestone", chance=0.3, find=STONE_FINDS)
    floor(b, GROUND_ROOM, BOARDS)


# ------------------------------------------------------------------- shell ---


def shell(b: BuildContext) -> None:
    """Rubble walls, timber corner posts, and moss climbing the first courses."""
    walls(b, SHELL, RUBBLE)
    for post in SHELL.corners_at():
        pillar(b, post, RUBBLE, role=Role.TRIM)
    scatter(
        b,
        Region.corners((0, SILL, 0), (12, SILL + 1, 8)),
        "mossy_cobblestone",
        chance=0.22,
        find=STONE_FINDS,
    )
    scatter(
        b,
        Region.corners((0, EAVES - 1, 0), (12, EAVES, 8)),
        "stone",
        chance=0.15,
        find=["cobblestone"],
    )


def frame_and_floors(b: BuildContext) -> None:
    """Ceiling joists, the loft deck with its stairwell, the flight, and the partition."""
    for x in (3, 7):
        beam(b, Region.corners((x, LOFT - 1, 1), (x, LOFT - 1, 7)), TIMBER)

    floor(b, Region.corners((1, LOFT, 1), (10, LOFT, 7)), BOARDS)
    floor(b, Region.corners((11, LOFT, 1), (11, LOFT, 2)), BOARDS)

    interior_wall(b, Region.corners((8, SILL, 1), (8, LOFT - 1, 7)), RUBBLE)
    door(b, (8, SILL, 4), Direction.EAST, "spruce_door")

    stair_run(
        b,
        Region.corners((11, SILL, 2), (11, LOFT, 6)),
        FLIGHT,
        facing=Direction.NORTH,
    )
    for z in range(3, 8):
        place(b, (10, EAVES, z), "spruce_fence")


# ---------------------------------------------------------------- openings ---


def opening(
    b: BuildContext,
    region: Region,
    *,
    outward: Direction,
    along: Direction,
    shutters: bool = True,
) -> None:
    """One glazed hole with a timber lintel over it, a stone sill under it, shutters beside it."""
    window(b, region, GLASS)
    ax, _, az = (abs(n) for n in along.step)
    ox, _, oz = outward.step
    lo, hi = region.min, region.max
    beam(
        b,
        Region.corners((lo.x - ax, hi.y + 1, lo.z - az), (hi.x + ax, hi.y + 1, hi.z + az)),
        TIMBER,
    )
    beam(
        b,
        Region.corners(
            (lo.x - ax + ox, lo.y - 1, lo.z - az + oz),
            (hi.x + ax + ox, lo.y - 1, hi.z + az + oz),
        ),
        "cobblestone_slab[type=top]",
    )
    if shutters:
        leaf = f"spruce_trapdoor[facing={outward},half=bottom,open=true]"
        for y in range(lo.y, hi.y + 1):
            place(b, (lo.x - ax + ox, y, lo.z - az + oz), leaf)
            place(b, (hi.x + ax + ox, y, hi.z + az + oz), leaf)


def openings(b: BuildContext) -> None:
    """Two windows a side in rhythm, and a door under a lintel and a stone hood."""
    for x in (2, 9):
        opening(
            b,
            Region.corners((x, SILL + 1, 8), (x + 1, SILL + 2, 8)),
            outward=Direction.SOUTH,
            along=Direction.EAST,
        )
    for x in (2, 5):
        opening(
            b,
            Region.corners((x, SILL + 1, 0), (x + 1, SILL + 2, 0)),
            outward=Direction.NORTH,
            along=Direction.EAST,
        )

    door(b, (6, SILL, 8), Direction.SOUTH, "spruce_door")
    window(b, Region.corners((6, SILL + 2, 8), (6, SILL + 2, 8)), GLASS)
    for x in (5, 7):
        pillar(b, Region.corners((x, SILL, 8), (x, SILL + 2, 8)), TIMBER)
    beam(b, Region.corners((5, SILL + 3, 8), (7, SILL + 3, 8)), TIMBER)
    beam(
        b,
        Region.corners((5, SILL + 4, 9), (7, SILL + 4, 9)),
        "mossy_cobblestone_stairs[facing=north]",
    )
    place(b, (4, SILL + 4, 9), TIMBER)  # bracket for the door lamp
    light(b, (4, SILL + 3, 9), "lantern[hanging=true]")
    beam(b, Region.corners((5, DECK, 10), (7, DECK, 10)), "cobblestone_slab")


def gable_window(b: BuildContext) -> None:
    """The loft's light: a framed three-light window in the east gable."""
    window(b, Region.corners((12, EAVES + 1, 3), (12, EAVES + 2, 5)), GLASS)
    for z in (2, 6):
        pillar(b, Region.corners((12, EAVES + 1, z), (12, EAVES + 2, z)), TIMBER)
    beam(b, Region.corners((12, EAVES + 3, 2), (12, EAVES + 3, 6)), TIMBER)
    beam(b, Region.corners((13, EAVES, 2), (13, EAVES, 6)), "cobblestone_slab[type=top]")


# -------------------------------------------------------------------- roof ---


def weather_the_roof(b: BuildContext, roof: Region) -> None:
    """Moss where moss grows: the shaded slope, the lower courses, the eaves."""
    for cell in roof.cells():
        if "stairs" not in str(b.get_block(*cell)):
            continue
        chance = 0.18 if cell.z <= 4 else 0.09
        if cell.y <= roof.min.y + 2:
            chance += 0.08
        if b.rng.random() < chance:
            place(b, cell, "moss_block")
    for x in range(0, 13, 3):
        place(b, (x, roof.min.y - 1, -1), "vine[up=true]")
        place(b, (x + 1, roof.min.y - 1, 9), "vine[up=true]")


# ----------------------------------------------------------------- chimney ---


def chimney(b: BuildContext) -> None:
    """A gable-end stack: battered base, firebox, flue, drip course and pot."""
    lo_z, hi_z = HEARTH_Z
    box(b, Region.corners((-3, GRADE, lo_z - 1), (0, DECK, hi_z + 1)), FOOTING)
    box(b, Region.corners((-2, GRADE, lo_z), (0, 14, hi_z)), RUBBLE)
    scatter(
        b,
        Region.corners((-2, GRADE, lo_z), (0, SILL + 3, hi_z)),
        "mossy_cobblestone",
        chance=0.25,
        find=STONE_FINDS,
    )

    box(b, Region.corners((-1, SILL + 2, lo_z), (-1, 14, hi_z - 1)), "air")  # flue
    box(b, Region.corners((-1, SILL, lo_z), (0, SILL + 1, hi_z)), "air")  # firebox
    box(b, Region.corners((-2, SILL, lo_z), (-2, SILL + 1, hi_z)), "mossy_stone_bricks")
    floor(b, Region.corners((-1, DECK, lo_z), (0, DECK, hi_z)), "stone_bricks")
    beam(b, Region.corners((0, SILL + 2, lo_z), (0, SILL + 2, hi_z)), TIMBER)
    light(b, (-1, SILL, 4), "campfire")

    walls(b, Region.corners((-3, 13, lo_z - 1), (1, 13, hi_z + 1)), "cobblestone_slab")
    walls(b, Region.corners((-2, 15, lo_z), (0, 15, hi_z)), "mossy_cobblestone_wall")


# ---------------------------------------------------------------- interior ---


def furnish_ground(b: BuildContext) -> None:
    """Hall with a hearth, table and benches; a scullery behind the partition."""
    floor(b, Region.corners((1, SILL, 3), (2, SILL, 5)), "brown_carpet")

    for z in (3, 5):  # trestle table
        place(b, (5, SILL, z), "spruce_fence")
    beam(b, Region.corners((5, SILL + 1, 3), (5, SILL + 1, 5)), "spruce_slab[type=top]")
    for z in (3, 4, 5):
        place(b, (4, SILL, z), "spruce_stairs[facing=east]")
        place(b, (6, SILL, z), "spruce_stairs[facing=west]")

    place(b, (1, SILL, 1), "barrel")
    place(b, (2, SILL, 1), "crafting_table")
    place(b, (1, SILL, 7), "cauldron")
    place(b, (2, SILL, 7), "loom")
    place(b, (7, SILL, 1), "bookshelf")
    place(b, (7, SILL, 7), "composter")

    light(b, (3, SILL + 2, 4), "lantern[hanging=true]")
    light(b, (7, SILL + 2, 6), "lantern[hanging=true]")

    place(b, (9, SILL, 1), "barrel")
    place(b, (10, SILL, 1), "barrel")
    place(b, (9, SILL + 1, 1), "barrel")
    place(b, (9, SILL, 7), "smoker[facing=west]")
    light(b, (10, LOFT - 1, 4), "lantern[hanging=true]")


def furnish_loft(b: BuildContext) -> None:
    """Collar beams, a bed under the ridge, and a lamp hung off a collar."""
    for x in (3, 7):
        beam(b, Region.corners((x, EAVES + 2, 2), (x, EAVES + 2, 6)), TIMBER)
    beam(b, Region.corners((1, 12, 4), (11, 12, 4)), TIMBER)

    floor(b, Region.corners((2, EAVES, 3), (4, EAVES, 5)), "brown_carpet")
    place(b, (3, EAVES, 4), "red_bed[facing=north,part=head]")
    place(b, (3, EAVES, 5), "red_bed[facing=north,part=foot]")
    place(b, (2, EAVES, 2), "barrel")
    place(b, (6, EAVES, 4), "bookshelf")
    place(b, (7, EAVES, 6), "flower_pot")
    light(b, (3, EAVES + 1, 4), "lantern[hanging=true]")
    light(b, (7, EAVES + 1, 4), "lantern[hanging=true]")


# --------------------------------------------------------------- outbuild ---


def woodstore(b: BuildContext) -> None:
    """A lean-to against the north wall, tucked under the eave."""
    floor(b, Region.corners((8, GRADE, -3), (12, GRADE, -1)), [("gravel", 2), ("coarse_dirt", 1)])
    for x in (8, 12):
        pillar(b, Region.corners((x, DECK, -3), (x, 3, -3)), TIMBER)
    beam(b, Region.corners((8, 4, -3), (12, 4, -3)), TIMBER)
    for z, y in ((-3, 5), (-2, 6), (-1, 7)):
        beam(
            b,
            Region.corners((8, y, z), (12, y, z)),
            [
                ("mossy_cobblestone_stairs[facing=south]", 2),
                ("cobblestone_stairs[facing=south]", 1),
            ],
        )
    box(b, Region.corners((9, DECK, -2), (11, DECK + 1, -1)), "oak_log[axis=x]")
    place(b, (11, DECK, -3), "barrel")
    light(b, (9, 3, -3), "lantern[hanging=true]")


def garden(b: BuildContext) -> None:
    """Grass, flowers, a lamp post at the gate and moss banked against the walls."""
    meadow = floor(
        b,
        Region.corners((-5, DECK, 10), (15, DECK, 11)),
        [("short_grass", 6), ("poppy", 1), ("dandelion", 1), ("cornflower", 1)],
    )
    scatter(b, meadow, "fern", chance=0.2, find="short_grass")
    box(b, Region.corners((5, DECK, 10), (7, DECK, 11)), "air")

    pillar(b, Region.corners((8, DECK, 10), (8, 4, 10)), TIMBER)  # lamp post
    place(b, (7, 4, 10), TIMBER)  # its arm, out over the path
    light(b, (7, 3, 10), "lantern[hanging=true]")

    for x in range(-1, 14, 2):
        if 5 <= x <= 7:  # the path is worn bare
            continue
        place(b, (x, DECK, 10), "moss_carpet")
    for z in (0, 4, 8):
        place(b, (14, DECK, z), "moss_carpet")
    place(b, (13, DECK, 6), "barrel")
    place(b, (14, DECK, 2), "hay_block")
    place(b, (13, DECK, 2), "hay_block")

    for y in (3, 4, 5):
        place(b, (13, y, 1), "vine[west=true]")
    for y in (4, 5):
        place(b, (-3, y, 4), "vine[east=true]")
    place(b, (13, 6, 7), "vine[west=true]")
