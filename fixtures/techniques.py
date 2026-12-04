"""The technique sheet: every registered technique applied to a plain box, before and after, for
the eye.

A property test can say a relief band stands one cell proud at every fourth position and that a
quoin alternates by course. It cannot say whether the wall reads as relieved or the corner as
toothed. This sheet is what answers that, and it is the one artifact of the technique steps that a
human looks at rather than runs. Batches two and three add rows to it; nothing already here is
reordered.

How to read it, north to south, one row per technique in the order the technique selection lists
them: `framed_opening`, `window_row`, `wall_relief`, `quoins`, `plinth`, then batch two's
`weather`, `dormer`, `lean_to`, `roof_trim` and `chimney`, then batch three's `stairwell`,
`hearth`, `furnish`, `light_rhythm` and `apron`. Every row is a pair of
identical 13 by 5 by 7 cobblestone shells, the untouched box at the west and the dressed box nine
cells east of it, with eight cells of clear ground between one row and the next so no box's
shadow reaches another. The sheet's lowest course is `y = 0`, where every box stands; a row that
lays ground is lifted by `GROUND` and beds both its boxes on that course, so nothing on the
sheet floats and no row lowers the sheet under another. Anything a row needs on both boxes
before the technique runs, the door that `window_row` and `plinth` keep clear of, is written on
both, so the
difference between the two boxes in a row is exactly the technique. Everything a technique
dresses faces south, which is the face the south-east iso and the south elevation read. An
interior row lays its work in the north half of the box, against the north and west walls,
because the section the driver draws from the south keeps the north half and the dollhouse cut
from `iso_045` sees the inside faces of the north and west walls: the flight runs east along the
row one in from the north wall, the hearth is on the west wall opening east, the bed's head is
against the north wall at the west end, the counter is along the north wall at the east end, the
table stands in the middle row, and the lanterns' one row falls on the middle row by the
rhythm's own arithmetic.

The sheet is looked at one row at a time. Rendered as one picture, five rows already drew at 14
pixels a block and fifteen would draw at the 8-pixel floor, so `scripts/render_sheet.py` builds
each row alone through `build_row` and renders it into its own directory:

    uv run python -m scripts.render_sheet /tmp/rows --seed 1

`uv run baumeister build fixtures/techniques.py` still builds the whole sheet, which is what lint
reads.

Every dressing is chosen for value contrast against the cobblestone box, which is a mid grey.
Smooth sandstone is pale and flat, so quoins and relief bands read as light stone against the
dark field; a stripped oak frame is pale and its dark oak shutters stand off it as dark leaves; a
pale plinth carries a grey slab drip; a tan oak roof carries dark green moss, dark oak trim and a
red brick stack. What to check, row by row. The framed opening has a pale
post each side of its glazing, a pale lintel across the top with its grain running along, a
smooth grey slab sill standing one cell proud below and two dark leaves standing off the wall
beside the posts, clearly separate from them. The window row has one framed window either side
of the door at the same height, symmetric about it, touching neither the door's bay nor a corner.
The relief has three pale piers standing proud of the south face at equal spacing, none at a
corner, and its other faces flat, which shows it did only the face it was given. The quoins are
pale toothed corners alternating course by course at every corner, and the wall between corners
is untouched grey. The plinth is two pale stepped courses proud of the wall on all four sides
with a grey slab drip on the upper step, cut back at the door's bay on both steps and on the
drip so the threshold is open, and nothing inside the box moved. The weather row
carries a tan gable roof with a slab ridge on both boxes, and on the dressed roof dark green sits
in patches of several touching cells rather than as single dots, lumpy where a full block stands
in a stair cell, with the ridge, the gable ends and the box untouched. The dormer is a
three-wide gabled box standing on the dressed roof's south eave with a glazed hole in its face,
grey cheeks and a tan roof of its own whose two little slopes meet the main slope in a clean
valley, its ridge running back into the main ridge; the plain roof is unbroken. The lean-to is a
low
outshot against the south wall whose roof falls at half the main roof's pitch, tucked under the
eave and standing on two pale posts with a plate between them. The roof trim darkens the two
gable-end edges from eave to ridge, hangs a dark board under both long eaves and darkens the
ridge line, with the field still tan. The chimney is a red brick stack at the east gable end on
a battered base wrapping its three outer sides, rising through the verge and clear of the ridge,
with a grey drip two courses under its top and a brick-wall pot with the flue open in the middle;
inside the box a firebox opens through the east wall with a campfire in it. The stairwell is a
slot two cells long in the dressed lid near its north side with a tan tread at its east end and
tan fence posts standing on the lid around the slot and the tread on three sides, open at the
east end where the climber steps off, and in the section a tan flight of four steps rising east
from the floor to the lid with the slot open over its upper two; the plain lid is unbroken. The
light rhythm is three lanterns hanging from the dressed lid at even spacing along the middle
row, the middle one centred, and the plain ceiling bare. The hearth row carries a red stack on
the west wall of both boxes; in the section the dressed box's west wall shows a dark opening two
courses tall at floor level with a campfire in it, a dark timber beam across the top of the
opening, a dark shelf standing one cell into the room at the beam's course and a pale stone
floor in front of the opening, while the plain box shows the same opening and fire with grey
stone around it and nothing else. The furnish row has three things standing on the dressed
floor and nothing on the plain one: at the west end a red bed with its head against the north
wall and a barrel beside its head, in the middle a table with a pale slab top on fence legs and
a row of stair seats in front of it, and at the east end against the north wall a run of
barrels and work blocks with a slab shelf above them. The apron row lifts both boxes one
course and beds them on dirt: the dressed box stands in a green apron two cells wide on all
four sides with a worn brown path three cells wide running from the middle of its south face to
the apron's south edge, level with the box's floor and over one course of dirt, and the plain
box stands on bare dirt with no apron.

Every material is one block per role, so the same sheet comes out at every seed unless a row is
`seeded`, in which case its technique draws from `b.rng` and only the shape of the difference is
pinned. `stand` is a box grown by everything a row may reach outside it, on the ground and
above, and the sheet's tests hold every placed cell inside one row's stand.
"""

