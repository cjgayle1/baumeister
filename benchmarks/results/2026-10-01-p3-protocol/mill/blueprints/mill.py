"""A watermill by a stream, water left out.

Two storeys: a mossy rubble ground floor with stone-brick buttresses holding the
millstones, and a timber-framed plaster loft under a steep spruce gable with a
dormer on each slope. The stream runs north-south down the east side in a
stone-lined channel, dry, and an undershot wheel stands in it on an axle that
runs through the east wall to the pit wheel inside. A sluice gate stands
upstream, a plank footbridge downstream, and a woodshed leans on the west wall.
"""

import math

from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
    Region,
    RoofPlan,
    apron,
    beam,
    box,
    door,
    dormer,
    floor,
    framed_opening,
    furnish,
    gable_roof,
    lean_to,
    light,
    light_rhythm,
    pillar,
    place,
    quoins,
    roof_trim,
    stairwell,
    walls,
    weather,
)
from baumeister.blueprint import BuildContext

API_VERSION = 1

# ---- palette -------------------------------------------------------------
RUBBLE = MaterialSet.of(
    [("cobblestone", 5), ("mossy_cobblestone", 2), ("andesite", 1)],
    trim="stone_bricks",
)
DRESSED = MaterialSet.of([("stone_bricks", 4), ("mossy_stone_bricks", 1), ("cracked_stone_bricks", 1)])
PLASTER = "calcite"
TIMBER = "dark_oak_log"
FRAME = MaterialSet.of("spruce_log", secondary="spruce_slab")
ROOF = MaterialSet.of("spruce_stairs", trim="dark_oak_planks")
ROOF_DRESS = MaterialSet.of("dark_oak_stairs", trim="dark_oak_planks")

# ---- regions -------------------------------------------------------------
SHELL = Region.corners((0, 0, 0), (10, 9, 8))        # whole wall box, the roof sits on it
LOW = Region.corners((0, 0, 0), (10, 4, 8))          # rubble storey
UP = Region.corners((0, 5, 0), (10, 9, 8))           # timber storey
LOW_ROOM = Region.corners((1, 1, 1), (9, 4, 7))
UP_ROOM = Region.corners((1, 6, 1), (9, 9, 7))

CH_X0, CH_X1 = 12, 16        # dry channel, inner width
BANK_W, BANK_E = 11, 17
BED_Y = -4
Z0, Z1 = -6, 13              # the stream runs the length of the site

CY, CZ = 3, 3                # axle height and line
R = 5                        # wheel rim radius
RIMS = (13, 15)


def timber_storey(b: BuildContext) -> None:
    """Plaster panels in a dark oak frame: sole plate, wall plate, corner and mid posts."""
    walls(b, UP, PLASTER)
    for y in (5, 9):
        beam(b, Region.corners((0, y, 0), (10, y, 0)), f"{TIMBER}[axis=x]")
        beam(b, Region.corners((0, y, 8), (10, y, 8)), f"{TIMBER}[axis=x]")
        beam(b, Region.corners((0, y, 1), (0, y, 7)), f"{TIMBER}[axis=z]")
        beam(b, Region.corners((10, y, 1), (10, y, 7)), f"{TIMBER}[axis=z]")
    for x in (0, 5, 10):
        for z in (0, 8):
            pillar(b, Region.corners((x, 6, z), (x, 8, z)), TIMBER)
    for x in (0, 10):
        for z in (2, 6):
            pillar(b, Region.corners((x, 6, z), (x, 8, z)), TIMBER)
    # upturned stair brackets under the eave, one on each post head
    for x in (5,):
        place(b, (x, 9, -1), "dark_oak_stairs[facing=south,half=top]")
        place(b, (x, 9, 9), "dark_oak_stairs[facing=north,half=top]")
    for z in (2, 6):
        place(b, (-1, 9, z), "dark_oak_stairs[facing=east,half=top]")
        place(b, (11, 9, z), "dark_oak_stairs[facing=west,half=top]")


def buttress(b: BuildContext, x: int, z: int, face: Direction) -> None:
    """A stone-brick pier against the rubble wall with a sloped cap at the floor line."""
    pillar(b, Region.corners((x, 0, z), (x, 3, z)), DRESSED)
    place(b, (x, 4, z), f"stone_brick_stairs[facing={face.opposite}]")


def stream(b: BuildContext) -> None:
    """A stone-lined channel cut below the turf, its bed of gravel and stones, dry."""
    for x in (BANK_W, BANK_E):
        box(b, Region.corners((x, BED_Y, Z0), (x, -1, Z1)), RUBBLE)
        beam(b, Region.corners((x, 0, Z0), (x, 0, Z1)), DRESSED)
    box(b, Region.corners((CH_X0, BED_Y - 1, Z0), (CH_X1, BED_Y - 1, Z1)), "dirt")
    box(b, Region.corners((CH_X0, BED_Y, Z0), (CH_X1, BED_Y, Z1)),
        [("gravel", 5), ("cobblestone", 1), ("coarse_dirt", 2)])


