---
type: plan
title: The floor beneath a plan
date: 2026-09-20
status: approved
work-order: docs/work/p2.md, step 9 (the gate's instrument, between the fixtures landing and the hunt)
phase: P2
upstream:
  - docs/work/p2.md (step 9, the Ledger lines of 2026-09-19 and 2026-09-20)
  - docs/decisions/2026-09-18-p2-renderer.md (D4, D5, D8, D12, D13, D16)
  - the operator's launch note for p2-query-floor
  - docs/plans/2026-09-20-p2-query-facing.md (D19, the orientation channel)
  - docs/plans/2026-09-18-p2-s03-slicing.md (the projections)
  - docs/plans/2026-09-18-p2-s07-query.md (the three answers)
tags: [plan, query, views, projection, gate]
---

# Plan: The floor beneath a plan

A floor plan today draws the course where the walls, the doors and the furniture are, and
nothing anywhere in the text channel draws the course underneath it. So a hole in a storey's
floor is invisible in words: it moves one count in a histogram nobody has a reference for, and
it changes one of the eight pictures. That is how the second sealed defect hunt missed a planted
one-block hole in the upper floor.

After this plan, every floor plan says what is under it. A cell you could fall through is drawn
`*` instead of `.`, in its own place on the coordinate ruler, and one legend line names the
course being checked and how many of its cells are open. A reader of `query plan` alone can find
a hole in a storey's floor and say which cell it is in. `query stats` carries the same number on
each level's row, so a reader who has not opened a plan still learns that a storey's floor has
openings and which storey to look at.

This is presentation, not lint. The drawing shows what the grid contains and judges none of it:
a stairwell is an opening and reads exactly like a hole, because both are cells you would fall
through. Telling the two apart is the reader's job, and the picture gives them what they need to
do it (DP6). Lint is P3 and D5 keeps it there.

**Sources**:

- `docs/decisions/2026-09-18-p2-renderer.md`: **binding**, and it wins on any disagreement with
  another document except the launch note. D4 (the gate is a defect hunt, and a missed defect
  names the missing view), D5 (P2 owns `query plan`, `query stats`, `query block`; lint waits
  for P3), D8 (view names and build-space coordinates, and what a level is), D12 (the
  `views.json` schema), D13 (flat projections and `query` are proved by exact text goldens),
  D16 (`query` reads `final.schem`).
- **The operator's launch note** for this run: it carries the measured evidence, settles the
  shape of the fix (one grid per level, not two) and names three rulings the Ledger owes.
  Every amendment is recorded under Deviations.
- `docs/work/p2.md`: step 9 is landed as fixtures with the hunt pending. The D19 Ledger line of
  2026-09-20 is the immediate precedent: same gate, same instrument, same rule that the exam is
  never touched.
- `docs/12-rendering.md`, `docs/03-architecture.md`, `docs/06-agent-loop.md`,
  `docs/glossary.md`: the reader-facing account of the text channel, all four of which describe
  `query plan` and have to be told about the new line.

## Current state

Everything below was read or measured on this checkout today, on drop 26.2, at `59a6847`, at
seed 1. The fast lane is green.

### A plan draws one course and never the one below it

- `plan()` (`views/projection.py:156`) reads exactly the course it is given:
  `grid.get_block(x, y, z)` for one `y`. Nothing else in the module looks at `y - 1`.
- `plan_answer` (`query/answers.py:62`) draws `space.world(Axis.Y, chosen.plan_y)`, and
  `Level.plan_y` is `floor_y + 1` (`views/levels.py:35`): the course above the floor, where the
  walls and the openings are. The floor course itself is `floor_y`, and no `--level` path draws
  it.
- `--view plan_yNN` (`query/answers.py:135`) does draw any raw course by name, so `plan_y04`
  reaches the gate house's upper floor. Nothing tells a reader that course exists or that it is
  worth asking for, which is why two hunts did not ask.
- `query stats` (`query/answers.py:88`) counts by block name. A missing floor block moves one
  material's count by one, which is unreadable without a known-good twin to diff against.

### What that cost, measured on the two gate twins

`fixtures/gate_p2_house.py:119` plants the hole by setting one cell of the upper floor to air:
world `(5, 4, 2)`, which is build space `(6, 4, 3)`. The storey's floor course is y 4 and its
plan course is y 5. Measured on both twins:

| channel | clean twin | defect twin |
|---|---|---|
| `query plan --level 2` (course y 5) | identical | identical |
| `query plan --level 1` (course y 1) | identical | identical |
| `query stats` materials | `minecraft:spruce_planks 203` | `minecraft:spruce_planks 202` |
| the eight default renders | `cut_y09` differs, seven identical | |

One render and a count nobody can calibrate. The hunter had no reference build, and missed it.

### The level heuristic already knows where every floor is

`detect_levels` (`views/levels.py:67`) returns a `Level` per storey carrying `floor_y`, `plan_y`
and `cut_y`. On the gate house it finds two: floor y 0 / plan y 1, and floor y 4 / plan y 5. So
the course a plan should check is already named in the same object the plan is chosen from, and
nothing has to be detected twice.

`Level` and `LevelReport` are written into `views.json` field by field
(`render/sidecar.py:264`) and read back the same way (`render/sidecar.py:489`). A new field on
`Level` would either change D12's schema or be silently dropped on the round trip, so this plan
puts nothing there.

### "Empty below" is not enough, and "enclosed and empty below" is

The gate house's bounds are 17 by 14 by 16, one wider than the walls on every horizontal side
because the roof overhangs. So on the upper floor's course the ring of cells outside the house
is empty, and a rule that only asks "is the cell below empty" would draw a border of marks
around every plan of every build with an overhanging roof. The clean twin would read as faulty,
which D4 forbids.

Measured with the rule this plan adopts (empty below, and that empty cell not reachable from the
frame's edge through the empty cells of its own course, and the plan's own cell empty too):

| plan course | clean twin | defect twin |
|---|---|---|
| `plan_y01` (over the ground floor, y 0) | 0 open | 0 open |
| `plan_y05` (over the upper floor, y 4) | **2 open**, at (8, 3) and (8, 4) | **3 open**, at (6, 3), (8, 3) and (8, 4) |

The two the clean twin has are the stairwell (`gate_p2_house.py:117`). The third is the planted
hole. Nothing else in either twin's storey plans is marked.

The same measurement over the other fixtures: `hut` plan y 1 and plan y 4, and `gate_p1` plan
y 1, are all 0 open. `gate_p1` plan y 0 and `hut` plan y 0 are the lowest course of their build
and have nothing below to check at all.

### The stairwell announces itself in the picture

`gate_p2_house.py:209` rails the stairwell: oak fence at world x 6 and x 8 on both of its
cells, which is build columns 7 and 9. So on the clean twin's `plan_y05` the opening reads
`#*#`, a rail, the opening, a rail, and the level below shows the spruce stair flight climbing
in the same column. The planted hole reads as a lone `*` with air on all four sides in the
middle of the study, and nothing under it on the level below. That is the reader's discriminator
and it needs no rule in the code (DP6).

### A course that is not a floor reads loud, and that is true

The same rule on the gate house's mid-storey courses, which a reader only reaches by asking for
a raw `--view plan_yNN`:

```
plan_y02  86 open      plan_y07  115 open     plan_y11  51 open
plan_y03  105 open     plan_y08  119 open     plan_y12  25 open
plan_y06  93 open      plan_y09  103 open     plan_y13  0 open
```

Those are the rooms, seen one course above the course that holds only walls. It is literally
true (there is nothing under those cells for a course or more) and the legend line states the
count, so the reader learns in one line that the course they asked for floats.

Two risks come out of all this, and both are the owner's call at the gate rather than the
planner's:

- **R1 · a raw course that is not a floor reads loud.** The numbers above. Accepted under DP2,
  and overturnable by one argument on `plan()` that `plan_answer` sets, if the owner disagrees.
  Manual step 5 is written so they can judge it on the real output.
- **R2 · the clean twin's stairwell is marked.** Two cells on its upper storey draw `*`, and D4
  says nothing in the clean twin may read as a defect. The mitigation is the picture itself: the
  opening is railed and the stair is under it (DP6). Manual step 3 puts the call to the owner.

### Nothing else reads a projection

`diagram_png` (`views/diagram.py:137`) is the only other reader of `Projection` and it has no
production caller: `build` writes no flat PNG into an iteration and `render` refuses a flat name
(`render/runner.py:284`). `views.json` takes its histogram from `views/stats.py` and its levels
from `views/levels.py`, never from a projection.

### The goldens this moves

Of the eighteen goldens under `tests/goldens/`, five are plans and one is a stats table with a
level row. The thirteen elevations and sections gain nothing, because a vertical drawing has no
course below it.

## End state

- Every floor plan the engine draws carries one extra legend line naming the course beneath it
  and how many of that course's cells are open, and every open cell that is not built over is
  drawn `*` at its own coordinate in the grid.
- `query plan --level 2` on a storey with a hole in its floor shows the hole, and the ruler says
  which cell it is in. On the clean gate twin the same command shows the stairwell and nothing
  else.
- A plan of the build's lowest course says so in the same line, rather than inventing openings
  against ground that was never modelled.
- `query stats` ends each `level N` row with how many cells of that level's floor are open, so
  the build-level channel points at the storey and the plan points at the cell.
- `query plan` prints one extra provenance line on stderr naming the floor course as a view
  name, so a reader who wants the floor course itself can copy `--view plan_yNN` straight out of
  it.
- An elevation or a section is byte for byte what it is today.
- `views.json`, `Level`, `LevelReport`, the material histogram and the flat PNG's colours are
  unchanged.
- Nothing decides whether an opening is a defect, scores it, or warns about it.
- `docs/12-rendering.md`, `docs/03-architecture.md`, `docs/06-agent-loop.md`,
  `docs/glossary.md` and the `docs/work/p2.md` Ledger describe the channel, and the Ledger
  carries the ruling (D20) with the three answers the launch note asks for.

## Not doing

- **Touching `fixtures/`.** The fixtures are the exam and this run fixes the instrument. No
  committed test may open the defect twin's plan, name a planted defect's cell or assert that a
  defect is visible: `tests/test_gate_p2.py:1` rules that a test which finds the defects
  replaces the thing the gate measures. The twins appear only in one-off commands and in the
  manual steps.
- **`renderer/`, `ci.yml`, `paste.yml`, `src/baumeister/render/`.** Out of the operator's scope.
  Nothing here changes what Node is handed or what the sidecar records.
- **Printing the floor course as a second grid.** Honest, and rejected: it doubles the output of
  every plan and makes the reader hold two pictures in their head and diff them, which is the
  work the mark does for them. The floor course stays reachable by name, and the new stderr line
  hands the reader that name (DP3).
- **Any rule that decides whether an opening is a defect.** No score, no warning, no threshold on
  how large an opening may be, no test of whether a stair is under it. That is lint, D5 keeps
  lint in P3, and the launch note is explicit. `docs/03-architecture.md` and
  `docs/06-agent-loop.md` keep "floor gaps" in their P3 lint lists unchanged; when lint arrives
  it can judge what this plan draws.
- **A field on `Level` or a key in `views.json`.** Measured above: the sidecar writes and reads
  `Level` field by field, so a new field either changes D12's settled schema or is dropped on the
  round trip. The count is computed where it is printed.
- **Marking the diagram PNG.** Colour carries no legend beside it, the same reason D19 kept the
  diagram keyed by material, and the flat PNG has no production caller anyway.
- **Marking an elevation or a section.** "Beneath" is already visible in a vertical drawing: the
  cell below is the next row down in the same picture.
- **A threshold that hides the mark on courses that are not floors.** Reasoned under DP2: every
  threshold is a judgement, and a judgement here is lint.
- **Regenerating goldens without reading them.** The regenerated text is a deliverable of this
  work, not a side effect. The manual steps say what to look for.

## Approach

One new module owns the geometry and both channels read it, so the plan's mark and the stats
number cannot drift.

`src/baumeister/views/floors.py` answers one question: which cells of this plan have nothing
under them. It sits on the grid and on `views/space.py` and on nothing else, so `views/` and
`query/` stay pure functions of a grid out of `final.schem` (D16), and no heuristic is involved:
it never asks `detect_levels` what a floor is, so a mezzanine the level heuristic misses is
marked exactly like a storey it finds. That matters, because the failure being fixed is an
instrument that could not see something, and an instrument that only looks where a heuristic
points can fail the same way twice.

The enclosure test is what makes the rule usable. A cell of the course below counts as open when
it is empty and cannot be reached from the frame's edge through the empty cells of its own
course, four-connected. Outside is outside: the sky around a roof overhang, the ground beyond a
porch, the air around a gable are all reachable from the edge and none of them is a hole in a
floor. The doctrine is the same one `views/levels.py:1` states for the level signal: a heuristic
that is read literally draws a cutaway of the sky, so the one clause that makes it mean what a
person means is written down and justified rather than assumed.

`Projection` gains one optional field, `floor`, which `plan()` fills and `elevation()` leaves
empty. `as_text()` draws the mark and the legend line from it; `diagram_png` ignores it. That is
the existing seam between the rectangle and its two renderings, used as D19 already uses it:
the rectangle holds what both need and each rendering throws away what it does not.

`query/answers.py` reads the same function for the stats row and for the stderr pointer, so the
number on `level 2` and the number in the legend of `--level 2` are the same number by
construction, not by agreement.

## Deviations from the decisions doc

- **D5's "`query plan --level N`" and `docs/12-rendering.md`'s account of the legend.** The
  legend grows a line that is not a material and the grid grows a character that is not a block.
  From the launch note, which requires that a reader of `query plan` alone can find a hole in a
  storey's floor, and which recommends this shape over a second grid. D5's boundary is otherwise
  untouched: nothing here judges, so lint is still entirely P3's.
- **D12's level record, in `query stats` only.** The `level N` rows of `query stats` gain a
  field `views.json` does not carry, exactly as D19 made `query stats` a superset of the sidecar
  rather than its twin. `views.json` itself, `Level` and `LevelReport` are untouched, so D12's
  schema stands as written.
- **D13's goldens.** Five of the eighteen goldens and one stats golden are regenerated. Expected,
  and the launch note requires a human to read the regenerated text rather than accept it
  blindly; the manual steps are written for that.
- **The launch note's "mark on the plan course those cells where the floor beneath is missing".**
  Adopted, with one clause added that the note does not state: the cell below must also be
  enclosed by its own course. Measured reason under Current state: without it, the roof overhang
  puts a border of marks around every plan of the clean twin, which D4 forbids.

## Decisions made during planning

This run was launched non-interactively, so the calls the procedure would have put to the owner
were made here. Each lands in the Ledger line (D20) that Phase 3 writes.

- **DP1 · An opening is empty, below, and enclosed.** The three-part rule above. Four-connected,
  because a diagonal leak is not one you can walk through.
- **DP2 · The mark is drawn on every plan, not only on a detected level's.** A raw
  `--view plan_yNN` over a course that is not a floor reads loud (R1), and that is accepted: the
  alternative is to ask `detect_levels` which courses deserve the check, which makes the
  instrument blind wherever the heuristic is, and a share-of-the-course threshold is a judgement,
  which is lint. The legend line carries the count on every plan, so a loud course explains
  itself in one line.
- **DP3 · A placed cell always wins the character.** The mark replaces the air character and
  never a letter. An opening with a block standing over it is not a cell you can fall through;
  it is a block with nothing under it, which the elevations, the sections and `cut_yNN` show, and
  which the floor course itself shows under its own name. Measured consequence: `hut_plan_y04`,
  the hut's roof course, has 25 enclosed empty cells under it (the room) and draws none of them,
  because the roof is over every one.
- **DP4 · One legend line, always, on every plan.** Including when nothing is open, and including
  when there is no course below. A reader must be able to tell "checked, and the floor is whole"
  from "never looked", which is the whole failure being fixed. The line carries its count inside
  its own phrase rather than in the legend's count column, so no material row shifts and the
  golden diffs stay one added line.
- **DP5 · `*` is the character.** Outside `ALPHABET` (`views/projection.py:33`), so it cannot
  collide with a letter, and visually distinct from `.` in a field of air. Deliberately not `!`
  or anything that reads as an alarm: a stairwell is an opening too.
- **DP6 · The instrument does not tell a stairwell from a hole, and does not try.** The reader
  does it from the picture: a stairwell is furnished, railed on the plan course, with a stair
  under it on the level below; a hole is bare. Measured on the clean twin, where the opening
  reads `#*#` between two fence letters. A rule that decided this would be lint and would also be
  wrong about the first ladder well or open mezzanine anyone builds.
- **DP7 · `query stats` gains one field on each `level N` row, not a section.** It is the flag,
  the plan is the locator, and the level row already frames the storey it belongs to. A
  build-wide section would have to scan every course and would report every mid-storey course as
  open, which is the noise of R1 with none of its context.
- **DP8 · The marking applies to the ground storey exactly as it does upstairs.** Measured: the
  gate house's ground storey has its own placed floor course at y 0, so a missing plank there is
  drawn like a missing plank upstairs. The only special case is the build's own lowest course,
  where nothing was modelled below and the line says so instead of inventing openings against
  ground that does not exist in the grid.
- **DP9 · `query plan` names the floor course on stderr.** One more provenance line,
  `floor course plan_y04`, which is exactly the `--view` argument that draws it. It costs one
  line on the channel that already carries "level 2 of 2", and it closes the launch note's
  complaint that nothing tells a reader the floor course is reachable.

## Phase 1: The floor beneath a plan

The drawing first, because it is the channel the launch note names and the one every plan golden
records. It lands complete: a reader of `query plan` can find a hole in a storey's floor the
moment this phase is in.

### Changes

#### The geometry

**File**: `src/baumeister/views/floors.py` (new)
**Change**: one type and one function. The module is the whole judgement call about what "open"
means, written down with its reason, the way `views/levels.py` writes down the clause D8 leaves
out.

```python
@dataclass(frozen=True)
class Floor:
    """The course under a plan, and where that course is open."""

    y: int | None
    """The course below, in the frame's own coordinates. None when the plan is the lowest
    course of the frame and there is nothing below it to check."""

    openings: frozenset[tuple[int, int]] = frozenset()
    """(column, row) of every cell the plan draws that has nothing under it. The same numbers
    `Projection.columns` and `Projection.rows` carry."""


def floor_openings(grid: Grid, y: int, *, frame: Bounds) -> frozenset[tuple[int, int]]:
    """Every cell of the plan at world `y` with nothing under it.

    A cell qualifies on three counts: it is empty at `y`, the cell at `y - 1` is empty, and that
    lower cell cannot be reached from the frame's edge through the empty cells of its own course,
    four-connected. The third is what keeps the sky outside a roof overhang and the ground beyond
    a porch from reading as holes in a floor; without it every plan of a build whose bounds are
    wider than its walls draws a border of marks. Empty when `y - 1` is below the frame.
    """
```

The scan is over the frame, not over the grid's own bounds, so a projection of a clipped grid
drawn in the whole build's frame marks the same cells as the projection of the whole build (D7,
the reason `plan()` takes a frame at all).

