---
type: plan
title: Pre-gate instrument and reference pass
date: 2026-09-20
status: approved
work-order: docs/work/p3.md, ledger (three owed lines)
phase: P3
upstream:
  - docs/work/p3.md (Ledger, the three owed lines dated 2026-09-20)
  - docs/decisions/2026-09-20-p3-building-api.md (D3, D9, D11, D12, D15, D17)
  - docs/validations/2026-09-20-p3-s06-early-cottage.md (sections 3 and 4)
tags: [plan, lint, building-api, reference, paste-lane]
---

# Plan: Pre-gate instrument and reference pass

Three things the early cottage found are still owed, and the step 13 gate reads all three. The
sealed-rooms lint check calls a loft reached by an open stairwell a sealed room, so under D12 no
cottage with a loft can ever be lint clean. `place` refuses a lantern on a fence post and a
lantern hung under a fence, which the game allows and which is the commonest garden lamp there
is. And the generated reference, which is the whole of what the sealed gate author is given,
leaves out a dozen conventions the last author had to buy with four probe builds. After this
plan a loft stops firing a false alarm, a garden lamp goes down in one call, and the reference
says out loud what the vocabulary actually does, with room in the token budget for fifteen
techniques.

**Sources**: `docs/work/p3.md`'s ledger names the three owed items and is the scope. The launch
note refines them and wins where it differs from the ledger. The decisions doc binds everything
else; D12 (lint clean at the gate) and D11 (the reference is what the gate measures) are why
these three block step 13. `docs/validations/2026-09-20-p3-s06-early-cottage.md` sections 3 and
4 are the evidence for the reference pass. On disagreement: launch note, then decisions doc, then
validation record.

## Current state

**The sealed-rooms check.** `src/baumeister/lint/checks.py:258` is three lines:

```python
def sealed_rooms(rooms: RoomReport, *, limit: int) -> Check:
    """Every room with no door on its boundary (D17)."""
    return _judged(CheckName.SEALED_ROOMS, rooms, lambda room: not room.doors, limit)
```

Measured on the early cottage at seed 1: three rooms, two storeys, and room 3 (the loft, floor
y 8, 60 cells, one light, **zero doors**) fires `sealed_rooms`. The same build's only floor
opening group sits at storey 1, plan course 9, columns `(17, 9)` to `(17, 12)`, with
`connected=True`: `opening_groups` already knows the loft is reached by a stairwell, and
`unreachable_levels` already reports the loft reachable. Two checks over one build disagree about
the same room.

`opening_groups` (`src/baumeister/lint/checks.py:151`) returns `Opening` records that carry the
storey index, the plan course and the build-space columns, scoped to the room footprints of the
storey they sit in (DP31). `unreachable_levels` already takes that tuple. `sealed_rooms` does not.

**`place`'s support rule.** `src/baumeister/api/interior.py:411` decides what holds a block up
from a hand-set family table (DP18):

```python
STANDS_BELOW = {ShapeFamily.SLAB: {"top", "double"}, ShapeFamily.STAIRS: {"top"}}
HANGS_ABOVE  = {ShapeFamily.SLAB: {"bottom", "double"}, ShapeFamily.STAIRS: {"bottom"}}
```

plus `default_facts().of(state).full_block`. Measured against the shipped 26.2 facts:
`spruce_fence` is family `fence`, `full_block` false; `cobblestone_wall` is family `wall`,
`full_block` false; `oak_fence_gate` is family `other`, `full_block` false; `dirt_path` is family
`full`, `full_block` **false**. So none of them offers a top face or an underside under the rule
as written, and a lantern on a fence post is refused with the message the early cottage quoted.
The facts table carries only four sturdy horizontal faces and one `full_block` bit
(`src/baumeister/finalize/facts.py:28`); it carries nothing about whether a block supports a
neighbour's centre from above or below, which is the vanilla rule.

`src/baumeister/lint/support.py:27` holds a second copy of `STANDS_BELOW`, and
`tests/test_lint_support.py:22` asserts the two agree for every name the facts table carries. The
copy is deliberate (DP33), so the two tables move together or the tie fails.

**The reference.** `render_reference()` reports **22 entries, 42,735 characters, about 12,210
estimated tokens of an 18,000 budget**, with a per-entry ceiling of 450 and `stair_run` the
largest at 415. The hand-written prose is all in `src/baumeister/reference/layout.py`; everything
else is read off docstrings. `_module_intro` (`render.py:180`) prints only the **first paragraph**
of a module's docstring, so anything written past it is invisible to the author.

Measured facts the reference does not state, each probed against this tree today:

- A gable's ridge sits at `eave + ((span - 1) // 2) * pitch` where `eave = walls.max.y + 1` and
  `span` is the footprint across the slope axis plus twice the overhang. Checked at seven shapes;
  the returned region includes the overhang on all four sides.