def sluice(b: BuildContext) -> None:
    """Upstream gate: two posts on the banks, a head beam, the gate half drawn."""
    z = -5
    for x in (BANK_W, BANK_E):
        pillar(b, Region.corners((x, 1, z), (x, 3, z)), "spruce_log")
    beam(b, Region.corners((BANK_W, 4, z), (BANK_E, 4, z)), "spruce_log[axis=x]")
    beam(b, Region.corners((CH_X0, -2, z), (CH_X1, 0, z)), "spruce_planks")
    for x in (13, 15):
        pillar(b, Region.corners((x, 1, z), (x, 3, z)), "iron_chain")


def footbridge(b: BuildContext) -> None:
    z0, z1 = 10, 12
    box(b, Region.corners((CH_X0, 0, z0), (CH_X1, 0, z1)), "spruce_planks")
    for x in (CH_X0 - 1, CH_X1 + 1):
        beam(b, Region.corners((x, 0, z0 - 1), (x, 0, z1 + 1)), DRESSED)
    for z in (z0, z1):
        beam(b, Region.corners((BANK_W, 1, z), (BANK_E, 1, z)), "spruce_fence")


def wheel(b: BuildContext) -> None:
    """Undershot wheel in the y-z plane: two rims, boards between them, spokes to the axle."""
    ring = []
    for step in range(720):
        a = math.tau * step / 720
        cell = (round(R * math.sin(a)), round(R * math.cos(a)))
        if cell not in ring:
            ring.append(cell)
    # close every diagonal step so the rim is one connected piece of timber
    for (y1, z1), (y2, z2) in list(zip(ring, ring[1:] + ring[:1])):
        if y1 != y2 and z1 != z2:
            ring.append(min(((y1, z2), (y2, z1)), key=lambda c: abs(math.hypot(*c) - R)))
    for x in RIMS:
        for dy, dz in ring:
            b.set_block(x, CY + dy, CZ + dz, "dark_oak_log")
    # twelve paddle boards, spanning both rims one cell proud of them
    for k in range(12):
        a = math.tau * k / 12
        sy, sz = math.sin(a), math.cos(a)
        y, z = CY + round(R * sy), CZ + round(R * sz)
        if abs(sy) >= abs(sz):
            y += 1 if sy > 0 else -1
        else:
            z += 1 if sz > 0 else -1
        beam(b, Region.corners((RIMS[0], y, z), (RIMS[1], y, z)), "spruce_planks")
    # spokes on both rims
    for x in RIMS:
        pillar(b, Region.corners((x, CY + 1, CZ), (x, CY + R - 1, CZ)), "dark_oak_fence")
        pillar(b, Region.corners((x, CY - R + 1, CZ), (x, CY - 1, CZ)), "dark_oak_fence")
        beam(b, Region.corners((x, CY, CZ + 1), (x, CY, CZ + R - 1)), "dark_oak_fence")
        beam(b, Region.corners((x, CY, CZ - R + 1), (x, CY, CZ - 1)), "dark_oak_fence")
    # axle through the wall to the pit wheel, resting on a pier on the far bank
    pillar(b, Region.corners((BANK_E, 1, CZ), (BANK_E, CY - 1, CZ)), DRESSED)
    beam(b, Region.corners((7, CY, CZ), (BANK_E, CY, CZ)), "stripped_spruce_log[axis=x]")
    # pit wheel and the upright shaft it drives
    pillar(b, Region.corners((7, 1, CZ), (7, 4, CZ)), "spruce_log")
    beam(b, Region.corners((7, CY, CZ - 2), (7, CY, CZ + 2)), "spruce_planks")