#### The projection carries what is under it

**File**: `src/baumeister/views/projection.py`
**Change**: one optional field, filled by `plan()` and left empty by `elevation()`, so a vertical
drawing is byte for byte what it is today.

```python
FLOOR_CHARACTER: Final = "*"
"""A cell with nothing under it. Outside ALPHABET, so it cannot collide with a letter, and
deliberately not a character that reads as an alarm: a stairwell is an opening too."""

FLOOR_LEGEND: Final = "floor at y {y}: {opening}"
FLOOR_LOWEST: Final = "floor: nothing below this course, which is the build's lowest"
"""The two floor lines. One of them is on every plan and neither is on an elevation, so a reader
can always tell a floor that was checked and found whole from one that was never looked at."""


@dataclass(frozen=True)
class Projection:
    ...
    floor: Floor | None = None
    """What is under a plan, or None for a drawing that has no "under": an elevation, a section,
    a rectangle built by hand."""
```

`as_text()` gains two things and changes nothing else:

- a cell is `FLOOR_CHARACTER` when the state is air and `(column, row)` is in
  `floor.openings`; a placed cell keeps its letter, always (DP3);
- one line after the `air` line, `FLOOR_LEGEND` with the course below in the frame's
  coordinates and the count spelled `none open`, `1 cell open` or `N cells open`, or
  `FLOOR_LOWEST` when there is no course below. The count lives inside the phrase rather than in
  the legend's count column, so no material row shifts.