- Over the wall line, a 45-degree gable's lowest roof cell is **two courses** above the wall top
  (walls to y 4, eave y 5 over the overhang column, first roof cell over the wall line at y 6), so
  a deck laid at the eave course has exactly one air cell of headroom at the wall.
- `box(b, region, "air")` carves: an air box inside a stone box leaves 8 of 9 cells placed.
- `walls` on a 6x1x6 region writes 20 of 36 cells, the perimeter ring. **`frame` on the same
  region writes the same 20 cells**, not a solid fill: `_skeleton` counts near *axes*
  (`massing.py:241`, `FRAME_AXES = 2`), not faces, and a one-course region is near on y for every
  cell, so a cell still has to be near on x or z.
- `gable_roof(b, walls, "oak_stairs")` over an odd span with no declared trim writes a bare
  `minecraft:oak_stairs` with no `facing` along the whole ridge course.
- Every image of one build is drawn at one scale, `1024 // longest side of the bounding box`,
  clamped to 8..48 pixels a block (`render/job.py:79`), so terrain competes with the building for
  pixels in every view.
- The default view set is one cutaway per detected storey plus one section, named in build space
  (`views/defaults.py:32`), so `cut_yNN` and `sec_` carry build-space numbers the same way
  `query` does.

**The P2 twins, for the regression floor.** Clean twin: 5 rooms, 0 sealed, 0 floor gaps, 13 flat
walls. Defect twin: 5 rooms, sealed 1 (the pantry, room 3, plan course 1, 5 cells, no doors, no
lights), floor gaps 1, unlit 1, floating 1. The defect twin's only floor openings are at storey 1
(the hole at column `(6, 3)` and the stairwell at `(8, 3)`, `(8, 4)`); the pantry's footprint is
`x` 1 to 3 by `z` 1 to 3, so neither opening is over or under it.

## End state

- `sealed_rooms` reports a room with no door **and** no floor opening into it. The early cottage's
  loft stops firing; the P2 defect twin's planted pantry still fires; the P2 clean twin still
  reports none. The definition is in the check's own docstring.
- `place` and `light` put a lantern on a fence post and hang one under a fence, and the paste lane
  holds the claim: for every pair in a probe matrix that `place` accepts, the real 26.2 server
  keeps the block; a lantern with nothing under it is refused by `place` and stripped by the game.
- `lint/support.py` and `api/interior.py` still state one rule, and `tests/test_lint_support.py`
  still ties them.
- The generated reference states every convention in the table under Phase 3, the load-bearing one
  (a stair's `facing` is the direction the surface ascends toward) as a general convention in
  Coordinates and block states rather than inside one primitive.
- `docs/api-reference.md` is regenerated and `baumeister reference --check` passes.
- `render_reference().tokens` is at or under **13,600**, which projects to about 16,800 with
  fifteen techniques at the measured mean and leaves over a thousand tokens of the 18,000 budget
  unspent at the gate.

## Not doing

- **Regenerating the shape-facts table with centre-support bits.** The vanilla rule is
  `canSupportCenter`, which the committed table cannot answer. Adding bits means
  `scripts/gen_registry.py`, a `FACTS_SCHEMA` bump and a rewritten `data/finalize/26.2.json`,
  which is a change to the finalizer and the paste lane and is a stop for the driving session per
  the work order's ledger. DP18 already says the up and down rules are hand-set for P3 and marked
  as such; this plan widens the hand-set table under paste-lane evidence and leaves the generator
  alone.
- **Making `gable_roof` refuse an undeclared trim when the primary role is stairs.** The bare
  unoriented ridge stair is real and measured, but fixing it is a behaviour change in `roofs.py`
  that nothing in the three owed items asks for. Documented here, recorded as a ledger candidate.
- **`window_grid` reserving a bay, a non-45 pitch, or any missing primitive.** Those are the
  fifteen techniques, and the batches own them.
- **`flat_roof`'s "a parapet or a fascia is a technique".** It resolves itself when batches 10 to
  12 land; a docstring that defers to a layer that will exist by step 13 is not a lie at the gate.
- **Touching `src/baumeister/api/techniques.py` or `fixtures/techniques.py`.** The technique batch
  running beside this one owns them.
- **Editing `docs/work/p3.md`.** The technique batch edits the same file's status table. The two
  owed ledger lines this plan closes are called out in Migration notes for the driving session to
  delete.
- **The early cottage's other lint findings.** It reports 11 floating cells and 6 flat walls.
  Both were read and both are true positives of the author's own hand-built lean-to roof (five
  detached stairs at y 6) and a detached dark-oak beam with a hanging lantern at y 9. The early
  cottage is not required to be lint clean; only the gate cottage is.

