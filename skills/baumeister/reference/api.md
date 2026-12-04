---
type: reference
title: Baumeister building API reference
generated: true
command: uv run baumeister reference --write
---

# Baumeister building API reference

baumeister 0.1.0, API version 1, 23 primitives, 15 techniques.
Generated from the code by `uv run baumeister reference`; it is never edited by hand,
because a docstring is the only place any of it is written down.

This is the whole vocabulary a blueprint is written in: the values every call
is made of, the blocks it may reach for, and every primitive and technique with what each of its
parameters means. It is generated from the code, so nothing in it can be out of date with what
the library actually does.

Read it once from the top. The order is the order you build in.

## Contents

- [Writing a blueprint](#writing-a-blueprint)
- [A worked example](#a-worked-example)
- [Coordinates and block states](#coordinates-and-block-states)
- [Values](#values)
- [Conventions](#conventions)
- [The block vocabulary](#the-block-vocabulary)
- [The raw escape hatch](#the-raw-escape-hatch)
- [Primitives](#primitives)
  - [Massing](#massing): `beam`, `box`, `ceiling`, `floor`, `frame`, `hollow_box`, `pillar`, `walls`
  - [Openings](#openings): `door`, `doorway`, `window`, `window_grid`
  - [Roofs](#roofs): `flat_roof`, `gable_roof`, `hip_roof`, `shed_roof`
  - [Interior](#interior): `interior_wall`, `ladder`, `light`, `place`, `stair_run`
  - [Post-hoc](#post-hoc): `replace`, `scatter`
- [Techniques](#techniques)
  - [Dressed openings](#dressed-openings): `framed_opening`, `window_row`
  - [Depth and texture](#depth-and-texture): `plinth`, `quoins`, `wall_relief`
  - [Roof additions](#roof-additions): `chimney`, `dormer`, `lean_to`, `roof_trim`
  - [Weathering](#weathering): `weather`
  - [Interior fittings](#interior-fittings): `furnish`, `hearth`, `light_rhythm`, `stairwell`
  - [Ground](#ground): `apron`

## Writing a blueprint

A blueprint is an ordinary Python file. There is no sandbox:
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
a call wrote: `print(b.get_block(4, 6, 3))` after a roof tells you the facing it chose.

## A worked example

One small cottage, end to end: a plank deck, mixed stone walls,
two windows down one side, a door, a lantern on the floor and a gable roof with stone gable ends.
Every call in it is explained further down.

```python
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
    gable_roof(b, SHELL, "oak_stairs", pitch=1, overhang=1, ends=STONE)
```

Four things in that file are worth naming, because they are the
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
both calls.

## Coordinates and block states

Coordinates are your own world coordinates, whole numbers, with the origin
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
still joins up.

## Values

The types every call is written in. All of them are imported from
`baumeister.api`.

The ones with members listed are string enums: a member is also its own lowercase word, so
`f"oak_stairs[facing={Direction.EAST}]"` writes `oak_stairs[facing=east]` and you never have to
remember how the game spells one.

### `Region`

An axis-aligned box in your own coordinates, inclusive at both corners.

The value every primitive takes and returns, so calls chain and a helper you write speaks the
same language as a shipped one. `region.min` and `region.max` are the two corner cells, both
inside the box, so a region from y 1 to y 4 is four courses tall. Build one with
`Region.corners` or `Region.sized` rather than by hand.

- `Region.corners(first: tuple[int, int, int], second: tuple[int, int, int]) -> Region`

  The inclusive box between two opposite corners, given in any order.

- `Region.sized(origin: tuple[int, int, int], *, width: int, height: int, length: int) -> Region`

  The box whose minimum corner is `origin`, counted in blocks on each axis.

- `region.size -> tuple[int, int, int]`

  Width (x), height (y), length (z), each a block count.

- `region.width -> int`

  Blocks across, on x.

- `region.height -> int`

  Blocks up, on y.

- `region.length -> int`

  Blocks deep, on z.

- `region.volume -> int`

  How many cells the box holds, whether or not anything is written in them.

- `region.cells() -> Iterator[Cell]`

  Every cell in the box, ascending y then z then x, so a primitive writes bottom-up.

- `region.face(direction: Direction) -> Region`

  The one-cell-thick slab on that side: `face(Direction.UP)` is the ceiling course.

  A region already one cell thick on that axis is its own face.

- `region.edges() -> tuple[Region, ...]`

  The twelve one-cell-thick lines where two faces meet: four low, four high, four up.

  In order: the four at the bottom, the four at the top, then the four uprights clockwise
  from north-west.

- `region.corners_at() -> tuple[Region, ...]`

  The four full-height uprights, clockwise from north-west, where a pillar goes.

- `region.inset(amount: int = 1, *, x: int | None = None, y: int | None = None, z: int | None = None) -> Region`

  Shrink by `amount` on every axis; a keyword overrides it for that one.

  `inset(1, y=0)` is the horizontal interior at full height. Raises `EmptyRegion` when it
  would leave nothing.

- `region.outset(amount: int = 1, *, x: int | None = None, y: int | None = None, z: int | None = None) -> Region`

  Grow by `amount` on every axis; `outset(1, y=0)` is a roof overhang.

  The same arithmetic as `inset` with the sign flipped, so `outset(n).inset(n)` is identity.

- `region.moved(x: int = 0, y: int = 0, z: int = 0) -> Region`

  The same box somewhere else.

### `Cell`

One position, as a named `(x, y, z)` triple of whole numbers.

A plain tuple everywhere a tuple works, so `cell.x` and `x, y, z = cell` both read, and a
call that takes an `(x, y, z)` takes one of these without being told about it.

### `BlockState`

One block and the properties written on it, namespaced and sorted by construction.

Every block string a call is given parses to one of these, so you rarely build one by hand;
`BlockState.parse("oak_stairs[facing=east]")` is there when you want the value rather than
the string, and `str()` turns it back.

- `BlockState.parse(text: str) -> BlockState`

  Turns `oak_stairs[facing=east]` into a value.

  Syntax only: whether the block exists and whether it carries that property is checked
  later, by the verb that writes it, on the line that wrote it.

- `block_state.get(name: str) -> str | None`

  The value written for that property, or None when it is not written here.

- `block_state.with_properties(**properties: str) -> BlockState`

  The same block with those properties written over whatever was there.

- `block_state.as_dict() -> dict[str, str]`

  The properties as a plain dictionary.

### `MaterialSet`

What a region is built out of: four named roles, each a block or a weighted list.

A role is drawn from once per cell written, using the build's seeded generator, so a weighted
set mottles a wall and the same seed mottles it the same way. Build one with `MaterialSet.of`.

- `MaterialSet.of(primary: Weighted | MaterialSet, *, secondary: Weighted | None = None, trim: Weighted | None = None, accent: Weighted | None = None) -> MaterialSet`

  A material set from a primary role and any of the other three.

  A bare block string or `BlockState` is one role and one block, which is why a primitive
  accepts one wherever it asks for a set. An existing set with no other role given is
  handed straight back; with one it is widened, and what was given wins.

- `material_set.declared(role: Role) -> bool`

  True only for a role this set was given, before any fallback.

- `material_set.blocks(role: Role = Role.PRIMARY) -> tuple[BlockState, ...]`

  The blocks that role draws from, in declared order, with no weights and no draw.

  Answers through the fallback chain like `pick`, so a role that was never declared still
  names the blocks it would produce.

- `material_set.pick(rng: random.Random, role: Role = Role.PRIMARY) -> BlockState`

  One block for that role, drawn with exactly one value from `rng`.

  A role holding one block still draws, so swapping a plain palette for a weighted one
  leaves every later choice in the build where it was.

### `Materials`

```
Materials = str | BlockState | Sequence[str | BlockState] | Sequence[tuple[str | BlockState, float]] | MaterialSet
```

What a primitive accepts wherever it asks what to build out of. A block string, a `BlockState` or a `MaterialSet`, and the primitive coerces whichever it is given, so `walls(b, region, "cobblestone")` and `walls(b, region, STONE)` are the same call.

### `Weighted`

```
Weighted = str | BlockState | Sequence[str | BlockState] | Sequence[tuple[str | BlockState, float]]
```

What one role of a material set is given: one block, a list of blocks drawn evenly, or a list of `(block, weight)` pairs drawn in proportion. Weights are any positive numbers and are read as ratios, so `[("cobblestone", 3), ("mossy_cobblestone", 1)]` is three parts to one.

### `Role`

Which part of a building a block is for: the mass, the relief, the edges, the one detail.

`primary` is the wall, the deck, the roof skin, whatever the call is mostly made of, and is
the role every other one falls back to. `secondary` is the second material a call reaches
for, the solid behind a stair or the mass under a flight. `trim` is the line that finishes a
shape, the ridge course of a roof. `accent` is the rare one, used sparingly and on purpose.

A role is a set a call draws from, never a parameter. `gable_roof(ends=)` is a parameter and
fills the triangular end walls; `trim` is a role and draws the ridge course. Two mechanisms.

**Declare `trim` as a full block or a slab whenever the primary role is stairs.** An
undeclared trim falls back to primary, and a ridge drawn from stairs is written with no
facing, so an odd-span roof made of a bare stair set carries a line of unoriented stairs
along its top.

Members: `Role.PRIMARY`, `Role.SECONDARY`, `Role.TRIM`, `Role.ACCENT`.

### `Direction`

A face of a region, and a value a `facing=` property takes. North is -z, up is +y.

Members: `Direction.NORTH`, `Direction.SOUTH`, `Direction.EAST`, `Direction.WEST`, `Direction.UP`, `Direction.DOWN`.

- `direction.step -> tuple[int, int, int]`

  One cell that way, as an (x, y, z) offset.

- `direction.opposite -> Direction`

  The other end of the same axis.

### `Ridge`

Which way a gable or hip roof's ridge line runs, and so which way its slopes fall.

Members: `Ridge.EAST_WEST`, `Ridge.NORTH_SOUTH`.

### `RoofPlan`

Where a roof's cells land, worked out without building it.

Same arithmetic the roof primitives use, so a plan and the roof it describes cannot
disagree, and a plan refuses exactly what the build would have refused. Ask it before you
build, to know the course a dormer face starts at or the height a chimney has to clear, and
after, to check what you got.

Build one with the constructor that matches the roof: `RoofPlan.gable(walls)` takes what
`gable_roof(b, walls, ...)` takes, less the context and the materials, and so on for the
other three.

- `RoofPlan.gable(region: Region, *, pitch: int = 1, overhang: int = 1, ridge: Ridge | None = None) -> RoofPlan`

  What `gable_roof` would build over the walls `region` names.

- `RoofPlan.hip(region: Region, *, pitch: int = 1, overhang: int = 1) -> RoofPlan`

  What `hip_roof` would build over the walls `region` names.

- `RoofPlan.shed(region: Region, *, fall: Direction = Direction.SOUTH, pitch: int = 1, overhang: int = 1) -> RoofPlan`

  What `shed_roof` would build over the walls `region` names.

- `RoofPlan.flat(region: Region, *, overhang: int = 1) -> RoofPlan`

  What `flat_roof` would build over the walls `region` names.

- `roof_plan.region -> Region`

  The box the roof fills, which is the region the roof primitive hands back.

- `roof_plan.eave_y -> int`

  The lowest course the skin tops out at.

- `roof_plan.ridge_y -> int`

  The highest course the skin tops out at: the ridge of a gable, the peak of a hip, the
  high edge of a shed, the one course of a flat roof.

- `roof_plan.skin_y(x: int, z: int) -> int | None`

  The course the skin tops out at in that column, or None where the roof does not
  reach. A dormer face starts one above it, and a chimney has to clear it.

### `Support`

What a block needs under, over or behind it before the game will keep it.

`NONE` for a block that stands anywhere, `FLOOR` for one that needs a top face below it to
stand on, `GROUND` for one that lies on anything at all, `CEILING` for one that hangs, `WALL`
for one mounted on a sturdy face.

`GROUND` is weaker than `FLOOR` and is the carpets: the game keeps a carpet on any block that
is not air, including a dirt path, which offers no top face and holds no lantern. Probed on
the pinned server rather than taken from the shape facts, which carry no such bit.

Members: `Support.NONE`, `Support.FLOOR`, `Support.GROUND`, `Support.CEILING`, `Support.WALL`.

### `Cluster`

A furniture cluster `furnish` lays: a bed nook, a table with seating, a counter.

Members: `Cluster.BED`, `Cluster.TABLE`, `Cluster.COUNTER`.

### `Pattern`

```
Pattern = str | BlockState
```

One block to match against a cell: a name, or a name with the properties to match.

### `Find`

```
Find = str | BlockState | Sequence[str | BlockState]
```

What `replace` and `scatter` look for: one pattern, or a sequence of them. A pattern with properties matches only the cells carrying them, and a pattern without matches every cell of that block whatever its properties are.

### Also exported

- `HORIZONTAL`: The four wall directions, north, east, south and west, clockwise from north. What to walk when a call has to do something to every side of a building.
- `BuildContext`: The type of `b`. Annotate `build(b: BuildContext)` with it; you never construct one.
- `CatalogEntry`: One record in the catalog `catalog()` returns: a name, a kind, a signature and a docstring.
- `Kind`: `Kind.PRIMITIVE` or `Kind.TECHNIQUE`, the two kinds a catalog record comes in.
- `catalog`: `catalog()` lists every registered primitive and technique. It is what generated this file, and it is how a tool asks what the vocabulary holds.
- `entry`: `entry(name)` is one catalog record, looked up by name.
- `primitive`: The decorator that registers a primitive. Marking a helper of your own with it is how a helper that keeps recurring becomes part of the library.
- `support_of`: `support_of(block)` answers what kind of thing would hold that block up, as a set of `Support` members. It is the weaker half of what `place` asks: `place` asks this and then whether the neighbour in that direction offers it, so a block this says needs a floor can still be refused where you put it.
- `technique`: The same decorator, for a technique.

## Conventions

**`b` comes first.** Every primitive and technique is a plain function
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
into a quiet wrong building.

- `ApiError`: Something the blueprint author did wrong in a call to the building API.
- `BadApron`: An apron was asked for with a margin, a depth or a path that cannot be laid.
- `BadChance`: A scatter chance is outside the range that could freckle anything.
- `BadChimney`: A chimney was asked for from a stack, a firebox or a hearth that cannot carry one.
- `BadContext`: A primitive or technique was called with something other than the build context first.
- `BadFurnishing`: A hearth, a cluster or a light rhythm was asked for from a region, a material or a
- `BadOpening`: An opening was asked for from a region or a direction that cannot hold one.
- `BadRegion`: A region was asked for from coordinates or a size that cannot make one.
- `BadRelief`: A relief, a quoin or a plinth was asked for from a region, a direction or a depth that
- `BadRoof`: A roof was asked for from a footprint, a pitch or an overhang that cannot make one.
- `BadRun`: A flight or a climb cannot be built as asked: a bad facing, run, footprint or material.
- `BadWeather`: A weathering was asked for with a chance or a cluster that could weather nothing.
- `BadWeight`: A material role lists a block at a weight of zero or below, so it could never be drawn.
- `EmptyRegion`: An inset or a sub-region would leave a box with nothing in it. A region is never empty.
- `NoSupport`: A block was placed where nothing would hold it up, so the game would strip it.
- `NotALight`: `light` was given a block the block vocabulary does not list as a light.
- `NotAMaterialChange`: A substitution would change a cell's shape rather than what it is made of.
- `NotAPartition`: An interior wall was given a footprint as thick as it is long, which is a block.
- `NotRegisterable`: A function cannot be registered: no `b` first, no docstring, or a name already taken.
- `UnknownRegistration`: Nothing in the catalog goes by that name.

## The block vocabulary

Three tiers, and the tier decides how a block reads rather than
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
doors and trapdoors in them all take the property syntax above.

### The core tier

- **masonry**: stone, cobblestone, mossy_cobblestone, stone_bricks, mossy_stone_bricks, cracked_stone_bricks, chiseled_stone_bricks, smooth_stone, andesite, polished_andesite, deepslate_bricks, deepslate_tiles, cobbled_deepslate, bricks, mud_bricks, sandstone, smooth_sandstone, cut_sandstone
- **wood**: oak_planks, spruce_planks, dark_oak_planks, birch_planks, oak_log, spruce_log, dark_oak_log, stripped_oak_log, stripped_spruce_log, stripped_dark_oak_log
- **plaster**: white_terracotta, terracotta, white_concrete, calcite
- **glazing**: glass, glass_pane
- **stairs**: oak_stairs, spruce_stairs, dark_oak_stairs, cobblestone_stairs, stone_brick_stairs, deepslate_tile_stairs, brick_stairs, sandstone_stairs
- **slabs**: oak_slab, spruce_slab, dark_oak_slab, cobblestone_slab, stone_brick_slab, smooth_stone_slab, deepslate_tile_slab, brick_slab
- **walls**: cobblestone_wall, stone_brick_wall, mossy_cobblestone_wall
- **fences**: oak_fence, spruce_fence, dark_oak_fence, oak_fence_gate, spruce_fence_gate
- **doors**: oak_door, spruce_door, dark_oak_door
- **trapdoors**: oak_trapdoor, spruce_trapdoor, dark_oak_trapdoor
- **ground**: gravel, dirt_path, grass_block, dirt, coarse_dirt
- **light**: lantern, torch, wall_torch

### The decor tier

- **light**: soul_lantern, copper_lantern, soul_torch, soul_wall_torch, copper_torch, copper_wall_torch, candle, white_candle, brown_candle, red_candle, black_candle, sea_lantern, jack_o_lantern, campfire, soul_campfire
- **hanging**: iron_chain, copper_chain, oak_hanging_sign, oak_wall_hanging_sign, spruce_hanging_sign, spruce_wall_hanging_sign, dark_oak_hanging_sign, dark_oak_wall_hanging_sign
- **signs**: oak_sign, oak_wall_sign, spruce_sign, spruce_wall_sign, dark_oak_sign, dark_oak_wall_sign
- **banners**: white_banner, white_wall_banner, red_banner, red_wall_banner, blue_banner, blue_wall_banner, black_banner, black_wall_banner, yellow_banner, yellow_wall_banner, green_banner, green_wall_banner
- **variants**: oak_button, spruce_button, dark_oak_button, stone_button, birch_trapdoor, iron_trapdoor, mossy_stone_brick_stairs, mossy_stone_brick_slab, mossy_stone_brick_wall, mossy_cobblestone_stairs, mossy_cobblestone_slab, polished_andesite_stairs, polished_andesite_slab, andesite_wall, deepslate_brick_stairs, deepslate_brick_slab, deepslate_brick_wall, deepslate_tile_wall, cobbled_deepslate_wall, brick_wall, mud_brick_stairs, mud_brick_slab, mud_brick_wall, sandstone_slab, sandstone_wall, smooth_sandstone_stairs, smooth_sandstone_slab, cut_sandstone_slab, birch_stairs, birch_slab, birch_fence, birch_door, stone_stairs, stone_slab, iron_bars, andesite_slab, cobbled_deepslate_slab
- **furniture**: flower_pot, decorated_pot, barrel, chest, crafting_table, furnace, smoker, blast_furnace, bookshelf, chiseled_bookshelf, oak_shelf, spruce_shelf, lectern, cartography_table, fletching_table, smithing_table, loom, stonecutter, grindstone, anvil, cauldron, water_cauldron, composter, bell, brewing_stand, enchanting_table, white_bed, red_bed, blue_bed, white_carpet, red_carpet, brown_carpet, gray_carpet
- **garden**: potted_poppy, potted_dandelion, potted_fern, potted_oak_sapling, potted_spruce_sapling, potted_azalea_bush, potted_red_tulip, potted_cornflower, hay_block, moss_block, moss_carpet, vine, glow_lichen, oak_leaves, spruce_leaves, azalea_leaves, flowering_azalea_leaves, short_grass, fern, poppy, dandelion, cornflower, rose_bush, lilac, peony, sweet_berry_bush, pumpkin, carved_pumpkin, melon
- **materials**: tuff, tuff_bricks, polished_tuff, chiseled_tuff, packed_mud, mud, dark_prismarine, prismarine_bricks, quartz_block, quartz_pillar, smooth_quartz, chiseled_sandstone, white_wool, light_gray_terracotta, brown_terracotta, red_terracotta, stripped_birch_log, birch_log, dark_oak_wood, oak_wood, spruce_wood, stripped_oak_wood, stripped_spruce_wood, copper_block, cut_copper, exposed_cut_copper, weathered_cut_copper, oxidized_cut_copper
- **ground**: podzol, rooted_dirt

### Blocks that do not draw

These blocks build and paste correctly, but the renderer has no model
for them, so they draw as a magenta placeholder in every picture of your build. Use them if the
building wants them, and do not read the placeholder as a mistake you made.

black_banner, black_wall_banner, blue_banner, blue_wall_banner, chest, decorated_pot, green_banner, green_wall_banner, red_banner, red_wall_banner, white_banner, white_wall_banner, yellow_banner, yellow_wall_banner

## The raw escape hatch

`b` carries three raw verbs and the seeded generator. They are the floor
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
the `random` module, or the same seed will stop reproducing the same building.

## Primitives

Every primitive takes `b` first, writes inside the region it is given
and returns what it wrote.

### Massing

The eight primitives that build the mass: solids, planes and members.

#### `beam`

```
beam(b, region: Region, materials: Materials, *, role: Role = Role.PRIMARY) -> Region
```

One horizontal member, filled solid: a lintel, a joist, a rail or a roof edge.

Refuses a region taller than its longest horizontal run, because that is a pillar, and the
refusal catches a swapped argument on the author's line. A beam several cells deep is
ordinary. Returns the region.

#### `box`

```
box(b, region: Region, materials: Materials, *, role: Role = Role.PRIMARY) -> Region
```

Fills the region solid, every cell of it, overwriting whatever stood there.

Writes nothing outside the region and leaves nothing inside it untouched. Returns the region,
which is what it wrote.

`"air"` is a material here like any other, and that is how you carve a hole in something
already built: a flue up a chimney, a doorway, a stairwell through a deck.

#### `ceiling`

```
ceiling(b, region: Region, materials: Materials, *, thickness: int = 1,
        role: Role = Role.PRIMARY) -> Region
```

The top courses of the region, its lid, the full width and length of the box.

Thickness is how many courses deep the lid goes, counted down from the region's highest y, so
`thickness=1` writes one course and leaves the course below it air. Returns the slab it
wrote, the top `thickness` courses, which is what a roof sits on.

#### `floor`

```
floor(b, region: Region, materials: Materials, *, thickness: int = 1, role: Role = Role.PRIMARY) -> Region
```

The bottom courses of the region, its deck, the full width and length of the box.

Thickness is how many courses deep the deck goes, counted up from the region's lowest y, so
`thickness=1` writes one course and leaves the course above it air. Returns the slab it
wrote, the bottom `thickness` courses, which is what the next thing stands on.

#### `frame`

```
frame(b, region: Region, materials: Materials, *, thickness: int = 1, role: Role = Role.PRIMARY) -> Region
```

The twelve edges of the region and nothing else: a skeleton with the panels left open.

Writes a cell only where it is near the region on two of its three **axes**, within
`thickness` of a face on that axis, so `thickness=1` is exactly `region.edges()` and
`thickness=2` makes each edge two cells square. The middles of the six faces and the interior
are left alone. A thickness at or past the half-span fills solid. Returns the region.

Axes and not faces, which is the whole difference on a flat region: every cell of a
one-course region is near on y, so it needs only one of x or z as well, and what you get is
the perimeter ring `walls` draws and not a solid slab.

#### `hollow_box`

```
hollow_box(b, region: Region, materials: Materials, *, thickness: int = 1,
           role: Role = Role.PRIMARY) -> Region
```

Fills all six faces of the region and leaves the inside alone: a sealed shell.

Thickness is how far in from each face the shell reaches, so `thickness=2` writes every cell
within two of any face and never touches `region.inset(2)`. A thickness at or past the
half-span fills solid. Returns the region.

#### `pillar`

```
pillar(b, region: Region, materials: Materials, *, role: Role = Role.PRIMARY) -> Region
```

One upright member, filled solid: the region read as a standing post.

Refuses a region shorter than it is wide or long, because that is a box lying down, and the
refusal catches a swapped argument on the author's line. A square post of any footprint is
ordinary. Returns the region.

#### `walls`

```
walls(b, region: Region, materials: Materials, *, thickness: int = 1, role: Role = Role.PRIMARY) -> Region
```

The four upright sides of the region at full height, leaving the interior air.

Writes every cell within `thickness` of the north, south, east or west face, at every course
from the region's lowest y to its highest, and leaves `region.inset(thickness, y=0)` alone.
It writes no deck and no lid: those are `floor` and `ceiling`. A thickness at or past the
half-span fills solid. Returns the region.

On a region one course tall this draws that course's perimeter ring, which is how a drip
course or a coping is laid.

### Openings

What goes through a wall, and which of its states the primitive owns.

#### `door`

```
door(b, at: tuple[int, int, int], facing: Direction, material: Materials = "oak_door", *,
     opened: bool = False) -> Region
```

A two-block door with its lower half at `at`, both halves drawn once and matched.

`at` is the `(x, y, z)` of the lower half, a cell rather than a region because a door is a
position in a wall rather than a volume an author lays out; the cell above it is written too,
and the two cells come back as the returned region, so a door still chains. `facing` is one
of the four horizontal directions and is the way the door opens toward, so a door in a south
wall that opens into the garden faces south. `opened` writes the door standing open, which is
a look rather than a state the game will change.

One draw serves both halves, because two different blocks stacked would be half a door and is
refused when the build is finalized. The hinge is left unwritten: which side a door hinges on
depends on its neighbours, and that is computed for you.

#### `doorway`

```
doorway(b, region: Region, materials: Materials | None = None, *, jambs: bool = True,
        lintel: bool = True) -> Region
```

Cuts the hole `region` names clean through a wall, and dresses it if given something to.

`region` is the hole and every cell of it is carved to air, so a doorway works on a wall that
is already built. There is no `outward` here, because a doorway has no outside: the wall runs
along whichever horizontal axis the hole is longer on, and a hole one cell across both ways,
which is what a plain door-sized opening is, is read off the blocks standing beside it. A
region thick on both x and z is refused.

With `materials` it is dressed: a jamb one cell each side of the hole at every course of it
and a lintel one course over the hole and both jambs, both from `primary`. `jambs=False` and
`lintel=False` switch each off. Orientation is written where the block carries it, so a log
jamb stands upright and a log lintel lays its grain along the opening.

**It never lays a sill**, which is the whole point of it: a slab standing in the floor is
right under a window and at a front door and wrong in the middle of a room. Reach for
`framed_opening` when the opening wants glazing, shutters or a threshold step.

Returns the hole when it is only a hole, and the box out to the jambs and up to the lintel
when it is dressed: everything the call may have written either way.

#### `window`

```
window(b, region: Region, glazing: Materials = "glass_pane") -> Region
```

Glazes every cell of `region`, one draw per cell, and hands the region back.

`glazing` is what the opening is filled with, a block or a material set like any other, and
it defaults to `glass_pane`. A pane, a glass block, iron bars, a trapdoor or a stair all work;
a family with a `facing=` of its own is written with that state in the block string, because
a window sets no orientation.

Thin on purpose. Its job is to be the named opening, so a window reads as a window wherever
the build is counted, and so that `window_grid` has something to compose.

#### `window_grid`

```
window_grid(b, region: Region, glazing: Materials = "glass_pane", *, width: int = 1,
            height: int = 2, gap: int = 2, margin: int = 1) -> tuple[Region, ...]
```

Spaces openings across and up a wall face, and returns them in the order written.

`region` is the face to glaze and is one cell thick on x or z, because a window grid sits in
a wall; `SHELL.face(Direction.WEST)` is the usual way to get one. `glazing` is what each
opening is filled with, as `window` takes it. Each opening is `width` cells across and
`height` cells up, neighbours are `gap` cells of wall apart, and at least `margin` cells of
wall are kept at every edge of the face. All four are block counts. Whatever is left over is
split between the two ends, the odd cell going to the far one, so the openings read as
centred.

A face that cannot hold one opening is refused rather than left blank: a grid that silently
places nothing is a blank wall nobody notices until the render.

### Roofs

The four roof families, one course loop, and every corner left to the finalizer.

#### `flat_roof`

```
flat_roof(b, region: Region, materials: Materials, *, overhang: int = 1) -> Region
```

One course of the `primary` role over the whole footprint, one cell above the wall top.

`overhang` is how many cells the slab hangs outside the walls on every side, 0 for a roof
flush with them.

There is no `pitch` here: a flat roof has one course and no rise, so the parameter would have
exactly one legal value. A roof with a pitch is one of the other three. A parapet or a fascia
is a technique, not a parameter here.

`RoofPlan.flat` takes the same arguments and answers where the one course lands without
building anything.

#### `gable_roof`

```
gable_roof(b, region: Region, materials: Materials, *, pitch: int = 1, overhang: int = 1,
           ridge: Ridge | None = None, ends: Materials | None = None) -> Region
```

Two slopes falling from one ridge line, over the walls `region` names.

`pitch` is whole blocks of rise per block of run: 1 is 45 degrees, 2 is twice as steep, and
below 1 is refused because a roof rises. `overhang` is how many cells the eave hangs outside
the walls on every side, 0 for none. The eave lands one cell above the wall top, so an author
passes the walls and the roof hangs free.

`ridge` left out means the ridge runs along the longer wall, which is what a builder does;
the span is then the short one. A span with an odd number of cells gets a ridge line from the
`trim` role, an even one has its two top courses meet. Declare `trim` as a full block or a
slab: a ridge drawn from a stair set is written with no facing.

`ends` fills the two triangular end walls under the skin, flush with the wall below and in
whatever it names. It is a parameter rather than a default because a real gable end is built
from the wall's material, not the roof's, so filling it with the roof block would make every
bare-string gable read wrong.

`RoofPlan.gable` takes the same arguments and answers where the eave, the ridge and the skin
land without building anything, so a dormer or a chimney can be placed against the numbers.

#### `hip_roof`

```
hip_roof(b, region: Region, materials: Materials, *, pitch: int = 1, overhang: int = 1) -> Region
```

Four slopes falling from a ridge, over the walls `region` names.

`pitch` is whole blocks of rise per block of run, 1 being 45 degrees, and `overhang` is how
many cells the eave hangs outside the walls on every side. Both read as they do on a gable.

Each course is the perimeter ring of the footprint stepped in one cell on both horizontal
axes, so the roof closes itself on all four sides and there is no end wall to fill. The last
ring leaves either a line, which is capped from the `trim` role, or two rows meeting. The
corners are two facings meeting, and the shape each pair makes is computed for you.

`RoofPlan.hip` takes the same arguments and answers where the eave, the peak and the skin
land without building anything.

#### `shed_roof`

```
shed_roof(b, region: Region, materials: Materials, *, fall: Direction = Direction.SOUTH,
          pitch: int = 1, overhang: int = 1, ends: Materials | None = None) -> Region
```

One slope falling the way `fall` points, over the walls `region` names.

`fall` is the horizontal direction the roof runs downhill toward, so the low eave is on that
side and the high edge on the other. `pitch` and `overhang` read as they do on a gable.

Every course is the full run across the slope, so the roof rises a whole span from eave to
high edge. At a pitch of one that is 45 degrees, which is steep for a shed; a shallower fall
needs a second parameter and a second geometry and is not in this vocabulary yet.

`ends` fills the two side walls under the slope, as a gable's does.

`RoofPlan.shed` takes the same arguments and answers where the eave, the high edge and the
skin land without building anything.

### Interior

The inside of a building: partitions, flights, climbs, and blocks that refuse to float.

#### `interior_wall`

```
interior_wall(b, region: Region, material: Materials, *, role: Role = Role.PRIMARY) -> Region
```

A partition across a room: the region filled solid, one block drawn per cell.

A partition is longer than it is thick. A region as thick as it is long is a block, not a
wall, and is refused, which is the one thing that makes this more than a filled box. Use it
to divide a floor into rooms; the outside of a building is `walls`.

#### `ladder`

```
ladder(b, region: Region, *, facing: Direction, block: str | BlockState = "ladder") -> Region
```

A climb up a one-cell column, every rung against a wall that holds it.

The region is one cell on x and on z and as tall as the climb. `facing` is the way the ladder
faces, so the wall it hangs on is the cell behind it, opposite the way it points. `block` is
what the rungs are made of and defaults to `ladder`; a vine or another climbable block goes
here, and it is one block rather than a material set, as `place` takes one.

The first rung with nothing behind it is refused naming that cell, because a ladder with a
gap in it is a climb that stops.

#### `light`

```
light(b, at: tuple[int, int, int], block: str | BlockState = "lantern", *,
      facing: Direction | None = None) -> Region
```

A light-emitting block on a support that holds it.

`at` is the `(x, y, z)` to put it in and `facing` says which wall a wall-mounted lamp is on,
both as `place` takes them. `block` must be one of the names the block vocabulary lists under
`light` in either tier, and defaults to `lantern`; anything else is refused with the listed
names, because an unlit room is a lint finding and a barrel is not a lamp.

A plain `lantern` stands on the floor and `lantern[hanging=true]` hangs from the ceiling, so
the support it needs follows from how you wrote it. Everything `place` does about supports,
this does too.

#### `place`

```
place(b, at: tuple[int, int, int], block: str | BlockState, *, facing: Direction | None = None) -> Region
```

One decor block on a support that holds it, and the way to furnish a room.

`at` is the `(x, y, z)` to put it in, first for the same reason a region comes first
everywhere else: where, then what. `block` is one block, a name or a name with properties,
and never a material set: one cell, one block, no draw, so adding a chair to a room does not
reshuffle every later random choice in the build. `facing` is written into the block's own
`facing=` property and wins over one already in the string; it is what a wall torch, a sign
or a ladder needs to say which wall it is on.

A block with nothing to hold it is refused, naming the cell, the block and the cell that would
have held it, because a furnished room the game quietly strips is worse than a refusal. A
block that needs nothing goes down anywhere. A lantern stands on a fence post, a wall or a
fence gate and hangs under a post or a wall, never under a gate or on a dirt path, which the
game strips. `support_of` is the weaker half of this question asked ahead of time: it says
what kind of support a block needs, never whether the cell you chose offers it.

Returns the single cell as a region, so a placement chains like anything else.

#### `stair_run`

```
stair_run(b, region: Region, material: Materials, *, facing: Direction,
          stringer: Materials | None = None) -> Region
```

A flight between two storeys: one tread per riser, the top tread in the upper floor course.

The region is the flight itself and never the shaft around it: its height is the number of
treads, and its run along `facing` has to equal that height, because a flight climbs one
block per block travelled. Set its top course to the upper floor's y, so the last tread
replaces a floor block and that is where a climber steps off. A run that does not match the
rise is refused with both numbers and the region size that does work, which is the mistake
worth being unable to make: a flight one tread short leaves a climber facing a full block.

`material` is built from stairs and anything else is refused, because a run of full blocks is
a wall with nothing to climb. `facing` is the direction of travel going up, one of the four
horizontal directions, and is written into every tread.

`stringer` is what fills the mass under each tread. Left out, the set's secondary role fills
it when the set declares one, and nothing fills it otherwise: a flight whose treads are
stairs must not pack its own underside with more stairs, so an open flight is the right
answer rather than a wrong one. The primitive cuts no floor opening and carves no headroom;
a stairwell is a hole in a floor and the floor's business.

### Post-hoc

Changing what a finished shell is made of, without moving a block of it.

#### `replace`

```
replace(b, region: Region, find: Find, into: Materials, *, role: Role = Role.PRIMARY) -> Region
```

Swap what placed cells are made of, never what shape they are.

`find` is what to look for and `into` is what to draw the replacement from, a block string, a
`BlockState` or a material set like anything else. A `find` with properties matches only the
cells carrying them, so
`replace(b, roof, "oak_stairs[half=bottom]", "stone_brick_stairs")` leaves the top course
alone, and several patterns may be given as a sequence.

The old state's properties carry over wherever the new block accepts them and the new block
does not already name them, so a roof keeps its facings. Air is never matched and never
written: absence is not a material. A swap that would change a cell's shape rather than its
material is refused, so cobblestone becomes stone bricks and never a torch.

#### `scatter`

```
scatter(b, region: Region, material: Materials, *, chance: float, find: Find | None = None,
        role: Role = Role.PRIMARY) -> Region
```

Freckle a finished surface: each matching placed cell, with `chance`, becomes a draw from
`material`. Geometry is untouched, the same way `replace` leaves it untouched.

`chance` is the share of matching cells to freckle, above 0 and up to 1, so 0.15 speckles
about one cell in seven and 1 rewrites every one of them. `find` narrows what counts as a
candidate, as it does on `replace`; left out, every placed cell in the region is one.

Exactly one value is drawn from the build's generator for every candidate whatever the roll
says, so the same seed freckles the same cells however the material set is written.

**A substitution that would change a cell's shape is refused**, as on `replace`, and it is a
refusal you will hit: weathering is where you reach for a mossy lump in a stair cell. A stair
cannot become a full block, and `dirt_path` cannot become `gravel`, because a dirt path is a
full block that does not fill its cell, which the block list cannot tell you. Mix a worn
surface at build time in a weighted set, and freckle only what keeps its shape.

## Techniques

A technique is a named move a builder makes, one step above a
primitive: it takes a region and dresses it. Same shape as a primitive, `b` first, and its cells
are attributed the same way.

### Dressed openings

Dressed openings: a hole in a wall with the lintel, jambs, sill and shutters that make it read as a window or a door, and a row of them spaced along a face with bays kept clear for a door.

#### `framed_opening`

```
framed_opening(b, region: Region, materials: Materials, *, outward: Direction,
               glazing: Materials | None = "glass_pane", shutters: Materials | None = None,
               sill: bool = True) -> Region
```

Glazing, lintel, jambs, sill and shutters in one call over the hole `region` names.

`region` is the hole and `outward` is the way it looks out of the wall, one of the four
horizontal directions; the region is one cell thick on that axis. The frame reaches one cell
around the hole and one cell outward: two jambs and a lintel from `primary`, a sill standing
one cell proud from `secondary`. `glazing` fills the hole as `window` takes it;
`glazing=None` dresses a hole that is already something, such as a door. `shutters` stands
one open leaf each side of the hole, at every course of it; a trapdoor is the usual leaf.

The sill is right under a window and at a front door, where it makes a threshold step, and
wrong in the middle of a room, where it stands a slab up in the floor. `sill=False` lays
none, and `doorway` cuts an interior opening that never had one.

Orientation is written for you where the block carries it: a log lintel gets its grain along
the opening and a log jamb stands upright, a slab sill is `type=top` so it sits flush under
the glazing, and a shutter faces outward and stands open. Those win over the block string.
Returns the box from the sill course to the lintel and one cell outward, which is everything
the call may have written.

#### `window_row`

```
window_row(b, region: Region, materials: Materials, *, outward: Direction,
           reserve: Region | Sequence[Region] | None = None, width: int = 1, gap: int = 2,
           margin: int = 1, glazing: Materials = "glass_pane", shutters: Materials | None = None) -> tuple[Region, ...]
```

One row of framed openings spaced along a face, with bays kept clear for a door.

`region` is the band the openings sit in: as tall as they are, as long as the run they are
spaced across, one cell thick on the axis `outward` names, which is the way the face looks.
`reserve` cuts the band at every bay and centres each stretch on its own, the way a wall with
a door and an outshot in it is laid out; a door's region grown a cell each side is the usual
bay. A stretch too short to hold one opening is refused rather than left blank, so grow a bay
to the wall's end where you want a blank stretch. Each opening is `width` cells across; `gap`
is the wall between two frames and `margin` the wall kept at each end of a stretch, both
counted outside the frames, so a jamb never lands on a corner unless `margin=0` asks for it.
`glazing` and `shutters` go to `framed_opening`, which dresses every opening. Returns the
glazed holes in the order written, west to east or north to south.

### Depth and texture

Depth and texture: relief standing proud of a wall face or cut back into it, toothed corners in a second stone, and a stepped base course standing outside the walls.

#### `plinth`

```
plinth(b, region: Region, materials: Materials, *, courses: int = 1,
       reserve: Region | Sequence[Region] | None = None) -> Region
```

A battered base standing outside the walls `region` names, stepping in as it rises.

`courses` is how many of the walls' bottom courses the plinth stands against: the lowest is a
ring `courses` cells wide outside the footprint, the next one cell narrower, and so on, so
the batter is one cell per course. Each ring is drawn from `primary`. When the set declares a
`trim` role, a drip one cell wide and one course tall is laid on top of the top step against
the wall, from that role; a set with no trim gets no drip, because a fallback to the wall
block would be another course rather than a drip. `reserve` is the bays to keep clear, a
door's region grown a cell each side being the usual one: every ring and the drip stop at the
ground in front of a bay and start again past it, so the threshold is open and nothing has to
be cut back afterwards. Nothing inside the footprint is touched, and `courses` past the
region's height is refused. Returns the box from the base ring's outer corner up to the drip,
or to the top step when there is none.

#### `quoins`

```
quoins(b, region: Region, materials: Materials, *, reach: int = 1,
       reserve: Region | Sequence[Region] | None = None, role: Role = Role.PRIMARY) -> Region
```

Alternating corner blocks up all four uprights of the walls `region` names.

At every course of every corner the corner cell and `reach` cells beside it are written from
`materials`, reaching along one wall on the bottom course, along the other on the next, and
so on up, the same way round at all four corners, so each corner reads as toothed from both
faces it meets. Flush with the wall and nothing outside the region: a quoin articulates the
corner in a second stone, which is the stone building's alternative to a timber corner post,
and it overwrites whatever the corner holds. `reserve` keeps a bay clear: a quoin cell inside
one is not written and the teeth carry on above and below it, which is how a corner is
articulated past an opening that reaches it. A region too narrow for the two quoins on one
wall to stay apart is refused. Returns the region.

#### `wall_relief`

```
wall_relief(b, region: Region, materials: Materials, *, outward: Direction,
            reserve: Region | Sequence[Region] | None = None, outset: int = 1, inset: int = 0,
            pitch: int = 4, width: int = 1, margin: int = 1, role: Role = Role.PRIMARY) -> Region
```

Bands standing proud of a wall face, panels cut back between them, along the whole run.

`region` is the face, one cell thick on the axis `outward` names, which is the way it looks;
`SHELL.face(Direction.SOUTH)` is the usual way to get one. Bands are `width` cells wide,
one every `pitch` cells from the start of one to the start of the next, centred on the run
with at least `margin` cells of wall kept at each end, so with the default margin no band
lands on a corner. They run the full height of the face; a horizontal string course is a
`beam`. `outset` is how many cells a band stands proud of the face, `inset` how many cells
the panels between bands are cut back into it, and both zero is refused because it would be
no relief at all.

A recessed panel keeps the wall closed: the cells from the face inward become air and the
wall is written again `inset` cells in, so a one-block wall stays a wall and the room behind
gives up that cell. `reserve` keeps a bay clear, because a band or a panel overwrites what is
in its way: the run is cut at every bay, nothing is written inside one at any course, and a
stretch too short for one band is refused. Returns the face grown `outset` outward and
`inset` inward, the box it may have written.

### Roof additions

Roof additions: the outshot, the trim, the stack and the dormer that turn a bare skin into a roof somebody built. Build the roof first; every technique here reads it out of the grid and adds to it, and a chimney or a dormer punches through whatever is there.

#### `chimney`

```
chimney(b, region: Region, materials: Materials, *, batter: int = 2,
        firebox: Direction | None = None, hearth: int | None = None,
        fire: str | BlockState | None = "campfire", flue: bool = True) -> Region
```

A stack from its battered base to its pot, with a flue up the middle and a firebox at
the bottom, built after the roof so it punches through.

`region` is the stack: its footprint on the ground, from its base course to its pot course.
Run it three courses over the ridge or more, so the drip two under the top clears it.
`batter` is how many courses the base steps out, a cell per course as a plinth does. Base
and shaft from `primary`, firebox lining from `secondary`, the drip ring from `trim`, the
pot from `accent`, so a bare block is a whole stone chimney.

A stack three or more across on both axes gets a flue up the middle, open at the pot. The
firebox cavity belongs to the room it opens into, so the build lint reports that room open
to the sky. `flue=False` builds the shaft solid instead.

`firebox` is the way the fire opens into the room: stand the stack straddling the wall and
the fire opens through it, and the base grows on the three other sides only so it never
steps into the room. `hearth` is the course you stand on, given with `firebox` and refused
without it: the cavity is two courses from there, two cells deep and the face's run less a
jamb each side, on a hearthstone with a lined back, with `fire` (`None` for none) lit on its
inner cell. Returns the base's box up to the pot.

#### `dormer`

```
dormer(b, region: Region, materials: Materials, *, outward: Direction, walls: Materials,
       glazing: Materials | None = "glass_pane", overhang: int = 1) -> Region
```

A gabled dormer on a roof slope: front face, cheeks, light and its own little roof, with
the main roof cut away behind the face and the valley left to the finalizer.

`region` is the dormer's front face, one cell thick on the axis `outward` names, which is
the way it looks down the slope, as wide as the dormer and as tall as the wall the window
sits in. It must start exactly one course above the main skin at that plane; a face that
does not is refused naming the course it should start at. `walls` is what the face and the
cheeks are built of, `glazing` fills the face inset one column each side over all its
courses (`None` for a blind face), and `overhang` is how far the dormer's roof reaches past
its face.

The dormer's roof is a gable at 45 degrees whose ridge runs back into the slope, from
`primary` with a `trim` ridge line on an odd width, written only where it stands above the
main skin; where the two meet at equal height the main stair is kept and the valley is
shaped for you. The main skin behind the face, between the cheeks and under the dormer's
roof, is cut to air: that is the hole a dormer is. Built for a 45 degree main roof. A width
under three is refused. Returns the box from the overhang to the deepest cell written.

#### `lean_to`

```
lean_to(b, region: Region, materials: Materials, *, outward: Direction, depth: int = 3,
        overhang: int = 1, posts: Materials | None = None, plate: bool = True,
        ends: Materials | None = None) -> Region
```

An outshot leaning on a wall: a half-pitch roof falling away from it, under the main eave.

`region` is the face of the wall the outshot leans on, one cell thick on the axis `outward`
names, which is the way the roof falls; `SHELL.face(Direction.SOUTH)` is the usual way to
get one. The skin's top course is the wall's head, so it always sits under a roof whose eave
is one above that. `depth` is how many cells the outshot reaches from the wall and
`overhang` how many the roof hangs past that.

Each course is two cells deep along the fall: a stair from `primary` on the uphill cell,
pointing at the wall, then a bottom slab from `secondary` on the downhill cell, so the roof
drops half a block per cell. Anything but stairs on `primary` or a slab on `secondary` is
refused naming it, as is a fall that would reach the ground.

`posts` stands a post at each end of the outer edge and lays a plate between them at head
height. The wall, the skin, that plate and anything at the foot can close a one-high pocket,
which the build derives as a storey and reports sealed, unlit and unreachable at once;
`plate=False` stands the posts alone. `ends` closes the two sides under the skin from the
wall to the outer edge. Either left out is left open. Returns the box from the ground at the
wall to the outer edge of the skin.

#### `roof_trim`

```
roof_trim(b, region: Region, materials: Materials, *, verge: bool = True, fascia: bool = True,
          ridge: bool = True) -> Region
```

Barge boards, fascia and a ridge line over a roof already built, read off the grid.

`region` is what the roof primitive returned. The trim reads the roof's four edges from it:
an edge whose columns all top out at the lowest course is an eave, an edge whose heights
climb is a verge, and an edge that is neither, a shed's high side, is left alone. A gable
has two of each, a hip four eaves, a flat roof four eaves and no ridge.

`verge` re-lays every stair along a verge from `primary`, keeping its facing and half, which
is the barge board. `fascia` hangs a top slab from `secondary` under every eave cell that has
air beneath it, so a roof with no overhang gets no fascia because the wall is there. `ridge`
dresses the highest course from `trim`: a ridge line or a hip's peak is re-laid in it, and
where two courses meet at the top, an even span or a shed's high edge, it is laid one course
above them as a cap. Each flag switches its part off; all three off is refused. Returns the
region grown one course down and one up.

### Weathering

Weathering: moss, lichen and wear grown over a finished surface in patches, the way it grows on a real building, rather than freckled one cell at a time.

#### `weather`

```
weather(b, region: Region, material: Materials, *, chance: float, cluster: int = 1,
        find: Find | None = None, reshape: bool = False, role: Role = Role.PRIMARY) -> Region
```

Age a finished surface in patches: a share of its cells becomes a draw from `material`,
clumped together rather than freckled.

`chance` is the share of candidate cells to weather, above 0 and up to 1, and here it is
exact: 0.3 weathers three cells in ten, rounded, and 1 every one. `find` narrows what counts
as a candidate, as it does on `scatter`; left out, every placed cell in the region is one.
`cluster` is how far the clumping reaches, in cells on every axis: each cell's roll is
averaged with the rolls within `cluster` of it, so the weathered cells come out as patches of
that size, and `cluster=0` freckles cell by cell as `scatter` does.

A weathered stair keeps its facing and its half. `reshape=True` lets a full block stand where
a stair or a slab was, the mossy lump `scatter` refuses, and it is the right call for a roof;
left `False`, a shape change is refused exactly as `scatter` refuses it. Build the surface
first and weather it last, because a later call overwrites the patches.

Draws one value from the build's generator per candidate and one more per weathered cell, so
the same seed ages the same cells whatever the material set holds. Returns the region.

### Interior fittings

Interior fittings: the flight that cuts its own well and rails it, the fireplace on the room side of a stack, a cluster of furniture laid against a wall, and lamps spaced through a room on supports that hold them.

#### `furnish`

```
furnish(b, region: Region, materials: Materials, *, cluster: Cluster, facing: Direction) -> Region
```

One cluster of furniture over a footprint, its back against a wall, facing into the room.

`region` is the footprint the cluster stands on, its bottom course the course you stand on;
`facing` is the way the cluster faces into the room, so the edge of the region behind it is
against the wall, and the pieces are laid from that edge into the room and from the low end
of the run up. Move the region to move the cluster. `cluster` picks the layout and what each
role is:

`Cluster.BED`: `primary` is a bed, head at the wall; `secondary` a stand beside the head;
`trim` a rug at the foot. Two deep, two across for the stand, three deep for the rug.
`Cluster.TABLE`: `primary` the top, a slab sat `type=bottom` on the second course;
`secondary` a leg at each end; `trim` a bench each side, a stair facing the table. Two
across and two tall, three deep for the benches.
`Cluster.COUNTER`: `primary` a run along the wall, one draw per cell so a weighted list
mixes barrels and work blocks, each facing into the room; `secondary` a shelf over it at
the region's top course, a slab sat `type=top`, needing two courses.

Every piece is a `place`, so every support is checked and nothing is raw. A footprint too
small for the cluster or for a declared role is refused naming the size that works; a bed
whose `primary` is not a bed is refused. Returns the region.

#### `hearth`

```
hearth(b, region: Region, materials: Materials, *, outward: Direction,
       fire: str | BlockState | None = "campfire", depth: int = 2) -> Region
```

The fireplace on the room side of a stack: firebox, lining, hearthstone, jambs,
bressummer, mantel and fire.

`region` is the stack's room-side face at the firebox courses, jambs included, one cell thick
on the axis `outward` names, which is the way the fire opens into the room. That is the same
face a chimney's firebox opens through, so hand both calls the same shape: over a chimney
this finds the cavity already open and dresses it, and in a solid stack it makes the whole
fireplace. The cavity is the run less a jamb each side, `depth` cells back from the face;
the row behind it is the back and must be placed already, because a firebox with nothing
behind it is a hole to the outside.

`primary` is the surround, a jamb each side and a bressummer over the run, a log standing
upright and lying along. `secondary` lines the back and lays the hearthstone under the
cavity and one cell into the room, and wins over the chimney's lining where the two differ.
`trim`, when declared, is a mantel shelf one cell into the room at the bressummer's course,
a slab sat `type=top`. `fire` is lit on the cavity's inner cell at the run's centre through
`light`, `None` for none. A run under three or a face under two courses is refused. Returns
the box from the back row and the hearthstone to the mantel's course.

#### `light_rhythm`

```
light_rhythm(b, region: Region, block: str | BlockState = "lantern[hanging=true]", *,
             pitch: int = 4, margin: int = 1) -> tuple[Region, ...]
```

Lamps spaced through a room on supports that hold them, which is what lights it.

`block` is one lamp, as `light` takes it, and it decides the mount: a hanging lantern hangs
from the region's top course, a standing lantern or a torch stands on its bottom course, and
a wall torch sits on the region's perimeter at its top course facing into the room, so hand
it the room's interior. Positions are spaced `pitch` cells apart across the footprint, or
along each wall, centred, with `margin` cells kept clear at each end and the corners left to
neither wall.

A position whose support does not hold, a lantern under a hole in the ceiling, is skipped,
and the rest are lit; a call that lit nothing is refused naming the block and the region. A
block that needs no support, or one that lies on anything, is refused, because a rhythm
hangs lamps from something. A lit room is what clears the unlit-room finding. Returns one
single-cell region per lamp, in the order written.

#### `stairwell`

```
stairwell(b, region: Region, materials: Materials, *, facing: Direction,
          railing: Materials | None = None, headroom: int = 2, stringer: Materials | None = None) -> Region
```

A flight that cuts its own opening in the floor above and rails the edge of it.

`region` is the flight exactly as `stair_run` takes it, and its top course is the upper
floor: the top tread lands in that course and a climber steps off it one cell further along
`facing`, the direction of travel going up. `materials` and `stringer` go to `stair_run`
unchanged. The well is the floor over the treads within `headroom` courses of the top, the
cells a climber's head would hit, and nothing more, so a long flight under a deck opens the
smallest hole that clears a head. `railing` is a fence or a wall stood on the floor around
the well and the top tread, one post per cell, drawn per post, with the landing cell left
open; `None` rails nothing. A post stands only where the floor is placed and the cell over
it is air, so a wall that runs on past the floor gets no post on its top.

A flight with no floor over it is refused naming the course, because a stairwell is a hole
in a floor; a flight of one tread is refused as a step. Lint reads the result as a
stairwell, so the storey above counts as reached. Returns the region grown one cell on both
horizontal axes and one course up, which is the box the rail may have written.

### Ground

Ground: the something a building stands on, laid tight, because it competes with the building for pixels.

#### `apron`

```
apron(b, region: Region, materials: Materials, *, margin: int = 2, depth: int = 1,
      path: Direction | None = None, path_width: int = 3,
      reserve: Region | Sequence[Region] | None = None) -> Region
```

Turf, subsoil and a worn path around a building, in one call and kept tight.

`region` is the footprint the building stands on, with its bottom course at grade, the turf
course; the walls' region is the usual thing to hand it. The turf is a ring `margin` cells
wide outside the footprint at that course, from `primary`, and never enters the footprint,
which is the building's own floor. The subsoil is `depth` courses under the turf and under
the footprint, from `secondary`, so the building stands on ground and nothing floats.
`path` names the face the path leaves from, one of the four walls, and the path runs from
that face to the apron's edge, `path_width` cells wide centred on the face, from `trim` on
the turf course. Declare a `trim`, or the path is drawn in the turf block and invisible.
`reserve` keeps the turf and the path off the ground in front of a bay, for a threshold
stone or a floor of your own; the subsoil is laid under it regardless, so nothing floats. A
path with no margin to cross or wider than its face is refused. Returns the box from the
subsoil's bottom to the turf course over the whole apron.

Two cells is the default because pixels are the budget: a picture is drawn at one scale over
everything placed, terrain included, so ground past what reads as ground costs detail in
every view.