**File**: `src/baumeister/views/projection.py`, `plan()`
**Change**: fills the field. `elevation()` is untouched.

```python
below = y - 1
floor = Floor(
    y=space.build(Axis.Y, below) if below >= bounds.min.y else None,
    openings=floor_openings(grid, y, frame=bounds),
)
```

**File**: `src/baumeister/views/__init__.py`
**Change**: `Floor`, `floor_openings`, `FLOOR_CHARACTER`, `FLOOR_LEGEND` and `FLOOR_LOWEST`
join the import surface, in the existing alphabetical `__all__`.

#### The tests

**File**: `tests/test_views_floors.py` (new)
**Change**: the requirement in one file, on synthetic grids. A one-cell hole in a plate is
marked and a reader can name its column and row; the ring outside a plate that is narrower than
its frame is not marked; a two-cell opening is marked whole; an opening with a block over it is
not drawn and the letter wins (DP3); a plan of the lowest course carries `FLOOR_LOWEST`; a plan
over a whole floor carries the line with `none open`; an elevation carries neither line nor
mark; a plan of a clipped grid drawn in the whole build's frame marks the same cells as the
whole build's plan.

**File**: `tests/test_views_projection.py`
**Change**: the five plan goldens are regenerated. The synthetic `Projection` built by hand at
`tests/test_views_projection.py:207` passes no `floor` and keeps its assertions.