## Approach

Three unrelated defects that share one property: the gate reads the instrument or the document
they live in, so a wrong answer costs a gate cycle rather than a test. Each gets its own phase and
each phase leaves the tree green on its own.

The seams are the ones that already exist.

- **Lint's one entry point** (`lint/run.py:38`) already measures the frame once and already
  computes `opening_groups` before the nine run, and already hands that tuple to
  `unreachable_levels`. `sealed_rooms` takes the same second argument, which makes the two checks
  that judge reachability read the same evidence by construction rather than by a second rule.
  No new module, no new value, no change to `rooms/`.
- **The support rule stays one hand-set table in two spellings.** `api/interior.py` answers during
  a build and raises; `lint/support.py` answers about a finished build and reports. Widening means
  the same two tables gain the same rows, and `tests/test_lint_support.py` is the tie that says
  they are one rule.
- **The paste lane is the judge, and the probe is one new session verb.** `PasteSession` already
  owns the console's state and offers `paste` (T1) and `place` (T2). A support probe is T2 plus
  one thing: vanilla `/setblock` does not ask the block it just placed whether it can survive, so
  the probe must nudge each decor cell into a neighbour update before reading back. That is a
  third verb on the same object, not a second session.
- **The reference has exactly two places a sentence can live**: a docstring, or
  `reference/layout.py`. A fact about one call goes in that call's docstring; a fact about the
  vocabulary goes in the prose. `_module_intro` prints only a module docstring's first paragraph,
  so nothing load-bearing is written past it.

Phases 1 and 2 have disjoint write sets and can run side by side. Phase 3 must follow Phase 2,
because Phase 2 changes `interior.py` docstrings and both phases end by regenerating
`docs/api-reference.md`.

## Deviations from the decisions doc

**None from the decisions doc.** The three amendments below come from the launch note or from the
code, and each is recorded with what it came from.

**A1. The launch note says "no door on the boundary and no floor opening into it"; this plan reads
"into it" as both sides of the floor.** An opening in a room's own floor is a way in from below,
and an opening in the floor above it, inside its own footprint, is a way in from above. The
one-sided reading is enough for every fixture in this tree (measured: it fixes the loft and leaves
the pantry firing), but it would call a cellar reached only by a hatch a sealed room, which is
exactly the false alarm this change exists to remove. Both readings were checked against the early
cottage and both P2 twins and neither moves a count. Source: the launch note, item 1, read
symmetrically.

**A2. The launch note's write set is extended to the paste fixtures and to docstrings outside
`api/interior.py`.** Item 2 says "add the paste cases", and a paste case lives in `fixtures/` with
the session that runs it, so `fixtures/paste.py` and a new `fixtures/supports.py` are in. Item 3
says the conventions may be written "as docstring text", and six of them belong to `box`, `walls`,
`frame`, `scatter`, `Role` and `gable_roof`, whose docstrings are in `api/massing.py`,
`api/postprocess.py`, `api/materials.py` and `api/roofs.py`. Those edits are docstring-only and do
not collide with the technique batch, which owns `api/techniques.py` and `fixtures/techniques.py`
alone. Source: the launch note's own wording, items 2 and 3.

**A3. The launch note says "`frame` on the same region fills it solid". The code says otherwise
and the code wins.** Measured: `frame` on a 6x1x6 region writes 20 cells, the same perimeter ring
`walls` writes, because `_skeleton` counts near *axes* and not near *faces* (`massing.py:241`,
`FRAME_AXES = 2`). The sealed author reasoned from the docstring's word "faces" and never tested
it, which makes the docstring's wording the defect rather than the behaviour. The reference states
what is true, and `frame`'s docstring is corrected to say axes. Source: probed against this tree;
the launch note repeated the author's untested claim.

## Decisions made during planning

- **DQ1. The check keeps its name and gains a second argument**, `sealed_rooms(rooms, openings, *,
  limit)`, matching `unreachable_levels`'s shape exactly. The alternative, computing openings
  inside the check, would run the scan twice over one build.
- **DQ2. The support widening is proved by soundness, not by equality.** The probe asserts that
  everything `place` accepts, the game keeps, plus that a named list of pairs is accepted by both.
  It does **not** assert that `place` accepts everything the game keeps: vanilla keeps a
  `/setblock` bed in mid-air, and a `place` that allowed one would be worse, not better.
- **DQ3. A negative control guards the probe.** A lantern with air below must come back air. If it
  does not, the probe has no teeth and the phase is not done, whatever the other rows say.
- **DQ4. `moss_carpet` on `dirt_path` is in the probe matrix and the probe's answer decides.** It
  is the third `place` refusal the same author hit. Both outcomes have a defined action, stated in
  Phase 2.