from collections.abc import Callable
from typing import NamedTuple

from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
    Region,
    apron,
    chimney,
    door,
    dormer,
    floor,
    framed_opening,
    furnish,
    gable_roof,
    hearth,
    hollow_box,
    lean_to,
    light_rhythm,
    plinth,
    quoins,
    roof_trim,
    stairwell,
    wall_relief,
    weather,
    window_row,
)
from baumeister.blueprint import BuildContext

API_VERSION = 1

Prepare = Callable[[BuildContext, Region], None]


class Row(NamedTuple):
    """One technique on the sheet: its name, the untouched box, and the dressed one."""

    name: str
    before: Region
    after: Region
    prepare: Prepare
    """Written on both boxes, before the technique, so the pair differs only by the technique."""
    apply: Prepare
    """Written on the after box only."""
    seeded: bool = False
    """True when the technique draws from `b.rng` in a way the sheet cannot pin: the before and
    after boxes still differ by the technique alone, but not by the same cells at every seed."""


WIDTH, HEIGHT, LENGTH = 13, 5, 7
"""Thirteen wide so a door bay and a framed window either side fit with a cell of margin."""

PAIR_GAP = 9
"""At least 2 * CLEARANCE + 1, so the two grown boxes of a pair never touch."""
ROW_GAP = 8
CLEARANCE = 4
"""The most any row reaches outside its box on the ground: a lean-to three deep and its overhang."""
HEADROOM = 8
"""The most any row reaches above its box: a chimney's pot three courses over the ridge."""
GROUND = 1
"""The course a row may lay under its boxes: an apron's subsoil."""