### Success criteria

Automated (each line is something an agent can run, with the result it expects):

- [x] `uv run pytest tests/test_views_floors.py tests/test_views_projection.py tests/test_views_orientation.py tests/test_views_diagram.py` passes
- [x] `uv run ruff check .` and `uv run ruff format --check .` are clean
- [x] `uv run pyright` is clean
- [x] `git status --porcelain tests/goldens/` lists exactly five modified files:
      `hut_plan_y01.txt`, `hut_plan_y04.txt`, `hut_cut_y04_plan_y01_own_frame.txt`,
      `gate_p1_plan_y00.txt`, `gate_p1_plan_y01.txt`. No elevation and no section golden moves.
- [x] the one-off below prints two marked rows and `floor at y 04: 2 cells open` for the clean
      twin, and two marked rows and `floor at y 04: 3 cells open` for the defect twin, which is
      the gate defect arriving in the text channel:

```
uv run python -c "
from pathlib import Path
from baumeister.blueprint import load_blueprint, run_blueprint
from baumeister.finalize import finalize
from baumeister.views import plan
for name in ('gate_p2', 'gate_p2_defects'):
    grid = finalize(run_blueprint(load_blueprint(Path('fixtures') / f'{name}.py'), 1))
    print(name)
    for line in plan(grid, 5).as_text().splitlines():
        if '*' in line:
            print('   ', line)
"
```

