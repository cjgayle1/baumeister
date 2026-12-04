---
type: plan
title: Orientation in the text channel
date: 2026-09-20
status: approved
work-order: docs/work/p2.md, step 9 (the gate's instrument, between the fixtures landing and the hunt)
phase: P2
upstream:
  - docs/work/p2.md (step 9, the Ledger lines of 2026-09-19)
  - docs/decisions/2026-09-18-p2-renderer.md (D4, D5, D8, D12, D13, D16)
  - the operator's launch note for p2-query-facing
  - docs/plans/2026-09-18-p2-s03-slicing.md (the projections)
  - docs/plans/2026-09-18-p2-s07-query.md (the three answers)
  - docs/plans/2026-09-19-p2-s09-gate.md (the gate fixtures)
tags: [plan, query, views, projection, gate]
---

# Plan: Orientation in the text channel

The P2 gate is a blind defect hunt, and one of its five planted defects is a stair facing the
wrong way. Today that defect is invisible in words: `query plan` gives one letter per block
name, so `spruce_stairs[facing=north]` and `spruce_stairs[facing=south]` are the same letter
with nothing to tell them apart, and `query stats` counts by name for the same reason. Every
other planted defect changes a count or a letter somewhere; this one changes neither, and in the
pictures it moves a few dozen pixels in two of the eight views.

After this plan the text channel can express which way a block points. `query plan` gives one
letter per distinct **shown state** (the block name plus the properties that say which way it
points), so one stair facing differently from the ones beside it is a different letter in a
different cell and the reader can say which cell. `query stats` gains an `oriented` section that
names, for every block whose orientation is not uniform across the build, each way it points and
how many cells point that way, so a reader who has not opened a plan still learns that one
spruce stair in three faces the other way. Nothing about non-directional blocks changes: a
drawing that holds none is byte for byte what it is today.

**Sources**:

- `docs/decisions/2026-09-18-p2-renderer.md`: **binding**, and it wins on any disagreement with
  another document except the launch note. D4 (the gate is a defect hunt, and a missed defect
  names the missing view), D5 (P2 owns `query plan`, `query stats`, `query block`), D8 (view
  names and build-space coordinates), D12 (the `views.json` schema and the material histogram),
  D13 (flat projections and `query` are proved by exact text goldens), D16 (`query` reads
  `final.schem`).
- **The operator's launch note** for this run: it amends D12's framing and settles the shape of
  the fix. Every amendment is recorded under Deviations.
- `docs/work/p2.md`: step 9 is landed as fixtures with the hunt pending, and the 2026-09-19
  Ledger line fixes what the fixtures are. This run fixes the instrument, never the exam.
- `docs/12-rendering.md`: the reader-facing account of the two halves. Its `query plan`
  paragraph describes today's legend and has to be rewritten.
- `docs/glossary.md`: **Query** is a noun there. This plan adds **Shown state** beside it.

## Current state

Everything below was read or measured on this checkout today, on drop 26.2, at `ad57243`. The
fast lane is green; `tests/test_views_projection.py`, `tests/test_views_stats.py`,
`tests/test_query_answers.py`, `tests/test_cli_query.py` and `tests/test_views_diagram.py` are
78 passing tests in half a second.

### The text channel drops properties in three places

- `views/projection.py:200` (`_characters`) assigns one letter per **material**, in ascending
  name order, and `Projection.cells` (`projection.py:57`) holds `str` block names, never states.
  The state is thrown away in `plan()` (`projection.py:127`) and `elevation()`
  (`projection.py:184`), both of which call `.name` on what `grid.get_block` handed them.
- `Projection.counts()` (`projection.py:69`) tallies by the same names, and `as_text()`
  (`projection.py:79`) prints one legend row per name.
- `views/stats.py:26` (`materials`) counts by `state.name`, deliberately: its own test says so
  (`tests/test_views_stats.py:3`, "the hut places them facing four ways, and all 32 of them are
  one line in the answer"). `query stats` prints that histogram (`query/answers.py:88`).

`query block x y z` already prints the complete state (`query/answers.py:113`), so the
information exists in the run; nothing surfaces it unless the reader already suspects a cell.

The hole in one command, run on this checkout today. The course that holds the defective step,
drawn for both gate twins, gives the same legend row for a stair facing south and a stair facing
north:

```
gate_p2          ['j  minecraft:spruce_stairs             1']
gate_p2_defects  ['j  minecraft:spruce_stairs             1']
```

The Phase 1 criteria run the same command and expect those two lines to differ.

### The gate's stair is worse than a row with one odd member

Measured on both twins at seed 1:

- `fixtures/gate_p2_house.py:202` builds the flight as three steps that **climb**: `(7,1,1)`,
  `(7,2,2)`, `(7,3,3)`. The planted defect reverses the middle one, at y 2.
- `detect_levels` finds two levels on both twins, with plan y **1** and **5**.

So the defective step sits on no detected level's plan. Even with one letter per shown state,
`query plan --level 1` and `--level 2` still will not show it, because neither course crosses
y 2, and a plan is one course. Three consequences, all of which shape this plan:

1. Per-cell letters fix the in-plane case (a porch rail, a row of stairs along one course, a
   run of trapdoors): the odd one out becomes a different letter in a nameable cell.
2. The **build-level tally is the tell for this defect**, not a nice-to-have. On the defect twin
   it reads `spruce_stairs[facing=south] 2`, `spruce_stairs[facing=north] 1`; on the clean twin
   spruce stairs have one state and do not appear at all.
3. The locator, once the tally has raised the flag, is `query plan --view plan_y02` (or
   `query block 7 2 2`), both of which exist today and both of which name the cell.

### What the tally would say about the clean twin

Measured, under the rule this plan adopts, on the clean twin: four of 31 materials carry more
than one orientation. `dark_oak_stairs` 119 north and 118 south (the two slopes of the gable
roof), `barrel` 5 north and 4 up, `oak_door` 4 east, 2 north, 2 west, `oak_stairs` 1 east, 1
south, 1 west. None of those reads as a defect: a gable has two slopes and furniture faces the
room. D4 says nothing in the clean twin may read as a defect, and this is the risk the owner
rules on at the gate (R1 below).

### The legend has room

Measured across every fixture, under the rule below, the worst horizontal course is: hut 5
shown states, `gate_p1` 13, `gate_p2` 24. `fixtures/coverage.py`, which is one of every block in
the vocabulary, is 238 names and 238 shown states, because it places one of each. The alphabet
`views/projection.py:29` holds 62 letters, so no real build comes near the ceiling and the
coverage sheet overflows exactly as it already does today.

### The property signature discriminates, and a name would not

`registry/families.py:9` states the doctrine: match on the values a property accepts, never on
the property name alone. Measured over the 238 names in `data/palettes/tiers.toml` that the
registry knows:

| property | values | blocks | shown |
|---|---|---|---|
| `facing` | north/south/east/west | 67 | yes |
| `facing` | + up/down | 1 (barrel) | yes |
| `axis` | x/y/z | 17 (logs, chains) | yes |
| `face` | floor/wall/ceiling | 5 (buttons, grindstone) | yes |
| `half` | bottom/top | 21 (stairs, trapdoors) | yes |
| `half` | lower/upper | 7 (doors, tall flowers) | no |
| `type` | bottom/double/top | 18 (slabs) | yes |
| `type` | single/left/right | 1 (chest) | no |
| `rotation` | 0 to 15 | 12 (banners, signs) | no |
| `shape` | straight, inner/outer left/right | 16 (stairs) | no |
| `hinge` | left/right | 4 (doors) | no |
| `open` | true/false | 12 | no |

The two value sets that matter are disjoint: no block carries `half` with both spellings, and no
block carries `type` with both. So the value on the state itself decides, and the registry never
has to be asked.

### Nothing else reads a projection

`diagram_png` (`views/diagram.py:132`) is the only other reader of `Projection`, and it has no
production caller: `build` writes no flat PNG into an iteration and `render` refuses a flat name
(`render/runner.py:284`, `docs/12-rendering.md:262`). `views.json` takes its histogram from
`views/stats.py:26` and not from a projection.

## End state

- `query plan` gives one letter per distinct shown state. A row of directional blocks with one
  member facing differently reads as one odd letter in a nameable cell, and the legend spells
  out each orientation as a block state a reader can paste back into a blueprint.
- The legend line says which properties are being shown, so a reader knows what the letters do
  and do not distinguish.
- A drawing whose blocks carry none of the shown properties is **byte for byte what it is
  today**, header line included. `tests/goldens/hut_cut_y04_elev_s.txt` is the proof: it is the
  one committed golden made only of cobblestone, mossy cobblestone and planks, and this work
  does not touch it.
- Past 62 distinct shown states in one drawing the orientation channel collapses back to one
  letter per material for that drawing, and the legend line says it collapsed and why. The
  existing `?` overflow past 62 materials is unchanged behind it.
- `query stats` ends with an `oriented` section: for every block name carrying more than one
  shown state, one row per state with its cell count, in the histogram's own order. A build
  where every directional block points one way prints the section's heading with zeroes and no
  rows.
- `views.json` is unchanged. Its histogram, its `top ten` and the `materials` section of
  `query stats` still count by block name with properties dropped (D12).
- The PNG diagram is unchanged: colour stays one per material.
- `docs/12-rendering.md`, `docs/glossary.md` and the `docs/work/p2.md` Ledger describe the new
  channel, and the Ledger carries the ruling (D19) on which properties are shown, what the
  ceiling is and why `query stats` grew.

## Not doing

- **Touching `fixtures/`.** The fixtures are the exam and this run fixes the instrument. No
  committed test may open the defect twin's plan, name a defect's cell, or assert a defect is
  visible: `tests/test_gate_p2.py:1` rules that a test which finds the defects replaces the
  thing the gate measures. The proofs in this plan are on synthetic grids; the twins appear only
  in one-off commands and manual steps.
- **`renderer/`, `ci.yml`, `paste.yml`, `src/baumeister/render/`.** Out of the operator's scope,
  and nothing here changes what Node is handed.
- **A text elevation or section in `query`.** It is the drawing in which a climbing stair flight
  becomes a row of neighbours, and it would make this gate's defect obvious in one command. It
  is also a new view, not an instrument fix: D12 has ruled no home for a flat name in a run, and
  the grammar work belongs beside that ruling. Recorded as a follow-up.
- **Colour per shown state in the diagram PNG.** The palette holds 54 slots and shares one grey
  past them; splitting by orientation would push a real build into the grey and buy nothing,
  because two facings of one block would be two similar colours nobody can name. Colour is a
  weak channel with no legend beside it. The flat PNG has no production caller anyway.
- **Showing `shape` or `hinge`.** The finalizer owns both
  (`registry/families.py:41`): a blueprint cannot get them wrong, so neither can carry a planted
  defect, and `shape` alone would double the legend wherever stairs turn a corner.
- **Showing `open`, `rotation`, `lit`, `powered`, `waterlogged` or anything else.** They are
  postures and settings, not orientations. `rotation` has 16 values and belongs to the banners
  and signs the renderer cannot texture anyway (D17).
- **Hiding a property that holds its block's default value.** It would shorten the common
  `half=bottom` row, and it would make absence ambiguous: a reader could not tell "not shown"
  from "shown and default" without the registry table open beside them.
- **Regenerating goldens without reading them.** The regenerated text is a deliverable of this
  work, not a side effect. The manual steps say what to look for.

## Approach

One new module owns the whole idea, and both channels read it, so the plan legend and the stats
tally cannot drift:

`src/baumeister/views/orientation.py` answers one question, "which of this state's properties
say which way it points", and hands back the state reduced to those properties as text. It sits
directly on `baumeister.block` and on nothing else, which keeps `views/` free of the registry
and keeps `query`'s promise that an answer is a pure function of a grid out of `final.schem`
(D16). `views/projection.py` uses it for the letters and the legend; `views/stats.py` uses it
for the build-level tally; `query/answers.py` prints what `stats.py` counts. That is the
existing seam between `views/` and `query/`, used as it already is, with no new one.

`Projection.cells` starts holding `BlockState` instead of `str`. The projection is a rectangle
of blocks; holding the name was the lossy step and it is the whole bug. Each rendering then
decides its own key: `as_text` keys by shown state, `diagram_png` keys by material name through
the unchanged `Projection.materials()`. Nothing re-parses anything, and the type says what it
is.

The legend's ceiling follows `views/diagram.py`'s own pattern for palette overflow: a stated
bound, a graceful collapse, and a line in the output saying the collapse happened. One letter
per shown state up to 62, the alphabet's own size, because a cell is one character and a second
character would break every ruler in the drawing. Past it, the whole drawing collapses to one
letter per material rather than collapsing some families and not others, because a partial
collapse would make the same block read two ways in one picture and a `?` row tells the reader
nothing at all.

## Deviations from the decisions doc

- **D12, and the sentence in `docs/12-rendering.md` that `query stats` "prints in text what
  `views.json` records at iteration level".** `query stats` now prints one section `views.json`
  does not carry. The launch note asks for this ruling and the gate needs it: the wrong-facing
  stair changes no count in the material histogram, so a channel that only mirrors the sidecar
  cannot express it. `views.json` itself is untouched, and the `materials` and `top ten` sections
  of `query stats` still print exactly the sidecar's numbers, so D12's schema and its "a person
  asking what a house is made of wants to read 112 oak planks" reasoning both stand. `query stats`
  becomes a superset of the sidecar rather than its twin, and `docs/12-rendering.md` says so.
- **D5 and `docs/12-rendering.md`'s "a legend with a count per material".** It is now a count per
  shown state. From the launch note, which is explicit that one letter per distinct drawn state
  is the shape of the fix.
- **The launch note's "the registry's shape families plus the property signature are the honest
  source for which blocks carry an orientation worth showing".** The rule this plan adopts reads
  the property values on the state itself and never asks the registry. Same answer, measured:
  the two ambiguous property names (`half`, `type`) have disjoint value sets across the whole
  vocabulary, so the instance value discriminates exactly as the allowed set would. The reason
  to prefer it: `views/` and `query/` stay free of the block table, so an answer about a
  `final.schem` holding a block this drop has never heard of degrades to "no orientation shown"
  instead of raising `UnknownBlock`. The shape families are still the reason the rule is right,
  and the Ledger line records the survey that proves the two agree.
- **D13's goldens.** Fifteen of the sixteen projection goldens and both stats goldens are
  regenerated. Expected, and the launch note requires a human to read the regenerated text in
  the diff rather than accept it blindly; the manual steps are written for that.

## Decisions made during planning

This run was launched non-interactively, so the calls the procedure would have put to the owner
were made here. Each is a call the code or the measurements settle, and each is recorded in the
Ledger line that lands in Phase 2.

- **DP1 · Which properties are shown**: `facing`, `axis`, `face`, and `half` and `type` only
  when their value is the top/bottom kind. The measured table under Current state is the
  argument: those are the properties that say which way a block points, the value test keeps a
  door's `half` and a chest's `type` out, and everything else on a block is a posture, a
  setting, or something the finalizer owns.
- **DP2 · The ceiling is 62, the alphabet's own size**, and past it the drawing collapses whole.
  Measured worst case on a real build is 24, so the guard is a safety net rather than a
  behaviour anyone will meet.
- **DP3 · `query stats` gains the tally.** Not optional: it is the only channel in which this
  gate's defect announces itself, because the flight climbs and no level plan crosses the
  defective step.
- **DP4 · The tally lists only block names with more than one shown state.** A family that
  points one way tells the reader nothing and would double the table for nothing.
- **DP5 · The tally is uncapped.** The material histogram above it is uncapped too, and a build
  big enough for a long tally has a longer histogram. The cap belongs where there is a hard
  limit, which is the alphabet in the legend.
- **DP6 · The tally goes last, after the optional `top ten`.** Every existing row keeps its
  position, so the two stats goldens change by addition only and the diff is readable.
- **DP7 · The legend spells a state in block-state syntax**
  (`minecraft:spruce_stairs[facing=north,half=bottom]`), which is what `query block` prints and
  what a blueprint author types. One syntax for a block state everywhere in the product.
- **DP8 · The diagram PNG stays keyed by material.** Reasoned under Not doing.

## Phase 1: One letter per shown state

The drawing first, because it is the channel the launch note names and the one every golden
under `tests/goldens/` records. It lands complete: a reader of `query plan` can tell which cell
holds the odd one out the moment this phase is in.

### Changes

#### The orientation vocabulary

**File**: `src/baumeister/views/orientation.py` (new)
**Change**: One table and one function. The table is the whole judgement call, so it is data and
not branches; `None` means any value of that property qualifies, and a value set means only
those values do. Modelled on `registry/families.py`, which matches on values and never on a
property name alone, and which the module docstring should cite as the reason.

```python
ORIENTING: Final[Mapping[str, frozenset[str] | None]] = MappingProxyType(
    {
        "facing": None,
        "axis": None,
        "face": None,
        "half": frozenset({"bottom", "top"}),
        "type": frozenset({"bottom", "double", "top"}),
    }
)
"""Which properties say which way a block points, and for the two ambiguous names, which values.

A door's half is upper or lower and a chest's type is single, left or right; neither is an
orientation, and across the whole vocabulary the two value sets are disjoint, so the value on the
state decides and the registry is never asked.
"""

ORIENTATION_LABEL: Final = "facing, axis, face, half, type"


def shown_state(state: BlockState) -> str:
    """The block reduced to the properties that say which way it points, as block-state text.

    `minecraft:spruce_stairs[facing=north,half=bottom]` for a stair, `minecraft:oak_planks` for
    anything carrying none of them. The same syntax `query block` prints, so a legend row can be
    pasted back into a blueprint.
    """
```

`BlockState` already namespaces and sorts its properties, so the text is canonical and two
machines produce the same bytes.

#### The projection holds blocks, not names

**File**: `src/baumeister/views/projection.py`
**Change**: `cells` becomes a rectangle of states, and each rendering keys itself.

```python
@dataclass(frozen=True)
class Projection:
    cells: tuple[tuple[BlockState, ...], ...]
    """Rows top to bottom, each row left to right. AIR for an empty cell."""

    def materials(self) -> tuple[str, ...]:
        """Every non-air block name, ascending. What the diagram colours by; unchanged."""

    def states(self) -> tuple[str, ...]:
        """Every distinct non-air shown state, ascending. What the letters key on."""

    def counts(self) -> Mapping[str, int]:
        """How many cells each shown state covers, in `states()` order."""
```

`plan()` and `elevation()` stop calling `.name` on what the grid hands them; `_nearest` returns
a state and compares `state.name != AIR.name` as it does now. Ascending order over the state
text puts every state of one block adjacent in the legend and gives them consecutive letters,
which is what makes the odd one out easy to see once the reader is in the legend.

**File**: `src/baumeister/views/projection.py`
**Change**: the letters and the legend header. The collapse is decided once, before any letter
is assigned, and the header line reports which of the three cases the drawing is in.

```python
LETTER_CEILING: Final = len(ALPHABET)
"""62 distinct shown states in one drawing, because a cell is one character.

Past it the drawing collapses to one letter per material and says so, rather than collapsing
some families and not others: the same block reading two ways in one picture is worse than the
orientation channel being off for that picture, and `?` on the cells that matter says nothing at
all. Measured worst case on a real build is 24 (`gate_p2`), so this is a stated bound and not a
behaviour anyone meets. `views/diagram.py` guards its palette the same way.
"""

LEGEND: Final = "legend"
LEGEND_ORIENTED: Final = f"{LEGEND}{GUTTER_GAP}orientation: {ORIENTATION_LABEL}"
LEGEND_COLLAPSED: Final = (
    f"{LEGEND}{GUTTER_GAP}orientation collapsed: "
    "{states} states, {letters} letters"
)
```

The bare `legend` line survives for a drawing where no cell carries a shown property, which is
what keeps such a drawing byte for byte what it is today.

#### The `?` overflow

**File**: `src/baumeister/views/projection.py`
**Change**: unchanged in behaviour, and now reachable only behind the collapse: past 62
materials the rest still share `OVERFLOW_CHARACTER`. A drawing with more than 62 shown states
collapses to materials first and only then, if there are still more than 62 of those, overflows.

### Success criteria

Automated (each line is something an agent can run, with the result it expects):

- [x] `uv run pytest tests/test_views_orientation.py tests/test_views_projection.py tests/test_views_diagram.py` passes
- [x] `uv run ruff check .` and `uv run ruff format --check .` are clean
- [x] `uv run pyright` is clean
- [x] `git status --porcelain tests/goldens/` lists exactly 15 modified files and
      `hut_cut_y04_elev_s.txt` is **not** one of them: the drawing whose blocks carry no shown
      property is untouched
- [x] the one-off below prints a south-facing spruce stair for the clean twin and a north-facing
      one for the defect twin, which is the gate defect arriving in the text channel:

```
uv run python -c "
from pathlib import Path
from baumeister.blueprint import load_blueprint, run_blueprint
from baumeister.finalize import finalize
from baumeister.views import plan
for name in ('gate_p2', 'gate_p2_defects'):
    grid = finalize(run_blueprint(load_blueprint(Path('fixtures') / f'{name}.py'), 1))
    print(name, [line.strip() for line in plan(grid, 2).as_text().splitlines() if 'spruce_stairs' in line])
"
```

Manual (needs a human or a browser):

- [ ] Read the 15 regenerated goldens in `git diff tests/goldens/`. Every changed line is either
      the `legend` header, a legend row that grew a `[...]` and shifted its count column, or a
      letter that changed because the letters after it shifted by one. No cell changes from one
      material to another.
- [ ] In `hut_elev_s.txt`, the roof's oak stairs now read as two letters and the legend names
      the two facings.
- [ ] `hut_cut_y04_elev_s.txt` is identical to what is committed today.

### Missions

- M1 · one letter per shown state
  class: specified · deterministic
  taste: med · difficulty: med
  writes: `src/baumeister/views/orientation.py`, `src/baumeister/views/projection.py`,
  `src/baumeister/views/__init__.py`, `tests/test_views_orientation.py`,
  `tests/test_views_projection.py`, `tests/test_views_diagram.py`, `tests/goldens/*.txt`
  (the fifteen projection goldens only), `docs/12-rendering.md`, `docs/glossary.md`
  pattern: `src/baumeister/registry/families.py` for a judgement call expressed as a value table
  with the reasoning in the docstring; `src/baumeister/views/diagram.py` (`assign`, `_indexed`
  and their docstrings) for how a bound is stated, collapsed past and explained
  forbid: no change to `fixtures/`, `renderer/`, `ci.yml`, `paste.yml`,
  `src/baumeister/render/`, `src/baumeister/views/stats.py`, `src/baumeister/query/` or
  `src/baumeister/registry/`; no import of the registry from `views/`; no committed test that
  opens the defect twin's plan, names a defect's cell or asserts a defect is visible; no change
  to `views.json` or to what `diagram_png` colours by; goldens are regenerated with
  `BAUMEISTER_UPDATE_GOLDENS=1` only after the new tests pass, never to make a test pass
  stop: Phase 1 Automated criteria
  depends on: none

## Phase 2: The build-level tally

The channel that raises the flag. It comes second because it counts in the vocabulary Phase 1
defines, and it lands with the docs and the Ledger ruling because it is the half the decisions
doc has to be told about.

### Changes

#### The tally

**File**: `src/baumeister/views/stats.py`
**Change**: a second counter beside `materials`, which is untouched and still what `views.json`
records (D12).

```python
def orientations(grid: Grid) -> Mapping[str, Mapping[str, int]]:
    """For every block name that points more than one way, how many cells point each way.

    Block names in `materials` order, so the tally reads in the same order as the histogram
    above it. States within a name descending by count then ascending by state, so the majority
    comes first and the odd one out is last: "5 south, 1 north" is the shape a reader is
    hunting. A name with one shown state is left out; it tells the reader nothing and would
    double the table.
    """
```

#### The section

**File**: `src/baumeister/query/answers.py`
**Change**: `stats_answer` ends with the section. The heading uses the existing `_row`, so it
lines up with `dimensions`, `blocks`, `levels` and `materials`; the rows use the existing
`_histogram`, so the count column is the same `COUNT_COLUMN` all three tables share.

```
materials   31
  minecraft:cobblestone             283
  ...
top 10
  ...
oriented    5 of 31 materials, 11 states
  minecraft:dark_oak_stairs[facing=north,half=bottom]        119
  minecraft:dark_oak_stairs[facing=south,half=bottom]        118
  ...
  minecraft:spruce_stairs[facing=south,half=bottom]            2
  minecraft:spruce_stairs[facing=north,half=bottom]            1
```

A build where nothing points two ways prints `oriented    0 of 7 materials, 0 states` and no
rows, so the channel's presence is visible even when it has nothing to say.

#### The documents

**File**: `docs/12-rendering.md`
**Change**: the `query plan` paragraph describes a legend keyed by shown state and the header
line that names which properties are shown; a sentence says `query stats` is now a superset of
`views.json` rather than its twin, and names the `oriented` section; the two-halves section
keeps its claim that the flat channel is exact about material and adds that it is now exact
about orientation too.

**File**: `docs/glossary.md`
**Change**: **Shown state** as a noun beside **Query**: the block name plus the properties that
say which way it points, which is what a plan legend gives one letter to and what the `oriented`
section counts. Note that the material histogram and `views.json` still count by block name.

**File**: `docs/work/p2.md`
**Change**: one dated Ledger line, D19, recording the ruling: which properties are shown and the
value test that keeps a door's `half` and a chest's `type` out; the measured survey behind it;
the 62-state ceiling and the whole-drawing collapse; that `query stats` grew a section
`views.json` does not carry and why D12's histogram did not change; that the goldens were
regenerated and read; and that the fixtures were not touched.

### Success criteria

Automated (each line is something an agent can run, with the result it expects):

- [x] `uv run pytest tests/test_views_stats.py tests/test_query_answers.py tests/test_cli_query.py` passes
- [x] `uv run pytest -m "not paste and not assets"` passes
- [x] `uv run ruff check .`, `uv run ruff format --check .` and `uv run pyright` are clean
- [x] `git status --porcelain tests/goldens/` lists exactly two more modified files than after
      Phase 1: `hut_query_stats.txt` and `gate_p1_query_stats.txt`
- [x] the one-off below prints nothing for `spruce_stairs` on the clean twin and the two-row
      south 2 / north 1 split on the defect twin:

```
uv run python -c "
from pathlib import Path
from baumeister.blueprint import load_blueprint, run_blueprint
from baumeister.finalize import finalize
from baumeister.views import orientations
for name in ('gate_p2', 'gate_p2_defects'):
    grid = finalize(run_blueprint(load_blueprint(Path('fixtures') / f'{name}.py'), 1))
    print(name, dict(orientations(grid)).get('minecraft:spruce_stairs'))
"
```

Manual (needs a human or a browser):

- [ ] Read `git diff tests/goldens/hut_query_stats.txt tests/goldens/gate_p1_query_stats.txt`.
      Both diffs are additions at the foot of the file; no existing row moved or changed.
- [ ] Read the `oriented` section the one-off above prints in full for the clean twin, and
      judge whether any row in it reads as a defect. The expected content is the gable roof's
      119 north and 118 south, the barrels, the doors and three oak stairs of furniture (R1).

### Missions

- M2 · the build-level tally
  class: specified · deterministic
  taste: low · difficulty: low
  writes: `src/baumeister/views/stats.py`, `src/baumeister/views/__init__.py`,
  `src/baumeister/query/answers.py`, `tests/test_views_stats.py`,
  `tests/test_query_answers.py`, `tests/test_cli_query.py`,
  `tests/goldens/hut_query_stats.txt`, `tests/goldens/gate_p1_query_stats.txt`,
  `docs/12-rendering.md`, `docs/glossary.md`, `docs/work/p2.md`
  pattern: `src/baumeister/views/stats.py` (`materials`, `top_materials`, `_by_count_then_name`)
  for the counter and its total order; `src/baumeister/query/answers.py` (`stats_answer`,
  `_row`, `_histogram`) for the table the section joins
  forbid: no change to `materials()` or to what `views.json` records; no change to
  `src/baumeister/views/projection.py` or `orientation.py`; no cap on the section; no change to
  `fixtures/`, `renderer/`, `ci.yml` or `paste.yml`; no committed test that opens the defect
  twin's stats, names a defect's cell or asserts a defect is visible
  stop: Phase 2 Automated criteria
  depends on: M1

## Validation Commands

In order, fastest first.

- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run pyright`
- `uv run pytest -m "not paste and not assets"` (the fast lane; it never starts a container and
  never reaches the asset cache)
- `uv run pytest tests/test_views_orientation.py tests/test_views_projection.py tests/test_views_stats.py tests/test_query_answers.py tests/test_cli_query.py tests/test_views_diagram.py`
  (the changed and new contracts, named explicitly)
- `uv run python -c "..."` (both one-offs above, the clean twin and the defect twin through
  `plan` and through `orientations`)

Not run, and why:

- `uv run pytest -m paste` is **omitted**. The paste lane is required whenever a phase touches
  the registry, the finalizer, the schematic writer or delivery, and this diff touches none of
  them: it reads a grid and writes text.
- `uv run pytest -m assets` is **omitted**. Nothing here reads the asset cache or moves the
  version pin.
- `uv run pytest -m render` and `cd renderer && npm test` are **omitted**. `renderer/` is
  outside the scope of this run and `views.json` is unchanged, so no Node process has anything
  to say about this diff. The `render` marker is inside the fast lane above in any case.
- `uv run baumeister build fixtures/<name>.py` is **omitted** as a gate: it needs Node and the
  asset cache to produce an iteration, and the one-off commands prove the same text without
  either. The owner runs a real build at the gate itself.
- No production-build check is configured for this repo, so that final gate is skipped.

## Testing

The tests sit at the two seams the Approach names, and the new file is written before the
implementation because it is where the judgement call lives.

**`tests/test_views_orientation.py` (new)** covers the vocabulary and the requirement, all on
synthetic grids so nothing here is a second copy of the gate:

- a row of five stairs, four facing south and one facing north, drawn as a plan: the character
  row holds four of one letter and one of another, and the two legend rows name the same block
  with two facings. This is the requirement in one test, and it says which column the odd letter
  is in.
- the same row with all five facing one way: one letter, one legend row, and the legend header
  still names the properties being shown.
- a drawing of blocks carrying none of the shown properties: the legend header is the bare
  `legend` line and the whole text is what the material-keyed drawing produces.
- the value test: a door's `half=upper` and a chest's `type=left` do not reach the key, while a
  stair's `half=top` and a slab's `type=double` do.
- the letters refine the materials and never cross them: for the hut and `gate_p1`, every set of
  cells sharing a letter is contained in exactly one set of cells sharing a block name. This is
  the invariant that says a regenerated golden did not silently redraw the picture.
- more than 62 distinct shown states in one drawing: the letters collapse to one per material,
  the header says so and names both numbers, and past 62 materials the `?` overflow still works
  behind it.

**`tests/test_views_projection.py`** keeps every golden it has; the fifteen that hold a
directional block are regenerated after the new tests pass, and
`test_materials_are_ascending_and_counts_cover_every_placed_cell` is rewritten around
`states()` and `counts()` now being the same keying while `materials()` is not.

**`tests/test_views_diagram.py`** changes only where it builds a `Projection` by hand
(`flat()`), which now takes states. Its assertions are unchanged, which is the evidence that the
PNG is the same picture it was.

**`tests/test_views_stats.py`** keeps its docstring's point, that `materials` is a material
histogram and the hut's 32 oak stairs are one line, and gains the tally's own tests: the order
inside a name, the exclusion of a name that points one way, and that the tally's counts add back
up to the histogram's for the names it holds.

**`tests/test_query_answers.py`** gains the section's shape and its zero case, and
`test_both_tables_count_in_the_same_column` becomes three tables.

Prior art for all of it: `tests/test_views_projection.py` for the golden-plus-property pairing,
and `tests/test_query_answers.py:189` for asserting a shared column by importing the constant
rather than redeclaring it.

## Migration notes

None. Nothing on disk changes shape: `query` reads a run and writes nothing, `views.json` is
untouched, and a run built before this change answers exactly as a run built after it.

## Manual test steps

1. `uv run baumeister build fixtures/gate_p2.py --seed 1` and
   `uv run baumeister build fixtures/gate_p2_defects.py --seed 1`. Both need Node and the asset
   cache; take the two run paths they print.
2. `uv run baumeister query stats --run <clean run>` and the same for the defect run. Read the
   `oriented` section at the foot of each. The defect run carries a `spruce_stairs` pair reading
   2 south and 1 north; the clean run carries no spruce stair row at all. Nothing else differs
   in that section except the door the sealed-room defect removes.
3. On the clean run only, read the whole `oriented` section as a hunter would and judge whether
   any row reads as a defect rather than as a building (R1). The gable roof's 119 north and 118
   south is the row to look at hardest.
4. `uv run baumeister query plan --view plan_y02 --run <defect run>`. The legend names
   `minecraft:spruce_stairs[facing=north,half=bottom]`, and its letter sits at one cell of the
   grid, which is the flight's middle step. Run the same command against the clean run and the
   legend says `facing=south`.
5. `uv run baumeister query plan --level 1 --run <defect run>`. It does **not** show the
   defective stair, and it is not meant to: the flight climbs and no detected level's course
   crosses y 2. This step is here so the limit is seen rather than discovered at the gate.
6. `uv run baumeister query plan --level 2 --run <clean run>` and skim it as a drawing. The
   letters should still read as a floor plan; if the legend has become hard to scan at 24 states,
   that is the finding the follow-up would act on.

## Risks

- **R1 · The clean twin's tally could read as a defect.** D4 says nothing in the clean twin may
  read as one, and the tally now prints `dark_oak_stairs` 119 north and 118 south. A gable roof
  has two slopes, so it should read as a building; the owner rules at the gate, and manual step
  3 exists to put it in front of him before the hunt.
- **R2 · Fifteen goldens regenerate in one commit.** The mitigation is the refinement invariant
  in `tests/test_views_orientation.py`, which proves no cell changed identity, plus the untouched
  `hut_cut_y04_elev_s.txt`, plus the manual read of the diff.
- **R3 · The legend gets longer.** A `half=bottom` rides along on every stair row for the sake
  of the upside-down stair nobody has planted yet. Measured worst case is 24 rows on `gate_p2`,
  which still fits a screen. If the owner finds it noisy at the gate, the follow-up is a rule
  that shows `half` only where a build holds both halves of that block, which is a change to one
  function in `orientation.py`.

## Status notes

- 2026-09-20 Written and approved in one non-interactive pass. The decisions the procedure would
  have put to the owner are under Decisions made during planning, and each one lands in the
  Ledger as D19 in Phase 2.