- **DQ5. The roof arithmetic goes in the Conventions prose, not in `gable_roof`'s docstring.**
  `gable_roof` sits at 326 of a 450 per-entry ceiling, the arithmetic is true of all four roof
  families, and the Conventions section already carries the one sentence about roofs landing a
  course above the walls. Putting it there costs nothing per entry and says it once.
- **DQ6. The post-pass budget target is 13,600 estimated tokens**, checked by a command rather
  than by a committed test, so the number does not have to be edited when the technique batches
  land.
- **DQ7. `docs/work/p3.md` is not edited here.** The owed lines are listed in Migration notes
  instead, because the technique batch edits that file's status table.

## Phase 1: The sealed-rooms check stops crying wolf

First because it is the smallest, it is independent of the other two, and it is the one D12 makes
impossible to work around: a cottage with a loft cannot pass the gate while this stands.

### Changes

#### The check

**File**: `src/baumeister/lint/checks.py`
**Change**: `sealed_rooms` takes the opening groups and judges a room by both ways in. The
docstring states the definition, because the launch note asks for it and because a reader of the
one-line version would reasonably believe the old rule.

```python
def sealed_rooms(rooms: RoomReport, openings: tuple[Opening, ...], *, limit: int) -> Check:
    """Every room with no way into it at all: no door on its boundary and no floor opening
    into it (D17).

    Not "no door". A loft reached by an open stairwell has no door on its boundary and is not
    sealed, and reporting it would make a lint-clean cottage with an upper storey impossible
    to write. A floor opening counts from either side: a hole in a room's own floor is a way
    in from below, and a hole in the floor above it, over its own footprint, is a way in from
    above. `opening_groups` has already scoped the openings to room footprints, and
    `unreachable_levels` reads the same tuple, so the two checks that judge reachability
    cannot disagree about one room.
    """
```

The reached set is built by walking the openings once: an `Opening` at storey `i` is a way in for
any room of `rooms.storeys[i]` and any room of `rooms.storeys[i - 1]` whose footprint meets its
columns. Rooms are identified by their index in `rooms.rooms`, which is
`RoomReport.rooms`'s own order (`rooms/report.py:79`, bottom storey first), so the number a finding
prints is unchanged.

`_judged` takes a predicate over a room alone, so either give it the room's index or inline the
loop; the finding's cell and detail must stay `_room_cell(room)` and `f"room {number}"` so
`lint.json` keys and the printed text do not move.

#### The one entry point

**File**: `src/baumeister/lint/run.py`
**Change**: `sealed_rooms(report, openings, limit=locations)`. `openings` is already computed one
line above.

#### The tests

**File**: `tests/test_lint_checks.py`
**Change**: `shut()` (a one-storey box with no door and no opening) still fires and stays the
positive case. Two new builders and two new rows on the `CASES` table's discipline of "a broken
grid and a sound twin one cell away":

- a two-storey box whose upper room has no door and is reached by a stairwell opening, which must
  report clean under every one of the nine;
- a two-storey box whose **lower** room has no door and is reached only by that same opening from
  above, which must also report clean. This is the case A1 exists for.

**File**: `tests/test_lint_twins.py`
**Change**: nothing moves. `PLANTED[SEALED_ROOMS] == 1` and the clean twin's zero are the
regression floor and must both still hold unedited. If either moves, the change is wrong.

**File**: `tests/test_lint_cottage_early.py` (new)
**Change**: the first test over `fixtures/cottage_early.py`. It builds the fixture at seed 1,
finalizes it, lints it, and asserts `sealed_rooms` is clean while naming no cell: the loft is
derived, and a test that hard-coded its coordinates would rot the first time the fixture is
touched. It also asserts the build still reports three rooms over two storeys, so a change that
made the loft stop being a room would not read as a pass. The fixture builds and finalizes in
under a second, so this sits in the fast lane with no marker.

### Success criteria

Automated:

- [x] `uv run pytest tests/test_lint_checks.py tests/test_lint_twins.py tests/test_lint_cottage_early.py` passes
- [x] `uv run pytest -m "not paste and not assets"` passes
- [x] `uv run pyright` is clean
- [x] `uv run python -c "from pathlib import Path; from baumeister.blueprint import load_blueprint, run_blueprint; from baumeister.finalize import finalize; from baumeister.lint import lint_build, CheckName; g=finalize(run_blueprint(load_blueprint(Path('fixtures/cottage_early.py')),1)); c=lint_build(g).check(CheckName.SEALED_ROOMS); print(c.count)"` prints `0`
- [x] the same one-liner over `fixtures/gate_p2_defects.py` prints `1`, and over `fixtures/gate_p2.py` prints `0`

Manual:

- [ ] none

### Missions