Manual (needs a human or a browser):

- [ ] Read the five regenerated goldens in `git diff tests/goldens/`. Every diff is exactly one
      added line in the legend and no character in any grid row changed.
- [ ] In `gate_p1_plan_y00.txt` the added line is the lowest-course line, because y 0 is the
      bottom of that build.

### Missions

- M1 · the floor beneath a plan
  class: specified · deterministic
  taste: med · difficulty: med
  writes: `src/baumeister/views/floors.py`, `src/baumeister/views/projection.py`,
  `src/baumeister/views/__init__.py`, `tests/test_views_floors.py`,
  `tests/test_views_projection.py`, `tests/goldens/hut_plan_y01.txt`,
  `tests/goldens/hut_plan_y04.txt`, `tests/goldens/hut_cut_y04_plan_y01_own_frame.txt`,
  `tests/goldens/gate_p1_plan_y00.txt`, `tests/goldens/gate_p1_plan_y01.txt`
  pattern: `src/baumeister/views/levels.py` for a geometric rule whose one added clause is
  written down and justified in the module docstring; `src/baumeister/views/orientation.py` and
  the `shown_state` seam in `views/projection.py` for how a second channel is folded into
  `as_text` without disturbing the first
  forbid: no change to `fixtures/`, `renderer/`, `ci.yml`, `paste.yml`,
  `src/baumeister/render/`, `src/baumeister/views/levels.py`,
  `src/baumeister/views/diagram.py`, `src/baumeister/views/stats.py` or
  `src/baumeister/query/`; no field on `Level` or `LevelReport`; no import of `detect_levels`
  from `floors.py` or `projection.py`; no mark on an elevation or a section; no rule, score,
  warning or threshold that decides whether an opening is a defect; no committed test that opens
  the defect twin's plan, names a planted defect's cell or asserts a defect is visible; goldens
  are regenerated with `BAUMEISTER_UPDATE_GOLDENS=1` only after the new tests pass, never to
  make a test pass
  stop: Phase 1 Automated criteria
  depends on: none

