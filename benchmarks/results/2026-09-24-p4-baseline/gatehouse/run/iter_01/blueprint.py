"""A gatehouse: two stone towers flanking an arched gate, joined by a covered walkway over it."""

from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
    Region,
    RoofPlan,
    Ridge,
    Role,
    apron,
    beam,
    box,
    chimney,
    door,
    doorway,
    floor,
    framed_opening,
    furnish,
    hearth,
    gable_roof,
    ladder,
    light,
    pillar,
    place,
    plinth,
    quoins,
    roof_trim,
    walls,
    weather,
    window,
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

WALL_TRIM = MaterialSet.of(WALL.blocks(Role.TRIM)[0])
QUOIN = MaterialSet.of([("stone_bricks", 4), ("mossy_stone_bricks", 2)])
SHUTTER = "dark_oak_trapdoor"
PLASTER = "white_terracotta"
DOOR = "spruce_door"

# --- regions -----------------------------------------------------------------
SITE = Region.corners((0, 0, 0), (20, 0, 6))

# West tower: two storeys, stone below, timber-framed plaster above.
WT = Region.corners((0, 1, 0), (6, 9, 6))
WT_STONE = Region.corners((0, 1, 0), (6, 4, 6))
WT_BEAM = Region.corners((0, 5, 0), (6, 5, 6))
WT_TIMBER = Region.corners((0, 6, 0), (6, 9, 6))
WT_DECK = Region.corners((1, 5, 1), (5, 5, 5))

# East tower: three storeys, stone to the second deck, timber-framed top.
ET = Region.corners((14, 1, 0), (20, 14, 6))
ET_STONE = Region.corners((14, 1, 0), (20, 9, 6))
ET_BEAM = Region.corners((14, 10, 0), (20, 10, 6))
ET_TIMBER = Region.corners((14, 11, 0), (20, 14, 6))
ET_DECK1 = Region.corners((15, 5, 1), (19, 5, 5))
ET_DECK2 = Region.corners((15, 10, 1), (19, 10, 5))

# Gate passage between the towers, faces inset one cell.
PASSAGE_FLOOR = Region.corners((7, 0, 0), (13, 0, 6))
GATE_S = Region.corners((7, 1, 1), (13, 4, 1))
GATE_N = Region.corners((7, 1, 5), (13, 4, 5))
ARCH_S = Region.corners((9, 1, 1), (11, 3, 1))
ARCH_N = Region.corners((9, 1, 5), (11, 3, 5))

# Walkway over the gate.
WALK_DECK = Region.corners((7, 5, 1), (13, 5, 5))
WALK_WALLS = Region.corners((7, 6, 1), (13, 9, 5))

WT_ROOF = RoofPlan.gable(WT, pitch=2, overhang=1, ridge=Ridge.NORTH_SOUTH)
ET_ROOF = RoofPlan.gable(ET, pitch=2, overhang=1, ridge=Ridge.NORTH_SOUTH)
STACK = Region.corners((-2, 0, 2), (0, WT_ROOF.ridge_y + 3, 4))
ET_STACK = Region.corners((20, 0, 2), (22, ET_ROOF.ridge_y + 3, 4))


def tower_windows(b: BuildContext, x0: int, x1: int, z0: int, z1: int, y: int, sides) -> None:
    """One framed, shuttered window centred on each named face, two tall from course y."""
    xm, zm = (x0 + x1) // 2, (z0 + z1) // 2
    at = {
        Direction.SOUTH: Region.corners((xm, y, z1), (xm, y + 1, z1)),
        Direction.NORTH: Region.corners((xm, y, z0), (xm, y + 1, z0)),
        Direction.EAST: Region.corners((x1, y, zm), (x1, y + 1, zm)),
        Direction.WEST: Region.corners((x0, y, zm), (x0, y + 1, zm)),
    }
    for side in sides:
        framed_opening(b, at[side], FRAME, outward=side, shutters=SHUTTER)


def timber_storey(b: BuildContext, band: Region, storey: Region) -> None:
    """A floor-line beam, plaster infill and dark oak corner posts."""
    walls(b, band, FRAME, role=Role.TRIM)
    walls(b, storey, PLASTER)
    for post in storey.corners_at():
        pillar(b, post, FRAME)