- M1 · sealed rooms reads both ways in
  class: specified · deterministic
  taste: low · difficulty: med
  writes: `src/baumeister/lint/checks.py`, `src/baumeister/lint/run.py`, `tests/test_lint_checks.py`, `tests/test_lint_cottage_early.py`
  pattern: `src/baumeister/lint/checks.py:196` (`unreachable_levels`, the other check that reads `Opening`)
  forbid: `tests/test_lint_twins.py` may not be edited; `src/baumeister/rooms/` may not be touched; no test may name a cell of either P2 twin
  stop: Phase 1 Automated criteria
  depends on: none

## Phase 2: `place` stops being stricter than the game

Independent of Phase 1 and must come before Phase 3, because it rewrites `interior.py` docstrings
and both phases end by regenerating the reference.

### Changes

#### The probe verb

**File**: `fixtures/paste.py`
**Change**: a third verb beside `paste` and `place`. Vanilla `/setblock` sets the block and
notifies its neighbours; it does not ask the block it just wrote whether it can survive. So a
lantern set into mid-air stays there until something updates it, and a probe without a nudge would
report that the game keeps everything.

```python
def settle(
    self, grid: Grid, corner: Cell, name: str, nudges: frozenset[Cell]
) -> Schematic:
    """T2 plus a neighbour update: every cell through `/setblock` as `place` does, then each
    cell of `nudges` set to a block and back to air so the cell beside it is asked again
    whether it can survive, then `readback`. `nudges` are in the grid's own frame.

    The nudge is what gives the probe teeth. `/setblock` notifies a cell's neighbours and
    never the cell itself, so a block the game would refuse to keep survives until something
    next to it changes."""
```

#### The probe matrix

**File**: `fixtures/supports.py` (new)
**Change**: the matrix, as data, beside the grid builder that lays it out. One row per
`(decor, support, side)`, each on its own column of the probe grid two cells apart on x so no row
touches another, each with a designated nudge cell one step north of its decor cell. The rows:

| decor | support below | support above |
|---|---|---|
| `lantern` | `stone`, `oak_slab[type=top]`, `oak_stairs[half=top]`, `spruce_fence`, `cobblestone_wall`, `oak_fence_gate`, `dirt_path`, `oak_slab[type=bottom]`, air (control) | |
| `lantern[hanging=true]` | | `stone`, `spruce_fence`, `cobblestone_wall`, `oak_slab[type=bottom]`, `oak_stairs[half=bottom]`, `iron_bars`, air (control) |
| `torch` | `stone`, `spruce_fence`, `dirt_path` | |
| `moss_carpet` | `stone`, `dirt_path` | |
| `flower_pot` | `stone`, `spruce_fence` | |

The two air rows are the negative controls.

#### The test

**File**: `tests/test_paste_support.py` (new), marked `paste`
**Change**: three assertions over the matrix, at a corner of its own far from every corner in
`tests/test_paste.py`.

1. **The control has teeth.** Every air row comes back air. Asserted first and on its own, so a
   failure here reads as "the probe proved nothing" rather than as a support bug.
2. **`place` is sound.** For every row, ask `place` by running it into a scratch `Grid` through a
   `BuildContext` and catching `NoSupport`. Every row `place` accepts must come back from the
   server holding a block of that name. A row `place` refuses is not asserted about: the game is
   allowed to be more permissive than we are.
3. **The named pairs work.** `lantern` on `spruce_fence` and `lantern[hanging=true]` under
   `spruce_fence` are accepted by `place` and kept by the game. These are the two the early
   cottage lost both its garden lamps to.

#### The widened rule

**File**: `src/baumeister/api/interior.py`
**Change**: the hand-set tables gain the rows the probe proves. The expected shape, subject to
what the server says:

```python
CENTRE_NAMES: Final = frozenset({"_fence_gate"})
"""Hand-set for P3, beside STANDS_BELOW and HANGS_ABOVE: blocks that hold a neighbour's centre
from above and below without being a full block, named where the registry's family cannot tell
them apart. Widened under the paste lane rather than guessed at."""
```

with `ShapeFamily.FENCE` and `ShapeFamily.WALL` added to both `STANDS_BELOW` and `HANGS_ABOVE` as
families that always offer the face (their post is the centre column, so no property gates it).
`oak_fence_gate` reads as family `other` in the shipped registry, which is why it needs a name
rule rather than a family row.

`_offers` grows one branch: a family with no property-keyed row may still be in the name or family
set that always answers yes.

**The `moss_carpet` on `dirt_path` row (DQ4).** If the server keeps it, carpets get their own
weaker support: a new `Support.GROUND` member meaning any non-air block below, returned by
`support_of` for the `_carpet` suffix instead of `Support.FLOOR`, with one branch in `_holds` and
one line in `Support`'s docstring, which the reference prints as a member automatically. If the
server strips it, nothing changes in the code and `place`'s docstring says the refusal is the
game's.

