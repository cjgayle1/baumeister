"""The shape of the document: what order it reads in, and the prose between the generated parts.

Everything hand-written in the reference lives here, and everything else is read off the code.
The split is deliberate. A paragraph that explains what a `Region` is has no source to be
generated from and would be invented afresh by every reader otherwise; a list of primitives has
exactly one source and must never be typed twice.

The prose is written for a reader who has never seen `src/`. It carries no decision numbers, no
file paths into this repository and no reference to a document they cannot open, because every
one of those is a dead end to the person this file is for.
"""

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True)
class Section:
    """One group of the primitives chapter: the module it is generated from, and its heading."""

    module: str
    title: str


SECTIONS: Final = (
    Section("baumeister.api.massing", "Massing"),
    Section("baumeister.api.openings", "Openings"),
    Section("baumeister.api.roofs", "Roofs"),
    Section("baumeister.api.interior", "Interior"),
    Section("baumeister.api.postprocess", "Post-hoc"),
    Section("baumeister.api.techniques.openings", "Dressed openings"),
    Section("baumeister.api.techniques.depth", "Depth and texture"),
    Section("baumeister.api.techniques.roof", "Roof additions"),
    Section("baumeister.api.techniques.weathering", "Weathering"),
    Section("baumeister.api.techniques.interior", "Interior fittings"),
    Section("baumeister.api.techniques.ground", "Ground"),
)
"""The order the document reads in: kind first, then this, then name inside a group.

The catalog sorts by kind then name, which is right for a catalog and wrong for a document: an
author reading `beam, box, ceiling, door, flat_roof` learns nothing about the vocabulary's shape.
A module in the catalog and not in this tuple refuses rather than being appended silently, so a
new group of primitives or techniques is a deliberate edit here and never a quiet reordering of
what the author reads.
"""

SHARED_PARAMETERS: Final = ("region", "materials", "material", "role", "thickness", "reserve")
"""Explained once in Conventions and not in every docstring.

The prose test reads this tuple: a parameter that is not here is named in its own function's
docstring or the build fails, which is what makes "the author never has to guess a parameter" a
condition rather than a hope.
"""

VALUES: Final = (
    "Region",
    "Cell",
    "BlockState",
    "MaterialSet",
    "Materials",
    "Weighted",
    "Role",
    "Direction",
    "Ridge",
    "RoofPlan",
    "Support",
    "Cluster",
    "Pattern",
    "Find",
)
"""Every type that appears in a rendered signature, in the order they are best read in.

The prose test reads this tuple too: a capitalised name in an annotation that is neither a
builtin nor documented here is a name the author cannot resolve.
"""

HIDDEN: Final = frozenset({"Region.of"})
"""Members of a documented value that a blueprint never calls.

`Region.of` lifts an engine-side measurement into a region, which only the library itself ever
has in its hand. Printing it would put a type in front of the author that they cannot get, and
this file's whole promise is that there is nothing in it they have to guess at.
"""

ALIASES: Final = {
    "Materials": (
        "What a primitive accepts wherever it asks what to build out of. A block string, a "
        "`BlockState` or a `MaterialSet`, and the primitive coerces whichever it is given, so "
        '`walls(b, region, "cobblestone")` and `walls(b, region, STONE)` are the same call.'
    ),
    "Weighted": (
        "What one role of a material set is given: one block, a list of blocks drawn evenly, or "
        "a list of `(block, weight)` pairs drawn in proportion. Weights are any positive numbers "
        'and are read as ratios, so `[("cobblestone", 3), ("mossy_cobblestone", 1)]` is three '
        "parts to one."
    ),
    "Pattern": "One block to match against a cell: a name, or a name with the properties to match.",
    "Find": (
        "What `replace` and `scatter` look for: one pattern, or a sequence of them. A pattern "
        "with properties matches only the cells carrying them, and a pattern without matches "
        "every cell of that block whatever its properties are."
    ),
}
"""A type alias carries no docstring at runtime, so the one sentence it needs is written here."""

TITLE: Final = "Baumeister building API reference"

FRONT_MATTER: Final = """---
type: reference
title: Baumeister building API reference
generated: true
command: uv run baumeister reference --write
---"""

OPENING: Final = """This is the whole vocabulary a blueprint is written in: the values every call
is made of, the blocks it may reach for, and every primitive and technique with what each of its
parameters means. It is generated from the code, so nothing in it can be out of date with what
the library actually does.

Read it once from the top. The order is the order you build in."""