## Phase 2: The storey that has an opening

The build-level flag and the pointer. It comes second because it counts what Phase 1 defines,
and it is where the two channels are tied to one number.

### Changes

#### The level row

**File**: `src/baumeister/query/answers.py`, `_level_facts` (`query/answers.py:185`)
**Change**: each `level N` row ends with how many cells of that level's floor are open, counted
by `floor_openings` on that level's plan course, so the number is the count of `*` in
`query plan --level N` by construction.

Measured on the clean twin today, the four rows become:

```
levels      2 detected, threshold 10
  signal    101 33 1 1 100 22 4 8 0 0 0 0 0 0
  level 1   floor y 0, plan y 1, cut y 4, 101 standing, 0 open
  level 2   floor y 4, plan y 5, cut y 9, 100 standing, 2 open
```

`materials`, `top 10` and `oriented` keep their positions and their numbers.

#### The pointer

**File**: `src/baumeister/query/answers.py`, `plan_answer` and `_course`
**Change**: a second context line naming the floor course as a view name, on both paths, and
omitted when the drawn course is the build's lowest and there is nothing to point at.

```
level 2 of 2, plan_y05
floor course plan_y04
```

Context is stderr (`query/answers.py:47`), so stdout is still exactly the drawing and the
goldens are untouched by this change.

#### The tests

**File**: `tests/test_query_answers.py`
**Change**: `hut_query_stats.txt` is regenerated; `gate_p1_query_stats.txt` is not, because
`gate_p1` has no detected level and therefore no level row. The context assertion at
`tests/test_query_answers.py:61` grows its second line. A new test asserts the invariant that
ties the two channels: for every detected level of a synthetic two-storey grid, the number on
the stats row equals the number of `*` in the plan of that level.

**File**: `tests/test_cli_query.py`
**Change**: the stderr assertion at `tests/test_cli_query.py:55` grows the floor course line.

### Success criteria

Automated (each line is something an agent can run, with the result it expects):

- [x] `uv run pytest tests/test_query_answers.py tests/test_cli_query.py tests/test_views_stats.py` passes
- [x] `uv run pytest -m "not paste and not assets"` passes
- [x] `uv run ruff check .`, `uv run ruff format --check .` and `uv run pyright` are clean
- [x] `git status --porcelain tests/goldens/` lists exactly one more modified file than after
      Phase 1: `hut_query_stats.txt`, whose only changed line is `level 1`, now ending `0 open`
- [x] the one-off below prints `level 2 ... 2 open` for the clean twin and `3 open` for the
      defect twin:

```
uv run python -c "
from pathlib import Path
from baumeister.blueprint import load_blueprint, run_blueprint
from baumeister.finalize import finalize
from baumeister.query import stats_answer
for name in ('gate_p2', 'gate_p2_defects'):
    grid = finalize(run_blueprint(load_blueprint(Path('fixtures') / f'{name}.py'), 1))
    print(name)
    for line in stats_answer(grid).text.splitlines():
        if 'level' in line:
            print('   ', line)
"
```