The `place` and `support_of` docstrings are corrected in the same pass, because Phase 3 may not
touch this file:

- `place`'s "`support_of` is the same question asked ahead of time" becomes the truth: `support_of`
  answers what **kind** of support a block needs, and `place` also checks whether the neighbour in
  that direction actually offers it, so `support_of` is the weaker question of the two.
- `support_of`'s own docstring says the same from its own side, and names a fence post as a
  support that holds a lamp from above and from below.

#### The second spelling

**File**: `src/baumeister/lint/support.py`
**Change**: the same rows in `STANDS_BELOW` and the same branch in the shared predicate, so
`tests/test_lint_support.py:22` still passes unedited for every name in the facts table. The
module docstring's note about the one difference in temperament stands.

#### The fast-lane guard

**File**: `tests/test_api_interior.py`
**Change**: the two named pairs asserted without the container, so a regression is caught in
seconds rather than in the paste lane: a lantern on a `spruce_fence` and a
`lantern[hanging=true]` under one are both placed, and a lantern with air below still raises
`NoSupport` naming the cell.

#### The reference

**File**: `docs/api-reference.md`
**Change**: regenerated, because `interior.py`'s docstrings moved.

### Success criteria

Automated:

- [x] `uv run pytest -m paste tests/test_paste_support.py` passes **and reports no skips**: `uv run pytest -m paste tests/test_paste_support.py -rs` must show zero `SKIPPED`. A skipped paste lane proves nothing and is not a pass for this phase.
- [x] `uv run pytest -m paste` passes, so the existing T1 and T2 cases still hold
- [x] `uv run pytest tests/test_api_interior.py tests/test_lint_support.py` passes
- [x] `uv run pytest -m "not paste and not assets"` passes
- [x] `uv run baumeister reference --check` passes
- [x] `uv run pyright` is clean

Manual:

- [ ] read the probe's readback for the control rows once and confirm the air cells came back air rather than the lane being skipped or the nudge silently doing nothing

### Missions

- M2 · the support rule matches the game, proved on the paste lane
  class: specified · deterministic
  taste: low · difficulty: high
  writes: `src/baumeister/api/interior.py`, `src/baumeister/lint/support.py`, `fixtures/paste.py`, `fixtures/supports.py`, `tests/test_paste_support.py`, `tests/test_api_interior.py`, `docs/api-reference.md`
  pattern: `fixtures/paste.py:135` (`PasteSession.place`, the T2 verb this one extends) and `tests/test_paste.py` (the corner-per-case discipline)
  forbid: `scripts/gen_registry.py`, `src/baumeister/data/finalize/`, `src/baumeister/finalize/` and `tests/test_lint_support.py`'s assertions may not be touched; the facts table is not regenerated; `src/baumeister/reference/layout.py` belongs to M3
  stop: Phase 2 Automated criteria
  depends on: none

## Phase 3: The reference says what the vocabulary does

Last, because it regenerates `docs/api-reference.md` over Phase 2's docstring changes, and because
it is the one phase whose quality a command cannot fully judge.

### Changes

Twelve conventions, each with where it goes and the evidence it rests on. K1 is the load-bearing
one and the launch note places it: it is a general convention, not a note on one primitive.