WRITING_A_BLUEPRINT: Final = """A blueprint is an ordinary Python file. There is no sandbox:
loops, functions, comprehensions and arithmetic are all available. Two lines make it a blueprint,
`API_VERSION = 1` and a `build(b)` function, and everything else is yours.

```python
from baumeister.api import Region, walls
from baumeister.blueprint import BuildContext

API_VERSION = 1


def build(b: BuildContext) -> None:
    walls(b, Region.sized((0, 0, 0), width=9, height=4, length=7), "cobblestone")
```

Everything in this reference is imported from `baumeister.api`. `b` is the build context the
runner hands to `build`. It carries the raw verbs, described under
[The raw escape hatch](#the-raw-escape-hatch), and the seeded generator `b.rng`; every primitive
and technique takes it first and writes through it.

Build the file:

```
uv run baumeister build cottage.py --seed 1
```

That writes a run directory under `runs/` holding the finished schematic and a set of rendered
views, and prints the path to each. `--seed` is optional and recorded either way: the same
blueprint with the same seed gives the same building, because every random choice in the library
draws from `b.rng`.

Three commands read a finished build back in text, so you can check what you made without
opening a picture:

```
uv run baumeister query stats
uv run baumeister query plan --level 1
uv run baumeister query block 4 1 2
```

`stats` says how big the build is, how many blocks it holds, how many storeys were found in it
and what it is made of. `plan` draws one storey as an ASCII floor plan with a legend. `block`
says what one cell finished up as. All three read the newest run under `runs/` unless `--run`
names another.

A fourth command checks the building rather than describing it:

```
uv run baumeister lint
```

Nine checks over the rooms the build derived: blocks floating free of the structure, gaps in a
walkable floor, doors with nothing to stand on, a storey nothing reaches, a room with no light,
a room with no way in, blocks outside the palette tiers, interior open to the sky, and long
stretches of exterior face at one depth. It prints a count and the first
locations for each, and a last line giving the share of cells that came from the raw escape
hatch rather than from a primitive or a technique. `build` runs the same checks itself and
writes them beside the views, so a finding never waits for you to ask. Nothing here fails a
build: a broken blueprint fails, a merely bad building lints.

Run it after every build. A finding is the cheapest correction you will get, and every one of
these is something a person would notice in the pictures a moment later.

**The last of the nine, flat walls, is the one worth knowing the rule for**, because it is the
only one you design against rather than fix afterwards. On each of the four sides of the build,
at every course a room stands in, from a storey's floor up to its ceiling, it finds the outermost
placed cell at each position along that side and calls the distance in to it the depth. A stretch
of positions at one depth is a face, and **a face nine or more positions long is a finding; eight
is not**.

Four things follow from that, and every one of them costs a build cycle to find out:

- **It reads whatever is in those courses**, not only walls. A roof slope, a plinth ring, gable
  fill and a terrace edge all sit at courses a room stands in, so all of them read as faces. Every
  finding names which kind it is: `wall` has room air behind it, `roof` is a run mostly made of
  stairs and slabs, and `fill` is solid with no room behind it. A finding reads
  `north roof face, 15 long at depth 1`, so you can tell a roof course from an elevation without
  going back to the pictures.
- **Depth means occlusion, not material.** A cell standing one in front of the face breaks the
  run. A different block, a glass pane set in the wall, a quoin in a second stone at the same
  depth: none of them break anything, because none of them changes how far in the first placed
  cell is.
- **So what breaks a run is something standing proud**: a shutter, a sill one cell out, a lean-to
  post, a chimney breast, a band of `wall_relief` standing out from the wall, a buttress clearing
  the plinth by one. A roof slope is broken by a dormer or by a chimney punched through it.
- **Whatever you do about it has to be deterministic.** Scattered lumps move when an unrelated
  region changes the draw sequence, and a run that was broken stops being broken. Use `weather`
  at `chance=1.0` over a named strip, or place the cells yourself.

**Everything you read back is in build space**: coordinates count from the build's own north-west
floor corner, not from your blueprint's origin, so a plan reads the same wherever you built. View
names carry the same numbers. The set drawn without being asked is four isometric views, a top
view, one cutaway per storey found in the build and one section, and the number in a `cut_y06` or
a `sec_x04` is a build-space one. Lay a subsoil pad at `y = -2` and a deck you wrote at `y = 1`
is floor `y = 3` in the stats, under a `cut_y` named for that and not for what you typed. You
never have to work the difference out: `baumeister query stats` prints it on its `origin` row, as
`build = blueprint + (dx, dy, dz)`, and lint prints every location in both frames, yours first.

**Every picture `build` draws is at one scale**, `1024` divided by the longest side of its
bounding box, floored at 8 pixels a block and capped at 48. The box is everything you placed,
terrain included. At 21 blocks or fewer on the longest side the scale sits at the cap, so ground
inside that costs nothing. Past 21 the scale falls as the longest side grows, so ground that
lengthens it costs detail in every view, including the ones only about the building.

**A blueprint is ordinary Python, so it can `print`.** That is the cheapest way to find out what
a call wrote: `print(b.get_block(4, 6, 3))` after a roof tells you the facing it chose."""