def build(b: BuildContext) -> None:
    # ground: one turf sheet over the site, then the mill's own apron and path
    for x0, x1 in ((-5, BANK_W - 1), (BANK_E + 1, 20)):
        box(b, Region.corners((x0, -1, Z0), (x1, -1, Z1)), "dirt")
        box(b, Region.corners((x0, 0, Z0), (x1, 0, Z1)), "grass_block")
    apron(b, SHELL, MaterialSet.of("grass_block", secondary="dirt", trim="dirt_path"),
          margin=1, path=Direction.SOUTH, path_width=3)
    box(b, Region.corners((4, 0, 10), (6, 0, 11)), "dirt_path")
    box(b, Region.corners((7, 0, 11), (10, 0, 11)), "dirt_path")

    stream(b)
    sluice(b)
    footbridge(b)

    # mill body
    floor(b, LOW, "spruce_planks")
    walls(b, LOW, RUBBLE)
    quoins(b, LOW, DRESSED)
    timber_storey(b)
    floor(b, UP_ROOM.moved(y=-1).face(Direction.DOWN), "spruce_planks")
    for x in (2, 8):
        buttress(b, x, -1, Direction.NORTH)
        buttress(b, x, 9, Direction.SOUTH)

    # openings
    door(b, (5, 1, 8), Direction.SOUTH, "spruce_door")
    framed_opening(b, Region.corners((5, 1, 8), (5, 2, 8)), FRAME, outward=Direction.SOUTH, glazing=None)
    framed_opening(b, Region.corners((5, 2, 0), (5, 3, 0)), FRAME, outward=Direction.NORTH)
    framed_opening(b, Region.corners((10, 2, 6), (10, 3, 6)), FRAME, outward=Direction.EAST)
    framed_opening(b, Region.corners((0, 2, 4), (0, 3, 4)), FRAME, outward=Direction.WEST)
    for x in (3, 7):
        framed_opening(b, Region.corners((x, 7, 0), (x, 8, 0)), FRAME, outward=Direction.NORTH,
                       shutters="spruce_trapdoor")
        framed_opening(b, Region.corners((x, 7, 8), (x, 8, 8)), FRAME, outward=Direction.SOUTH,
                       shutters="spruce_trapdoor")
    for x, out in ((0, Direction.WEST), (10, Direction.EAST)):
        framed_opening(b, Region.corners((x, 7, 4), (x, 8, 4)), FRAME, outward=out,
                       shutters="spruce_trapdoor")

    # roof, with a dormer lighting the loft on each slope
    roof = gable_roof(b, SHELL, ROOF, pitch=1, overhang=1, ends="spruce_planks")
    plan = RoofPlan.gable(SHELL)
    for fz, out in ((9, Direction.SOUTH), (-1, Direction.NORTH)):
        fy = plan.skin_y(5, fz) + 1
        dormer(b, Region.corners((4, fy, fz), (6, fy + 1, fz)), ROOF, outward=out,
               walls="spruce_planks")
    roof_trim(b, roof, ROOF_DRESS, fascia=False)
    # gable lights into the roof space, and a sack-hoist arm under each dormer
    for x, out in ((0, Direction.WEST), (10, Direction.EAST)):
        framed_opening(b, Region.corners((x, 11, 4), (x, 12, 4)), FRAME, outward=out)
    for z, hook in ((-2, -2), (10, 10)):
        beam(b, Region.corners((5, 10, z), (5, 10, z)), "dark_oak_log[axis=z]")
        pillar(b, Region.corners((5, 8, hook), (5, 9, hook)), "iron_chain")

    # woodshed on the west wall, a stack of split logs under it either side of the window
    lean_to(b, Region.corners((0, 1, 1), (0, 4, 7)),
            MaterialSet.of("spruce_stairs", secondary="spruce_slab"),
            outward=Direction.WEST, depth=3, posts="spruce_log", plate=False)
    for z0, z1 in ((1, 3), (5, 7)):
        box(b, Region.corners((-2, 1, z0), (-1, 2, z1)), "spruce_log[axis=z]")

    wheel(b)

    # ground floor: the millstones on their hurst frame, the stair, the sacks
    stairwell(b, Region.corners((2, 1, 1), (6, 5, 1)), "spruce_stairs", facing=Direction.EAST,
              railing="spruce_fence")
    box(b, Region.corners((3, 1, 3), (5, 1, 5)), "spruce_planks")
    box(b, Region.corners((3, 2, 3), (5, 2, 5)), "smooth_stone_slab")
    place(b, (4, 3, 4), "composter")
    for at in ((1, 1, 7), (2, 1, 7), (1, 1, 6), (9, 1, 1)):
        place(b, at, "barrel")
    place(b, (1, 2, 7), "hay_block")
    place(b, (8, 1, 7), "grindstone")
    light_rhythm(b, LOW_ROOM, "lantern[hanging=true]", pitch=4)

    # loft: the miller's bed, a counter of stores, sacks of grain
    furnish(b, Region.corners((1, 6, 5), (2, 6, 7)), "white_bed", cluster=Cluster.BED,
            facing=Direction.NORTH)
    furnish(b, Region.corners((9, 6, 2), (9, 7, 6)),
            MaterialSet.of(["barrel", "barrel", "crafting_table"], secondary="spruce_slab"),
            cluster=Cluster.COUNTER, facing=Direction.WEST)
    for at in ((8, 6, 7), (7, 6, 7), (8, 7, 7)):
        place(b, at, "hay_block")
    light_rhythm(b, UP_ROOM, "wall_torch", pitch=4)

    # the yard: a lantern post at the door, sacks waiting for the cart, ferns on the banks
    pillar(b, Region.corners((3, 1, 10), (3, 2, 10)), "spruce_fence")
    light(b, (3, 3, 10), "lantern")
    for at in ((7, 1, 9), (8, 1, 9), (7, 2, 9)):
        place(b, at, "hay_block")
    place(b, (9, 1, 9), "barrel")
    for at in ((10, 1, -3), (9, 1, -4), (18, 1, 6), (18, 1, -1), (19, 1, 9), (-3, 1, -2), (1, 1, 11)):
        place(b, at, "fern" if at[0] % 2 else "short_grass")
    for at in ((-4, 1, 9), (-3, 1, 10), (19, 1, 1)):
        place(b, at, "poppy" if at[2] % 2 else "dandelion")

    # age the stone along the water line
    weather(b, Region.corners((BANK_W, BED_Y, Z0), (BANK_E, 0, Z1)), "mossy_cobblestone",
            chance=0.3, cluster=1, find="cobblestone")