def build(b: BuildContext) -> None:
    # Ground and floors.
    apron(b, SITE, GROUND, margin=2, path=Direction.SOUTH, path_width=3)
    floor(b, Region.corners((9, 0, 7), (11, 0, 8)), GROUND, role=Role.TRIM)
    floor(b, PASSAGE_FLOOR, GROUND, role=Role.TRIM)
    floor(b, Region.corners((0, 0, 0), (6, 0, 6)), FLOOR)
    floor(b, Region.corners((14, 0, 0), (20, 0, 6)), FLOOR)

    # Tower shells.
    walls(b, WT_STONE, WALL)
    timber_storey(b, WT_BEAM, WT_TIMBER)
    walls(b, ET_STONE, WALL)
    timber_storey(b, ET_BEAM, ET_TIMBER)
    floor(b, WT_DECK, FLOOR, role=Role.SECONDARY)
    floor(b, ET_DECK1, FLOOR, role=Role.SECONDARY)
    floor(b, ET_DECK2, FLOOR, role=Role.SECONDARY)

    quoins(b, WT_STONE, QUOIN)
    quoins(b, ET_STONE, QUOIN)
    # The plinth breaks under each ground-floor window, where the sill stands proud instead.
    plinth(b, WT_STONE, PLINTH, courses=1, reserve=[
        WT_STONE.face(Direction.EAST),
        Region.corners((2, 1, 0), (4, 1, 0)), Region.corners((2, 1, 6), (4, 1, 6))])
    plinth(b, ET_STONE, PLINTH, courses=1, reserve=[
        ET_STONE.face(Direction.WEST),
        Region.corners((16, 1, 0), (18, 1, 0)), Region.corners((16, 1, 6), (18, 1, 6)),
        Region.corners((20, 1, 2), (20, 1, 4))])

    # The gate: two inset walls with dressed arches and a raised portcullis.
    for wall_region, arch in ((GATE_S, ARCH_S), (GATE_N, ARCH_N)):
        walls(b, wall_region, WALL)
        doorway(b, arch, WALL_TRIM, jambs=False)
    framed_opening(b, ARCH_S, FRAME, outward=Direction.SOUTH, glazing=None, sill=False)
    framed_opening(b, ARCH_N, FRAME, outward=Direction.NORTH, glazing=None, sill=False)
    # The portcullis, raised, its teeth showing under the south lintel.
    window(b, Region.corners((9, 3, 1), (11, 3, 1)), "iron_bars")
    window(b, Region.corners((9, 2, 1), (9, 2, 1)), "iron_bars")
    window(b, Region.corners((11, 2, 1), (11, 2, 1)), "iron_bars")
    # The gate leaves, standing open against the north mouth.
    door(b, (9, 1, 5), Direction.SOUTH, DOOR, opened=True)
    door(b, (11, 1, 5), Direction.SOUTH, DOOR, opened=True)

    # Walkway over the gate.
    floor(b, WALK_DECK, FLOOR, role=Role.SECONDARY)
    beam(b, Region.corners((7, 5, 1), (13, 5, 1)), FLOOR, role=Role.TRIM)
    beam(b, Region.corners((7, 5, 5), (13, 5, 5)), FLOOR, role=Role.TRIM)
    # The walk is walled in stone, with two framed windows over each approach.
    for side in (Direction.NORTH, Direction.SOUTH):
        box(b, WALK_WALLS.face(side), WALL)
    for z, side in ((1, Direction.NORTH), (5, Direction.SOUTH)):
        for x in (9, 11):
            framed_opening(b, Region.corners((x, 7, z), (x, 8, z)), FRAME, outward=side)

    # Doors: off the passage into each tower, and onto the walkway.
    for at, facing in (((6, 1, 3), Direction.EAST), ((14, 1, 3), Direction.WEST),
                       ((6, 6, 3), Direction.EAST), ((14, 6, 3), Direction.WEST)):
        door(b, at, facing, DOOR)
        x, y, z = at
        framed_opening(b, Region.corners((x, y, z), (x, y + 1, z)), FRAME, outward=facing,
                       glazing=None, sill=False)

    # Windows.
    tower_windows(b, 0, 6, 0, 6, 2, (Direction.SOUTH, Direction.NORTH))
    tower_windows(b, 0, 6, 0, 6, 7, (Direction.SOUTH, Direction.NORTH))
    tower_windows(b, 14, 20, 0, 6, 2, (Direction.SOUTH, Direction.NORTH))
    tower_windows(b, 14, 20, 0, 6, 7, (Direction.SOUTH, Direction.NORTH))
    tower_windows(b, 14, 20, 0, 6, 12, (Direction.SOUTH, Direction.NORTH))

    # Roofs.
    wt_roof = gable_roof(b, WT, ROOF, pitch=2, overhang=1, ridge=Ridge.NORTH_SOUTH, ends=PLASTER)
    et_roof = gable_roof(b, ET, ROOF, pitch=2, overhang=1, ridge=Ridge.NORTH_SOUTH, ends=PLASTER)
    walk_roof = gable_roof(b, WALK_WALLS, ROOF, pitch=1, overhang=0, ridge=Ridge.EAST_WEST,
                           ends=PLASTER)
    roof_trim(b, wt_roof, TRIM)
    roof_trim(b, et_roof, TRIM)
    roof_trim(b, walk_roof, TRIM, fascia=False)

    # The west tower's stack, with the guard room fire.
    chimney(b, STACK, WALL, batter=1, firebox=Direction.EAST, hearth=1)
    chimney(b, ET_STACK, WALL, batter=1, firebox=Direction.WEST, hearth=1)

    # Interiors.
    # Each ladder stops a course short of the deck it climbs through; the deck cell is the hatch.
    for column, facing in (((1, 1), Direction.SOUTH), ((19, 1), Direction.SOUTH)):
        x, z = column
        ladder(b, Region.corners((x, 1, z), (x, 4, z)), facing=facing)
        box(b, Region.corners((x, 5, z), (x, 5, z)), "air")
    ladder(b, Region.corners((19, 6, 5), (19, 9, 5)), facing=Direction.NORTH)
    box(b, Region.corners((19, 10, 5), (19, 10, 5)), "air")

    furnish(b, Region.corners((3, 6, 3), (4, 6, 5)), MaterialSet.of("red_bed", secondary="barrel",
            trim="brown_carpet"), cluster=Cluster.BED, facing=Direction.NORTH)
    furnish(b, Region.corners((16, 1, 3), (17, 2, 5)), MaterialSet.of(
        "spruce_slab", secondary="spruce_fence", trim="spruce_stairs"),
        cluster=Cluster.TABLE, facing=Direction.NORTH)
    furnish(b, Region.corners((15, 6, 1), (17, 7, 1)), MaterialSet.of(
        [("barrel", 2), ("crafting_table", 1)], secondary="spruce_slab"),
        cluster=Cluster.COUNTER, facing=Direction.SOUTH)
    place(b, (17, 11, 5), "cartography_table")
    furnish(b, Region.corners((3, 1, 4), (4, 2, 6)).moved(z=-1), MaterialSet.of(
        "spruce_slab", secondary="spruce_fence", trim="spruce_stairs"),
        cluster=Cluster.TABLE, facing=Direction.NORTH)
    place(b, (5, 1, 1), "barrel")
    # The winch room over the gate: a windlass drum and its stores.
    place(b, (10, 6, 2), "grindstone")
    place(b, (8, 6, 2), "barrel")
    place(b, (12, 6, 2), "barrel")
    place(b, (12, 6, 4), "chest")

    light(b, (4, 3, 5), "wall_torch", facing=Direction.NORTH)
    light(b, (4, 8, 1), "wall_torch", facing=Direction.SOUTH)
    light(b, (17, 4, 2), "lantern[hanging=true]")
    light(b, (16, 9, 3), "lantern[hanging=true]")
    light(b, (16, 11, 2), "lantern")
    light(b, (10, 4, 3), "lantern[hanging=true]")
    light(b, (10, 11, 3), "lantern[hanging=true]")

    # Weathering: damp stone low, moss at the eaves, damp ground at the foot.
    for stone in (WT_STONE, ET_STONE):
        low = Region.corners((stone.min.x - 2, 1, stone.min.z - 2), (stone.max.x + 2, 3, stone.max.z + 2))
        weather(b, low, WALL, role=Role.SECONDARY, chance=0.3,
                cluster=2, find=["cobblestone", "andesite", "stone"])
    for roof, eave in ((wt_roof, WT_ROOF.eave_y), (et_roof, ET_ROOF.eave_y)):
        ring = Region.corners((roof.min.x, eave, roof.min.z), (roof.max.x, eave + 1, roof.max.z))
        weather(b, ring, ROOF, role=Role.ACCENT, chance=0.15, cluster=1, reshape=True,
                find=["spruce_stairs", "dark_oak_stairs"])
    weather(b, SITE.outset(2, y=0), GROUND, role=Role.ACCENT, chance=0.15, cluster=2,
            find="grass_block")