WORKED_EXAMPLE_INTRO: Final = """One small cottage, end to end: a plank deck, mixed stone walls,
two windows down one side, a door, a lantern on the floor and a gable roof with stone gable ends.
Every call in it is explained further down."""

WORKED_EXAMPLE: Final = '''
"""A one-room cottage: stone walls, a plank deck, two windows, a door and a gable roof."""

from baumeister.api import (
    Direction,
    MaterialSet,
    Region,
    door,
    floor,
    gable_roof,
    light,
    walls,
    window_grid,
)
from baumeister.blueprint import BuildContext

API_VERSION = 1

STONE = MaterialSet.of(
    [("cobblestone", 3), ("mossy_cobblestone", 1)],
    trim="stripped_oak_log",
)

DECK = Region.sized((0, 0, 0), width=9, height=1, length=7)
SHELL = Region.sized((0, 1, 0), width=9, height=4, length=7)


def build(b: BuildContext) -> None:
    floor(b, DECK, "oak_planks")
    walls(b, SHELL, STONE)
    window_grid(b, SHELL.face(Direction.WEST), "glass_pane", width=1, height=2, gap=3)
    door(b, (4, 1, 6), Direction.SOUTH)
    light(b, (2, 1, 5), "lantern")
    gable_roof(b, SHELL, "oak_stairs", pitch=1, overhang=1, ends=STONE)'''.strip("\n")

WORKED_EXAMPLE_NOTES: Final = """Four things in that file are worth naming, because they are the
habits the rest of the vocabulary assumes.

The regions are declared at the top and shared. `DECK` and `SHELL` stand on the same footprint
one course apart, so the walls sit on the deck rather than in it. Writing the boxes down once and
naming them is what keeps a building consistent as it grows.

`STONE` is a material set with weights. Three parts cobblestone to one part mossy draws a mottled
wall instead of a flat one, and the `trim` role gives the roof's ridge line and the gable ends
something other than the wall block to be made of. A bare string would have worked everywhere a
set does.

The window grid is given a face of the shell rather than coordinates. `SHELL.face(Direction.WEST)`
is the one-cell-thick west side of the box, and the grid spaces its openings across it and keeps a
margin of wall at every edge, so moving or resizing `SHELL` moves the windows with it.

The roof is given the walls, not a roof-shaped region, which is why the same region is right for
both calls."""

COORDINATES: Final = """Coordinates are your own world coordinates, whole numbers, with the origin
wherever you put it. **x runs east, y runs up, z runs south**, which is the game's own frame, so
north is `-z` and the lowest course of a building is its smallest `y`. A `Region` holds both its
corners inclusively, so a region from `y = 1` to `y = 4` is four courses tall and never three.

A block is named as a string. The namespace is optional, so `oak_planks` and
`minecraft:oak_planks` are the same block. Properties go in square brackets, comma separated, with
no spaces:

```
oak_stairs[facing=east,half=bottom]
lantern[hanging=true]
oak_door[facing=south,half=lower]
```

Any string of that shape is accepted wherever a block or a material is asked for, so you never
have to build a `BlockState` by hand.

**A stair's `facing` is the direction the surface ascends toward**, not the way it leans. A slope
falling to the north carries `facing=south` the whole way down, so a gable's north eave is
`facing=south`. That holds for every stair you write by hand, a step, a door hood, a shed roof
laid as beams; get it backwards and the slope reads inside out from every angle.

**States are recorded as you write them and completed afterwards.** A primitive sets the states it
owns, a door's `facing` and `half`, a roof stair's `facing`, and leaves the rest alone. Before the
build is written out, a finalizer computes every state that depends on a block's neighbours:
fence and wall connections, pane connections, stair corners, door hinges, slab doubling. So you
never write `shape=outer_left` or `north=true`, and a wall you built out of four separate calls
still joins up."""