Manual (needs a human or a browser):

- [ ] Read `git diff tests/goldens/hut_query_stats.txt`: one changed line, the `level 1` row,
      and nothing else moved.

### Missions

- M2 · the storey that has an opening
  class: specified · deterministic
  taste: low · difficulty: low
  writes: `src/baumeister/query/answers.py`, `tests/test_query_answers.py`,
  `tests/test_cli_query.py`, `tests/goldens/hut_query_stats.txt`
  pattern: `src/baumeister/query/answers.py` (`stats_answer`, `_level_facts`, `_row`) for the
  table the field joins, and its `context` tuple for the provenance line
  forbid: no change to `src/baumeister/views/`, `fixtures/`, `renderer/`, `ci.yml`,
  `paste.yml` or `src/baumeister/render/`; no second `floor_openings` implementation and no
  recount of what Phase 1 computes; no field on `Level`; no change to `views.json`, to
  `materials()` or to the `oriented` section; no change to what any plan golden holds; no
  committed test that opens the defect twin, names a planted defect's cell or asserts a defect
  is visible
  stop: Phase 2 Automated criteria
  depends on: M1

## Phase 3: The documents and the ruling

The half the decisions doc has to be told about. It comes last because it records numbers the
first two phases produce, and because the Ledger line is the launch note's explicit ask.

### Changes

**File**: `docs/12-rendering.md`
**Change**: the `query plan` account gains the floor line: what `*` means, what the legend line
says in each of its three cases, that a placed cell always wins the character, and that a
stairwell and a hole read the same because the drawing shows and does not judge. The `query
stats` paragraph gains the `open` field on the level rows. One sentence says the mark is
presentation and names P3 lint as the thing that will judge it.

**File**: `docs/03-architecture.md`
**Change**: the "Query and lint" section says `query plan` shows where a course has nothing
under it. Its P3 lint list, which already names floor gaps, is unchanged, and one clause says
lint will judge what the plan draws.

**File**: `docs/06-agent-loop.md`
**Change**: the `query plan` row of the command table names the floor marking, so an agent
reading the table knows the check happens without opening the rendering doc.

**File**: `docs/glossary.md`
**Change**: **Floor opening** as a noun beside **Shown state**: a cell a plan draws with nothing
under it, empty on the course below and enclosed by that course, drawn `*`. It notes that a
stairwell is one, that the P3 lint finding called a floor gap is the judgement built on this,
and that nothing in P2 makes that judgement.

**File**: `docs/work/p2.md`
**Change**: one dated Ledger line, D20, recording the ruling: the three-part definition and why
the enclosure clause is in it; that the mark goes on the plan course rather than a second grid;
that a placed cell wins the character; that the line is printed even when nothing is open;
DP6's answer on how a reader tells a stairwell from a hole, with the measured `#*#` evidence and
the clean twin's two openings; DP7's answer on what `query stats` says; DP8's answer on the
ground storey and the lowest course; R1, the loud raw course, with the measured numbers and the
rejected alternatives; R2, the clean twin's marked stairwell, with the owner's ruling from the
hunt; and that the goldens were regenerated and read and the fixtures were not touched.

### Success criteria

Automated (each line is something an agent can run, with the result it expects):

- [x] `uv run pytest -m "not paste and not assets"` passes, unchanged by this phase
- [x] `rg -n "floor at y|nothing below this course" docs/` finds the two legend lines quoted in
      `docs/12-rendering.md`
- [x] `rg -n "2026-09-20 D20" docs/work/p2.md` finds the Ledger line

Manual (needs a human or a browser):

- [ ] Read `docs/12-rendering.md`'s `query plan` section end to end. A reader who has never seen
      the command knows what `*` means, what the legend line tells them, and that the tool is not
      judging.
- [ ] Read the D20 Ledger line. It answers all three questions the launch note asks and states
      R1 plainly enough that the owner can overturn DP2 on one line if they want to.

### Missions

- M3 · the documents and the ruling
  class: specified · eyes
  taste: high · difficulty: low
  writes: `docs/12-rendering.md`, `docs/03-architecture.md`, `docs/06-agent-loop.md`,
  `docs/glossary.md`, `docs/work/p2.md`
  pattern: the 2026-09-20 D19 Ledger line in `docs/work/p2.md` for a ruling in numbered parts
  with its measurements in it; the `query plan` and `query stats` paragraphs of
  `docs/12-rendering.md` for the voice
  forbid: no change to any file under `src/`, `tests/`, `fixtures/` or `renderer/`; no change to
  `docs/decisions/2026-09-18-p2-renderer.md`, which is settled and is amended by the Ledger and
  by this plan's Deviations section; no em dash and no emoji; no claim in the Ledger that is not
  measured on this checkout
  stop: Phase 3 Automated criteria
  depends on: M2