WALL = "cobblestone"
DRESSED = "smooth_sandstone"
FRAME = MaterialSet.of("stripped_oak_log", secondary="smooth_stone_slab")
SHUTTER = "dark_oak_trapdoor"
DOOR = "spruce_door"
FOOTING = MaterialSet.of(DRESSED, trim="cobblestone_slab")
ROOF = MaterialSet.of("oak_stairs", secondary="oak_planks", trim="oak_slab")
MOSS = "moss_block"
LEAN = MaterialSet.of("oak_stairs", secondary="oak_slab")
POST = "stripped_oak_log"
TRIM = MaterialSet.of("dark_oak_stairs", secondary="dark_oak_slab", trim="dark_oak_slab")
STACK = MaterialSet.of(
    "bricks", secondary="mossy_stone_bricks", trim="smooth_stone_slab", accent="brick_wall"
)
STACK_DEPTH = 3
STACK_RISE = 12
"""The stack's top course over the box's floor: three courses over the ridge of a five-tall box."""
FLIGHT = MaterialSet.of("spruce_stairs", secondary="spruce_planks")
RAIL = "spruce_fence"
LAMP = "lantern[hanging=true]"
FLIGHT_RUN = 4
"""Treads from the standing course to the lid of a five-tall box."""
LAMP_PITCH = 3
FIREPLACE = MaterialSet.of("dark_oak_log", secondary=DRESSED, trim="dark_oak_slab")
BEDROOM = MaterialSet.of("red_bed", secondary="barrel", trim="red_carpet")
TABLE = MaterialSet.of("spruce_slab", secondary="spruce_fence", trim="spruce_stairs")
COUNTER = MaterialSet.of(
    [("barrel", 2), ("crafting_table", 1), ("smoker", 1)], secondary="spruce_slab"
)
STACK_RUN = 5
"""The west stack is five wide so its firebox, the run less a jamb each side, is three wide."""
SOD = MaterialSet.of(
    [("grass_block", 19), ("coarse_dirt", 1)],
    secondary="dirt",
    trim=[("dirt_path", 5), ("coarse_dirt", 2), ("gravel", 1)],
)
"""The early cottage's turf at the author's own next-build mix, one coarse cell in twenty, on
dirt, with the author's path mix as the trim."""

HOLE_WIDTH = 2
BAND_LOW, BAND_HIGH = 1, 2
"""The two courses every opening on the sheet sits in: above the floor course, below the lintel."""


def nothing(b: BuildContext, box: Region) -> None:
    pass


def south_door(b: BuildContext, box: Region) -> None:
    door(b, (_middle(box), box.min.y + BAND_LOW, box.max.z), Direction.SOUTH, DOOR)


def framed(b: BuildContext, box: Region) -> None:
    first = _middle(box) - HOLE_WIDTH // 2
    hole = Region.corners(
        (first, box.min.y + BAND_LOW, box.max.z),
        (first + HOLE_WIDTH - 1, box.min.y + BAND_HIGH, box.max.z),
    )
    framed_opening(b, hole, FRAME, outward=Direction.SOUTH, shutters=SHUTTER)


def door_bay(box: Region) -> Region:
    """The door's own cells grown a cell each side, which is the bay a technique is handed so it
    keeps off the threshold. One value, so the row that glazes and the row that plinths agree."""
    return Region.corners(
        (_middle(box) - 1, box.min.y + BAND_LOW, box.max.z),
        (_middle(box) + 1, box.min.y + BAND_HIGH, box.max.z),
    )


def row_of_windows(b: BuildContext, box: Region) -> None:
    band = Region.corners(
        (box.min.x, box.min.y + BAND_LOW, box.max.z), (box.max.x, box.min.y + BAND_HIGH, box.max.z)
    )
    window_row(b, band, FRAME, outward=Direction.SOUTH, reserve=door_bay(box), shutters=SHUTTER)


def relieved(b: BuildContext, box: Region) -> None:
    wall_relief(b, box.face(Direction.SOUTH), DRESSED, outward=Direction.SOUTH)