VALUES_INTRO: Final = """The types every call is written in. All of them are imported from
`baumeister.api`.

The ones with members listed are string enums: a member is also its own lowercase word, so
`f"oak_stairs[facing={Direction.EAST}]"` writes `oak_stairs[facing=east]` and you never have to
remember how the game spells one."""

CONVENTIONS: Final = """**`b` comes first.** Every primitive and technique is a plain function
whose first argument is the build context, so a helper you write inside your own blueprint has
exactly the shape of a shipped one. `b` is left out of the signatures below to keep them readable;
it is always there, and always first.

**Six parameter names mean the same thing everywhere**, and are explained here rather than in
every entry:

- **`region`** is where the call builds: a `Region`, in your own coordinates. The call writes
  inside it and never outside it, with one kind of exception: the roofs, and the techniques that
  dress a region (an opening, a wall face, a plinth, a chimney, the ground in front of a
  building), reach around it by design, and each one's entry says how far. For the roofs that
  is the paragraph below.
- **`materials`**, or **`material`** where a call takes one set, is what it builds out of: a block
  string, a `BlockState` or a `MaterialSet`. One block is drawn per cell written.
- **`role`** is which role of the set this call draws from, `Role.PRIMARY` unless it says
  otherwise. It always answers something, because a set falls back accent to trim to secondary to
  primary.
- **`thickness`** is how many blocks in from the face the call reaches, counted in blocks, so the
  thinnest anything gets is `1`. A thickness at or past the half-span of the region fills it solid
  rather than refusing.
- **`reserve`** is the bays to keep clear, on the five calls that run along a face:
  `window_row`, `wall_relief`, `quoins`, `plinth` and `apron`. A bay is a `Region`, and `reserve`
  takes one bay or a list of them; an opening's own region grown a cell each side is the usual
  one, so the frame around it is left clear too. A bay has to stand in a wall the call is
  dressing, or it is refused. What keeping it clear means follows from what the call does:
  `quoins` writes nothing inside a bay; `plinth` and `apron` write nothing in the ground in front
  of a bay, at any course they lay; `window_row` and `wall_relief` cut the run at every bay and
  lay out each stretch on its own. A stretch too short to hold one opening or one band is
  refused rather than left blank, and to leave one blank on purpose you grow the bay to the
  wall's end, which leaves no stretch there to refuse.

**A roof is handed the walls it sits on and does its own arithmetic.** The eave lands one course
above the wall top and hangs `overhang` cells outside on all four sides, the gable ends included,
and the region a roof returns includes that overhang. The skin climbs `pitch` courses per cell
stepped inward, so over the wall line it sits `overhang * pitch` courses above the eave, and a
gable's ridge lands at `eave + ((span - 1) // 2) * pitch` with `span` the footprint across the
slope axis plus twice the overhang. Those are the sums you plan a chimney height or a loft with,
and `RoofPlan` does them for you: `RoofPlan.gable(walls).ridge_y` is that number without the
arithmetic, and `skin_y(x, z)` is the course the skin tops out at in one column, which is what a
dormer face and a chimney are placed against.

**So an upper storey needs a knee wall.** At the default pitch and overhang of 1, walls topping
out at `y = 4` put the eave at `y = 5` and the first roof cell over the wall at `y = 6`. A deck
at the eave course meets the roof there and clears one course a cell in, which is not a room
anyone stands up in. Run the walls past the deck and lay the deck below the eave.

**Every call returns the region it wrote**, so one call feeds the next:
`deck = floor(b, room, "oak_planks")` hands back the courses the deck occupies, and
`gable_roof(b, walls_region, "oak_stairs")` hands back the box the roof fills. The one exception
is `window_grid`, which returns one region per opening it made.

**Every refusal from a primitive or technique is an `ApiError`**, and a refusal stops the build.
Nothing is silently skipped and nothing is approximated: a region that cannot hold what you asked
for, a block with nothing to hold it up, a flight whose run does not match its rise are all
refusals, and the message names what was asked for, what was wrong with it and usually the size or
the cell that would work. The failure is reported as one line naming your blueprint file and the
line in it that raised, so there is no stack to read. The raw verbs refuse the same way, as one
line naming the line that wrote them. The leaf types below all inherit from `ApiError`; you do not
need to catch any of them, and catching one to carry on is the one thing that turns a loud failure
into a quiet wrong building."""