## Validation Commands

In order, fastest first.

- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run pyright`
- `uv run pytest -m "not paste and not assets"` (the fast lane; it never starts a container and
  never reaches the asset cache)
- `uv run pytest tests/test_views_floors.py tests/test_views_projection.py tests/test_query_answers.py tests/test_cli_query.py tests/test_views_diagram.py tests/test_views_orientation.py`
  (the new and changed contracts, named explicitly)
- `git status --porcelain tests/goldens/` (exactly six modified files across the whole plan: the
  five plan goldens and `hut_query_stats.txt`; no elevation, no section, and no
  `gate_p1_query_stats.txt`)
- the two one-offs above, over both gate twins, which are the measurement the gate turns on

Not run, and why:

- `uv run pytest -m paste` is **omitted**. The paste lane is required whenever a phase touches
  the registry, the finalizer, the schematic writer or delivery, and this diff touches none of
  them: it reads a grid and writes text.
- `uv run pytest -m assets` is **omitted**. Nothing here reads the asset cache or moves the
  version pin.
- `uv run baumeister build fixtures/<name>.py` is **omitted** as a gate: it needs Node and the
  asset cache, and nothing in this diff reaches the renderer or changes `views.json`. The manual
  steps use it anyway, on a machine that has both, because that is how the owner reads the real
  output.
- No production build check is configured for this repo, so there is no final gate beyond the
  lanes above.

## Testing

The tests sit at the seams the Approach names.

- `tests/test_views_floors.py` (new) owns the rule: the three-part definition, one case per
  clause, on synthetic grids small enough to read in the assertion. This is where the enclosure
  clause is proved, because it is the clause the launch note does not state and the one a future
  reader will be tempted to simplify away. Prior art for the shape: `tests/test_views_levels.py`,
  which proves `detect_levels`' added clause the same way.
- `tests/test_views_projection.py` owns the drawing: the five regenerated goldens, and the
  invariant that no cell changed which block it draws. Prior art: the same module's D19 work,
  where the goldens moved and one test asserted that only the legend and the letters moved.
- `tests/test_query_answers.py` owns the tie between the channels: for a synthetic two-storey
  grid, the count on the stats row equals the number of marks in that level's plan. That test is
  the reason there is one implementation and not two.
- `tests/test_cli_query.py` owns the wiring: the drawing on stdout, the provenance on stderr,
  with the floor course named.

No committed test opens either gate twin's plan, names a planted defect's cell or asserts that a
defect is visible (`tests/test_gate_p2.py:1`). The twins are measured only in the one-off
commands above and in the manual steps, which is where the evidence for the gate belongs.

## Manual test steps

1. Read the six regenerated goldens in `git diff tests/goldens/`. Expect exactly one added
   legend line per plan and one changed `level 1` row in `hut_query_stats.txt`. If any character
   inside a grid row changed, stop: a cell changed which block it draws, and that is a bug in
   this work, not a new drawing.
2. Build both gate twins and read the upper storey's plan from each:
   `uv run baumeister build fixtures/gate_p2.py --seed 1` then
   `uv run baumeister query plan --level 2`, and the same for `fixtures/gate_p2_defects.py`.
   Expect two marks on the clean twin and three on the defect twin, with the legend line
   counting them.
3. On the clean twin's upper plan, look at the two marks. They sit between two oak fence letters
   and the level below has the spruce stair flight in the same column. Judge whether that reads
   as a stairwell rather than as a defect: D4 says nothing in the clean twin may read as one,
   and this call is the owner's (R2).
4. On the defect twin's upper plan, find the third mark without reading the blueprint, and say
   which cell it is in from the ruler alone. That is the requirement this plan exists for.
5. Run `uv run baumeister query plan --view plan_y07` on the clean twin. The rooms fill with
   marks and the legend line says 115 cells are open. Judge whether that is acceptable noise on
   a raw course, or whether the mark should be restricted to a detected level's plan (DP2, R1).
   The fallback is one argument on `plan()`, set by `plan_answer`, not a redesign.
6. Run `uv run baumeister query stats` on both twins and read the level rows. Expect `0 open`
   and `2 open` on the clean twin, `0 open` and `3 open` on the defect twin.

## Status notes

- 2026-09-20 Written and approved in one non-interactive pass. The procedure's questions were
  answered from the code and from measurements on this checkout, and every answer is recorded
  under Decisions made during planning. R1, the loud raw course, is the one call the owner may
  want to overturn; step 5 of the manual steps is written so they can. R2, the clean twin's
  marked stairwell, is a D4 judgement the gate hunt settles, not this plan.