def cornered(b: BuildContext, box: Region) -> None:
    quoins(b, box, DRESSED)


def based(b: BuildContext, box: Region) -> None:
    plinth(b, box, FOOTING, courses=2, reserve=door_bay(box))


def roofed(b: BuildContext, box: Region) -> None:
    gable_roof(b, box, ROOF, ends=WALL)


def roof_of(box: Region) -> Region:
    """The region `roofed` writes, by the reference's own sums: the eave one above the wall top
    and one cell outside it, the ridge `(span - 1) // 2` above the eave."""
    eave = box.max.y + 1
    span = box.length + 2
    return Region.corners(
        (box.min.x - 1, eave, box.min.z - 1), (box.max.x + 1, eave + (span - 1) // 2, box.max.z + 1)
    )


def mossed(b: BuildContext, box: Region) -> None:
    weather(b, roof_of(box), MOSS, chance=0.3, cluster=1, find="oak_stairs", reshape=True)


def dormered(b: BuildContext, box: Region) -> None:
    """A three-wide dormer on the south eave, its ridge running back into the main ridge."""
    middle = _middle(box)
    face = Region.corners(
        (middle - 1, box.max.y + 2, box.max.z + 1), (middle + 1, box.max.y + 3, box.max.z + 1)
    )
    dormer(b, face, ROOF, outward=Direction.SOUTH, walls=WALL)


def leaned(b: BuildContext, box: Region) -> None:
    lean_to(b, box.face(Direction.SOUTH), LEAN, outward=Direction.SOUTH, depth=3, posts=POST)


def trimmed(b: BuildContext, box: Region) -> None:
    roof_trim(b, roof_of(box), TRIM)


def stacked(b: BuildContext, box: Region) -> None:
    """A stack straddling the east wall at the box's middle, its firebox opening into the box."""
    middle = (box.min.z + box.max.z) // 2
    stack = Region.corners(
        (box.max.x, box.min.y, middle - 1),
        (box.max.x + STACK_DEPTH - 1, box.min.y + STACK_RISE, middle + 1),
    )
    chimney(b, stack, STACK, firebox=Direction.WEST, hearth=box.min.y + 1)


def welled(b: BuildContext, box: Region) -> None:
    """A four-tread flight climbing east from the standing course to the lid, one row in from
    the north wall, with the well cut in the lid and railed."""
    flight = Region.corners(
        (box.min.x + 2, box.min.y + 1, box.min.z + 2),
        (box.min.x + 1 + FLIGHT_RUN, box.max.y, box.min.z + 2),
    )
    stairwell(b, flight, FLIGHT, facing=Direction.EAST, railing=RAIL)


def lit(b: BuildContext, box: Region) -> None:
    """Three lanterns under the lid along the middle row."""
    light_rhythm(b, box.inset(1), LAMP, pitch=LAMP_PITCH)


def west_stack(b: BuildContext, box: Region) -> None:
    """A stack straddling the west wall at the box's middle, its firebox opening east into the
    box, on both boxes, so the pair differs by the hearth's dressing alone."""
    middle = _middle_row(box)
    half = STACK_RUN // 2
    stack = Region.corners(
        (box.min.x - STACK_DEPTH + 1, box.min.y, middle - half),
        (box.min.x, box.min.y + STACK_RISE, middle + half),
    )
    chimney(b, stack, STACK, firebox=Direction.EAST, hearth=box.min.y + 1)


def fired(b: BuildContext, box: Region) -> None:
    """The hearth over the west stack's room-side face at the firebox courses, jambs included:
    the same face the chimney opened its firebox through."""
    middle = _middle_row(box)
    half = STACK_RUN // 2
    face = Region.corners(
        (box.min.x, box.min.y + 1, middle - half), (box.min.x, box.min.y + 2, middle + half)
    )
    hearth(b, face, FIREPLACE, outward=Direction.EAST)


def furnished(b: BuildContext, box: Region) -> None:
    """A bed nook at the west end against the north wall, a table with benches in the middle
    row, and a counter with a shelf along the north wall at the east end, all facing south."""
    y0 = box.min.y + 1
    bed = Region.corners((box.min.x + 1, y0, box.min.z + 1), (box.min.x + 2, y0, box.min.z + 3))
    furnish(b, bed, BEDROOM, cluster=Cluster.BED, facing=Direction.SOUTH)
    table = Region.corners(
        (box.min.x + 4, y0, box.min.z + 2), (box.min.x + 7, y0 + 1, box.min.z + 4)
    )
    furnish(b, table, TABLE, cluster=Cluster.TABLE, facing=Direction.SOUTH)
    counter = Region.corners(
        (box.min.x + 8, y0, box.min.z + 1), (box.min.x + 11, box.max.y - 1, box.min.z + 1)
    )
    furnish(b, counter, COUNTER, cluster=Cluster.COUNTER, facing=Direction.SOUTH)


def bedded(b: BuildContext, box: Region) -> None:
    """One course of dirt under the box's footprint at the sheet's lowest course, on both boxes,
    so the plain box stands on bare earth and the apron's subsoil is dirt over dirt."""
    floor(b, box.face(Direction.DOWN).moved(y=-GROUND), "dirt")


def turfed(b: BuildContext, box: Region) -> None:
    """Turf two cells out on all four sides at the box's floor course, one course of subsoil
    under it, and a worn path from the middle of the south face to the apron's edge."""
    apron(b, box.face(Direction.DOWN), SOD, path=Direction.SOUTH)


def stand(box: Region) -> Region:
    """The box grown by the clearance on the ground, the headroom above and the ground below:
    everything a row may write, and the region its pictures are judged in."""
    return Region.corners(
        (box.min.x - CLEARANCE, box.min.y - GROUND, box.min.z - CLEARANCE),
        (box.max.x + CLEARANCE, box.max.y + HEADROOM, box.max.z + CLEARANCE),
    )


def _middle(box: Region) -> int:
    return (box.min.x + box.max.x) // 2


def _middle_row(box: Region) -> int:
    return (box.min.z + box.max.z) // 2


def _row(
    index: int, name: str, prepare: Prepare, apply: Prepare, *, seeded: bool = False, lift: int = 0
) -> Row:
    before = Region.sized(
        (0, lift, index * (LENGTH + ROW_GAP)), width=WIDTH, height=HEIGHT, length=LENGTH
    )
    return Row(name, before, before.moved(x=WIDTH + PAIR_GAP), prepare, apply, seeded)


ROWS: tuple[Row, ...] = (
    _row(0, "framed_opening", nothing, framed),
    _row(1, "window_row", south_door, row_of_windows),
    _row(2, "wall_relief", nothing, relieved),
    _row(3, "quoins", nothing, cornered),
    _row(4, "plinth", south_door, based),
    _row(5, "weather", roofed, mossed, seeded=True),
    _row(6, "dormer", roofed, dormered),
    _row(7, "lean_to", roofed, leaned),
    _row(8, "roof_trim", roofed, trimmed),
    _row(9, "chimney", roofed, stacked),
    _row(10, "stairwell", nothing, welled),
    _row(11, "hearth", west_stack, fired),
    _row(12, "furnish", nothing, furnished, seeded=True),
    _row(13, "light_rhythm", nothing, lit),
    _row(14, "apron", bedded, turfed, seeded=True, lift=GROUND),
)
"""In the order the technique selection lists them; a later batch appends, never reorders. The
one exception was the `dormer` row, landed after the other three of its batch and inserted
between `weather` and `lean_to` so the sheet reads in the selection's order."""


def build_row(b: BuildContext, row: Row) -> None:
    """Both boxes, the prepare on both, the technique on the after box."""
    for box in (row.before, row.after):
        hollow_box(b, box, WALL)
        row.prepare(b, box)
    row.apply(b, row.after)


def build(b: BuildContext) -> None:
    for row in ROWS:
        build_row(b, row)