VOCABULARY_INTRO: Final = """Three tiers, and the tier decides how a block reads rather than
whether it works. The **core** tier is the default vocabulary, the architectural set to reach for
without thinking. The **decor** tier is there by name when a room needs furnishing. Everything
else in the game is off by default: it still builds, and the build lint reports it as off-palette,
so reach past these lists deliberately.

A disciplined palette is most of what separates a builder's work from a pile of materials.
Choose it before designing anything, part by part: for each part of the building, the walls, the
roof, the timbers, the floors, one block or one weighted list for each role a material set has,
so at most four choices a part. When a style is named, its tables hold those choices and a
weighted list from a table is one choice however many blocks it holds; otherwise choose each
from these two tiers together and give it a ratio. Build the whole thing out of what you chose.
A style's palette draws on core and decor alike, since a mossy roof and the moss on it are
decor.

That count is of what you choose, not of what gets placed. A weighted list places every block in
it, the techniques that furnish, light and roof a building place blocks of their own, and
furniture, glazing, lights, plants and terrain are blocks too. The material count a build
reports counts every one of them, so a disciplined cottage with a garden and a furnished room
reports forty-odd materials and is not undisciplined. The two numbers are not the same number.

Names are bare below; they are all `minecraft:` blocks, and the stairs, slabs, walls, fences,
doors and trapdoors in them all take the property syntax above."""

RAW_HATCH: Final = """`b` carries three raw verbs and the seeded generator. They are the floor
under the whole library, and they are there for the thing no primitive covers:

```python
b.set_block(x, y, z, state)                    # one cell
b.fill(x1, y1, z1, x2, y2, z2, state)          # every cell of an inclusive box
b.get_block(x, y, z)                           # what is there now, as a BlockState
b.rng                                          # the build's seeded random.Random
```

`state` is a block string or a `BlockState`, and a bad block name fails on the line that wrote it.

**Raw placements are counted.** Every cell a primitive or technique writes carries that call's
name; a cell written straight through `set_block` or `fill` carries none, and the build lint
reports those as a share of the whole building and holds the share under a ceiling. The count is
not a scolding: each raw call is read as a note about which primitive or technique the vocabulary
is missing. Use them where you need them, and prefer a primitive everywhere else.

`b.rng` is a standard `random.Random` seeded from the run's seed. Draw from it rather than from
the `random` module, or the same seed will stop reproducing the same building."""

PRIMITIVES_INTRO: Final = """Every primitive takes `b` first, writes inside the region it is given
and returns what it wrote."""

TECHNIQUES_INTRO: Final = """A technique is a named move a builder makes, one step above a
primitive: it takes a region and dresses it. Same shape as a primitive, `b` first, and its cells
are attributed the same way."""

TECHNIQUES_EMPTY: Final = """**None are registered yet.** This vocabulary is primitives alone, so
anything a technique would have done is yours to compose out of the calls above."""

PRIMITIVES_EMPTY: Final = """**None are registered.** Something is wrong with this build of
baumeister: a blueprint has nothing but the raw verbs to write with."""

UNRENDERED_INTRO: Final = """These blocks build and paste correctly, but the renderer has no model
for them, so they draw as a magenta placeholder in every picture of your build. Use them if the
building wants them, and do not read the placeholder as a mistake you made."""

EXTRAS: Final = {
    "HORIZONTAL": (
        "The four wall directions, north, east, south and west, clockwise from north. What to "
        "walk when a call has to do something to every side of a building."
    ),
    "BuildContext": (
        "The type of `b`. Annotate `build(b: BuildContext)` with it; you never construct one."
    ),
    "CatalogEntry": (
        "One record in the catalog `catalog()` returns: a name, a kind, a signature and a "
        "docstring."
    ),
    "Kind": "`Kind.PRIMITIVE` or `Kind.TECHNIQUE`, the two kinds a catalog record comes in.",
    "catalog": (
        "`catalog()` lists every registered primitive and technique. It is what generated this "
        "file, and it is how a tool asks what the vocabulary holds."
    ),
    "entry": "`entry(name)` is one catalog record, looked up by name.",
    "primitive": (
        "The decorator that registers a primitive. Marking a helper of your own with it is how "
        "a helper that keeps recurring becomes part of the library."
    ),
    "technique": "The same decorator, for a technique.",
    "support_of": (
        "`support_of(block)` answers what kind of thing would hold that block up, as a set of "
        "`Support` members. It is the weaker half of what `place` asks: `place` asks this and "
        "then whether the neighbour in that direction offers it, so a block this says needs a "
        "floor can still be refused where you put it."
    ),
}
"""Every other public name, with the one line it needs.

Nothing on the import surface goes undocumented: the renderer checks that every name in
`baumeister.api.__all__` is a catalog entry, a value, an error or a line here, because a name an
author can import and cannot look up is exactly the guess this file exists to remove.
"""