| # | What the reference must say | Where |
|---|---|---|
| K1 | A stair's `facing` is the direction the surface ascends toward, so a slope falling to the north carries `facing=south`. True of every stair a blueprint writes by hand, not only of `stair_run`. | `layout.COORDINATES` |
| K2 | A roof lands its eave one course above the wall top, hangs `overhang` cells outside on all four sides including the gable ends, returns the region **including** the overhang, and a gable's ridge sits at `eave + ((span - 1) // 2) * pitch` with `span` the footprint across the slope axis plus twice the overhang. | `layout.CONVENTIONS` |
| K3 | So a deck laid at the eave course has exactly one air cell of headroom at the wall line: a usable upper storey needs a knee wall, which means the walls run past the deck and the deck sits below the eave. | `layout.CONVENTIONS`, with K2 |
| K4 | `box` accepts `"air"`, and that is how you carve a hole in something already built. | `box` docstring, `api/massing.py` |
| K5 | On a one-course region `walls` draws the perimeter ring, and so does `frame`: `frame` keeps a cell near the region on two of the three **axes**, not two of the six faces, and y is near everywhere in a one-course region. | `walls` and `frame` docstrings, `api/massing.py` |
| K6 | `scatter` **refuses** a substitution that changes shape, stated as a refusal rather than as a courtesy, with `dirt_path` named as the case that looks fine from the block list and is not (it is a full block that does not fill its cell). | `scatter` docstring, `api/postprocess.py` |
| K7 | `support_of` is the weaker question: it says what kind of support a block needs, and `place` also asks whether the neighbour offers it. | `place` and `support_of` docstrings and the `support_of` line in `layout.EXTRAS` |
| K8 | Every picture of one build is drawn at one scale, `1024` divided by the longest side of the bounding box, floored at 8 and capped at 48 pixels a block. A generous garden or a deep subsoil pad grows the box and costs detail in every view, including the ones that are only about the building. | `layout.WRITING_A_BLUEPRINT` |
| K9 | `query` and every view name answer in build space, counting from the build's own north-west floor corner: the numbers in `cut_yNN` and `sec_` are build-space numbers, and the default set is one cutaway per storey found in the build plus one section. | `layout.WRITING_A_BLUEPRINT` |
| K10 | A blueprint is ordinary Python and can `print`, which is how you read a build back while writing it. | `layout.WRITING_A_BLUEPRINT` |
| K11 | The five-to-fifteen palette guidance is about the architectural palette. Furniture, glazing, lights, terrain and plants are all blocks too, and the total the build lint reports counts every one of them, so the two numbers are not the same number. | `layout.VOCABULARY_INTRO` |
| K12 | `Role.TRIM` is a role a call draws from, not `gable_roof`'s `ends=` parameter, and the two are different mechanisms. When the primary role is a stair family, declare trim as a full block or a slab: an odd-span gable with no declared trim falls trim back to primary and writes a bare unoriented stair along the ridge. | `Role` docstring, `api/materials.py`, with one clause on `gable_roof` |

#### Where a sentence may not go

**File**: `src/baumeister/reference/layout.py`
**Change**: K1, K2, K3, K8, K9, K10 and K11 are prose edits here. Nothing goes past the first
paragraph of a module docstring, because `render.py:180` prints only that paragraph and the rest is
invisible to the author.

#### The conventions test

**File**: `tests/test_reference_conventions.py` (new)
**Change**: one row per convention, a name and a pattern that matches the fact rather than the
wording, asserted against `render_reference().markdown`. The file's docstring says why a prose
test earns its keep here: the gate measures this document, and a convention quietly dropped in a
later edit is a build cycle the gate author pays for, which is exactly what this pass exists to
stop happening twice.

#### The budget

**File**: none
**Change**: no constant moves. `BUDGET_TOKENS` stays 18,000 and `ENTRY_BUDGET_TOKENS` stays 450;
`render_reference` already refuses when either is passed, so the generator is the check. DQ5 keeps
the roof arithmetic out of `gable_roof`, which sits at 326 of 450.

#### The reference

**File**: `docs/api-reference.md`
**Change**: regenerated last, after every docstring edit in this phase and Phase 2.

### Success criteria

Automated:

- [x] `uv run pytest tests/test_reference.py tests/test_reference_prose.py tests/test_reference_conventions.py` passes
- [x] `uv run baumeister reference --check` passes
- [x] `uv run python -c "from baumeister.reference import render_reference; r=render_reference(); print(r.summary); assert r.tokens <= 13600, r.tokens; assert max(r.sizes.values()) <= 450"` exits 0 and prints the summary line
- [x] `uv run pytest -m "not paste and not assets"` passes
- [x] `uv run pyright` is clean
- [x] `uv run ruff check .` and `uv run ruff format --check .` are clean

Manual:

- [ ] read `docs/api-reference.md` end to end once as someone who has never seen `src/`. The three questions: does the stair-facing sentence land where a person hand-building a slope would find it, does the roof arithmetic read as numbers you could plan a loft with, and is there anything new that reads as a note to a maintainer rather than to an author

### Missions

- M3 · the reference states the conventions the last author had to probe for
  class: specified · deterministic
  taste: high · difficulty: med
  writes: `src/baumeister/reference/layout.py`, `src/baumeister/api/massing.py`, `src/baumeister/api/roofs.py`, `src/baumeister/api/postprocess.py`, `src/baumeister/api/materials.py`, `tests/test_reference_conventions.py`, `docs/api-reference.md`
  pattern: `src/baumeister/reference/layout.py:219` (`COORDINATES`, the prose K1 joins) and `tests/test_reference_prose.py` (a prose condition written as a predicate)
  forbid: `src/baumeister/api/interior.py` (M2 owns it), `src/baumeister/api/techniques.py`, `fixtures/techniques.py`, `src/baumeister/reference/budget.py` (no constant moves), any behaviour change to a primitive; edits to `api/` modules are docstring-only
  stop: Phase 3 Automated criteria
  depends on: M2

## Validation Commands

In order, fastest first.

- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run pyright`
- `uv run pytest -m "not paste and not assets"` (the fast suite; it covers lint, the reference and
  the API surface, and it never starts a container)
- `uv run pytest tests/test_lint_checks.py tests/test_lint_twins.py tests/test_lint_cottage_early.py tests/test_api_interior.py tests/test_lint_support.py tests/test_reference.py tests/test_reference_prose.py tests/test_reference_conventions.py` (the new and changed tests, named)
- `uv run baumeister reference --check` (the committed reference matches the docstrings)
- `uv run python -c "from baumeister.reference import render_reference; r=render_reference(); print(r.summary); assert r.tokens <= 13600, r.tokens"` (the budget still has room for fifteen techniques)
- `uv run pytest -m paste -rs` (the fixture server lane: brings up the container in
  `fixtures/server/`, pastes through WorldEdit, reads back. Minutes, not seconds. **Required
  here**, because Phase 2 changes what `place` will write and the claim it settles is a claim
  about the game. `-rs` is not optional: a skipped paste lane is not a pass, and the run must show
  zero `SKIPPED` for `tests/test_paste_support.py`.)

Not run: `uv run pytest -m assets`. Nothing in this plan touches the asset cache, the version pin
or `tiers.toml`. No production build check is configured for this repo, so there is no
expensive final gate to run.

Never `uv run pytest` unqualified: it pulls in the paste lane on every phase, including the two
that cannot break it.

## Testing

**Phase 1** sits in the existing lint seams. `tests/test_lint_checks.py` is the table of "one grid
that fails a check and the near miss that does not", and the two new cases join it in that shape:
a two-storey box reached by a stairwell from below, and one reached only from above. The prior art
for the pair discipline is that file's own docstring. `tests/test_lint_twins.py` is the regression
floor and is not edited; its rule that no test names a planted cell is why the new cottage test
asserts a count and a room total rather than a coordinate. `tests/test_lint_cottage_early.py` is
new and is the first test over a fixture written by a sealed author, which is the fixture the gate
cottage will be modelled on.

**Phase 2** is where the tests come before the implementation, because the implementation is
whatever makes them pass. The probe is written and run first, its control is confirmed to have
teeth, its readback is read, and only then is the table widened to match what the server said. The
prior art is `tests/test_paste.py` (a corner per case, comparison in the relative frame) and
`fixtures/paste.py`'s docstring on why exactly one object owns the console's state.
`tests/test_lint_support.py` is untouched and is the tie that proves the two spellings of the rule
stayed one rule.

**Phase 3**'s tests are predicates over the generated file, in
`tests/test_reference_prose.py`'s shape: read the markdown, assert a condition a reader would
notice. The new file adds one condition per convention. The generator itself is the budget test
and already raises.

## Migration notes

Nothing to migrate: no data, no config, no schema. Two things for the driving session after this
lands.

- **Two owed ledger lines in `docs/work/p3.md` are closed by this run** and should be deleted
  there, not here, because the technique batch is editing the same file's status table: the
  `place`-refuses-a-lantern-on-a-fence line, and the reference honesty pass line. The honesty
  pass's own scope note in that line says "`frame` fills it" and is wrong; A3 explains why.
- **One candidate for the ledger, not fixed here**: an odd-span `gable_roof` with no declared trim
  writes a bare unoriented stair along the whole ridge course, measured. This plan documents it
  (K12). Whether the primitive should refuse instead is a behaviour question for the roofs owner.

Rollback is `git revert` of the phase's commit; no state outside the repository changes.

## Manual test steps

1. `uv run baumeister build fixtures/cottage_early.py --seed 1`. Read the printed lint summary
   line: `sealed_rooms` is 0 where it used to be 1. The floating-block and flat-wall counts are
   unchanged and are true positives of the author's hand-built lean-to; they are not this plan's.
2. Open `runs/<newest>/lint.json` and confirm the `sealed_rooms` key is still there at zero. A
   check that vanished from the sidecar would break the "keys never change between builds" promise
   the report is built on.
3. Write four lines into a scratch blueprint and build it: a `pillar` of `spruce_fence` three tall,
   a `light` of `lantern` on top of it, a second fence post, and a `light` of
   `lantern[hanging=true]` under a fence one course up. Both used to be refused. Look at
   `iso_045` and confirm two lamps are standing there.
4. Read `docs/api-reference.md` end to end once, cold. The three questions are under Phase 3's
   Manual criteria.

## Status notes

- 2026-09-20 Written non-interactively as the plan phase of the `p3-fix-instrument` Factory run
  and approved on the operator's behalf under that run's standing rule. Every choice a person
  would have been asked about is in Decisions made during planning (DQ1 to DQ7); every place the
  plan departs from an input is in Deviations (A1 to A3). A3 is the one worth a second look: the
  launch note asked for a sentence about `frame` that the code contradicts, and the plan writes
  what the code does instead.
