---
type: plan
title: The fourth tread
date: 2026-09-20
status: approved
work-order: docs/work/p2.md, step 9 (the gate's control, after the three rounds)
phase: P2
upstream:
  - docs/work/p2.md (step 9 Results, "The clean twin is not clean")
  - docs/decisions/2026-09-18-p2-renderer.md (D4 and its 2026-09-20 amendment, D8, D13, D16)
  - the operator's launch note for p2-gate-stair
  - docs/plans/2026-09-20-p2-query-floor.md (D20, the floor course under a plan)
  - docs/plans/2026-09-20-p2-query-facing.md (D19, orientation in the text channel)
  - docs/plans/2026-09-19-p2-s09-gate.md (the twins, and the rule that the exam is one construction)
tags: [plan, fixtures, gate, stair]
---

# Plan: The fourth tread

The gate house has a staircase that does not reach the floor it climbs to. A person walking up
it arrives one block below the loft and has to jump the last step. Two sealed defect hunts saw
it, one calling it a fault and one a soft observation, and they were right: the flight is three
treads where the house needs four. This plan adds the missing tread, so the stair is walkable
end to end, and it touches nothing else.

That matters because the clean twin is the control in an exam. D4 says nothing in the clean
house may read as a defect; a real flaw in it means a hunter who reports honestly is marked
wrong. After this plan the control is sound, and the five planted defects are bit for bit the
ones they were.

**Sources**:

- `docs/decisions/2026-09-18-p2-renderer.md`: **binding**, and it wins on any disagreement
  except with the launch note. D4 and its 2026-09-20 amendment (the gate is a defect hunt on two
  twins, nothing in the clean twin may read as a defect, the hunt is sealed), D8 (view names and
  build-space coordinates), D13 (flat projections and `query` are proved by exact text goldens),
  D16 (`query` reads `final.schem`).
- **The operator's launch note** for this run: it carries the finding, fixes the scope
  (`fixtures/gate_p2_house.py`, tests, goldens, the ledger), forbids `src/baumeister/`,
  `renderer/`, `ci.yml` and `paste.yml`, forbids re-running any defect hunt, and requires the
  cell to be derived from the module's own constants and proved by building rather than trusted
  from any quoted coordinate. Every amendment it makes is recorded under Deviations.
- `docs/work/p2.md`: the step 9 Results record the three rounds and the finding; the Ledger holds
  D19 and D20, the two instrument fixes the same hunt named. This run is the third thing the gate
  named, and the first that is the exam's own fault rather than the instrument's.

## Current state

Everything below was measured on this checkout today, at `89d3fe7`, drop 26.2, seed 1, with the
fast lane green. No coordinate here is quoted from the launch note; each was read off a build.

**The house and its coordinates.** `fixtures/gate_p2_house.py` is the one construction both twins
load (`fixtures/gate_p2.py:32`, `fixtures/gate_p2_defects.py:32`), so a cell that differs between
them is a planted defect and nothing else. Its coordinates are world coordinates; build space,
which `query` prints and view names carry, is world plus `(1, 0, 1)`, because the roof overhangs
by one on every side. Measured: the finalized grid spans `Cell(-1, 0, -1)` to `Cell(15, 13, 14)`,
so world `(7, 4, 4)` prints as build `8 4 5`.

**The two walking surfaces.** `GROUND, UPPER = 0, 4` (`fixtures/gate_p2_house.py:52`).
`_floors` fills the ground course at `y=GROUND` and the upper course at `y=UPPER`
(`fixtures/gate_p2_house.py:115-116`), so a person stands on top of `y=0` with their feet at
`y=1` downstairs and on top of `y=4` with their feet at `y=5` in the loft. Four blocks of climb.

**The flight.** `_stair` places three treads, at world `(7,1,1)`, `(7,2,2)`, `(7,3,3)`, all
`spruce_stairs[facing=south]`, plus the stringer mass under them at `(7,1,2)`, `(7,1,3)`,
`(7,2,3)` (`fixtures/gate_p2_house.py:202-211`). Read off the build:

```
world (7,1,z): z=1 spruce_stairs  z=2 spruce_planks  z=3 spruce_planks  z=4 air
world (7,2,z): z=1 air            z=2 spruce_stairs  z=3 spruce_planks  z=4 air
world (7,3,z): z=1 air            z=2 air            z=3 spruce_stairs  z=4 air
world (7,4,z): z=1 spruce_planks  z=2 air            z=3 air            z=4 spruce_planks
```

Climbing it: the ground surface puts feet at `y=1`; the tread at `y=1` puts them at `y=2`, the
one at `y=2` at `y=3`, the one at `y=3` at `y=4`. The loft surface is `y=5`. The climber ends one
full block below the floor they were climbing to, with their head through the opening and a wall
in front of them. That is the finding, and it reproduces exactly.

**The opening was cut for four.** `_floors` removes two floor cells for the stairwell, world
`(7,4,2)` and `(7,4,3)` (`fixtures/gate_p2_house.py:117-118`). Those two cells are precisely the
headroom a four-tread run needs and nothing else: standing on the second tread the body occupies
`(7,3,2)` and `(7,4,2)`; standing on the third it occupies `(7,4,3)` and `(7,5,3)`. A three-tread
run needs only the first of them. The opening is the evidence that a fourth tread was intended.

**What the text channel says today.** `query stats` on the clean twin reports `blocks 1183` and
`minecraft:spruce_stairs 3`. `query plan --view plan_y04`, the floor course D20 added a pointer
to, draws world `(7,4,4)` as plain `spruce_planks`: there is no tread in the floor. The level rows
read `level 1 floor y 0, plan y 1, cut y 4, 101 standing, 0 open` and `level 2 floor y 4, plan y 5,
cut y 9, 100 standing, 2 open`.

**What is fragile around this change, and its measured value.**

- `tests/test_gate_p2.py:182` asserts the twins differ in exactly `DEFECT_CELLS = 10` finalized
  cells. Measured today: 10.
- `tests/test_gate_p2.py:139` asserts the default set is the eight views
  `iso_045 iso_135 iso_225 iso_315 top cut_y04 cut_y09 sec_x09_e`, and
  `tests/test_gate_p2.py:147` asserts the default section is `Section(Axis.X, 9, Side.EAST)` with
  every stair cell west of the cut. Both read off `detect_levels`, which counts solid cells with
  two air cells above them.
- The floor-course marking from `01751b6` (`src/baumeister/views/floors.py`). Measured openings
  on the clean twin: none on `plan_y01`, and build `(8,3)` and `(8,4)` on `plan_y05`, which is the
  stairwell. On the defect twin: build `(6,3)` as well, which is the planted hole.
- `tests/goldens/` holds **no golden of either gate twin**. The eighteen goldens cover `hut` and
  `gate_p1` only (`tests/test_views_projection.py:61-108`, `tests/test_query_answers.py:96-168`).
  The exam's text is not frozen anywhere in the repo.
- The paste lane reads `fixtures/gate_p1.py` and never a P2 twin
  (`tests/test_paste_gate.py:27`).

## End state

- The flight in `fixtures/gate_p2_house.py` is four treads, world `(7,1,1)`, `(7,2,2)`, `(7,3,3)`,
  `(7,4,4)`, every one `spruce_stairs[facing=south]`, and the run's length is derived from
  `GROUND` and `UPPER` rather than written out, so a storey that changes height takes the stair
  with it.
- A climber walks from the ground surface at `y=1` to the loft surface at `y=5` one riser at a
  time, with no one-block jump anywhere in the run, and with headroom in the two cells the floor
  opening already provides.
- `query stats` on the clean twin says `minecraft:spruce_stairs 4`, `query plan --view plan_y04`
  draws the fourth tread in the floor course with its facing in the legend, and
  `query block 8 4 5` answers `minecraft:spruce_stairs[facing=south,half=bottom,shape=straight,
  waterlogged=false]`.
- The five planted defects are untouched. The twins still differ in exactly 10 cells, and the
  `STAIR_FACING_WRONG_WAY` branch still turns the **second** tread, world `(7,2,2)`, build
  `8 2 3`, which is the same cell it turned before.
- The clean twin gains no open floor cell: `0 open` on level 1 and `2 open` on level 2, as before.
  The defect twin's openings are the same three cells they were.
- `tests/test_gate_p2.py` carries one new property test that fails if the flight is ever a riser
  short again, written in the module's constants and naming no planted cell.
- The Results and Ledger in `docs/work/p2.md` record the fix, the measurements, and the ruling
  that the wrong-facing branch still targets the tread it always did.

## Not doing

- **Re-running the defect hunt.** The launch note forbids it and the owner has closed the gate.
  Step 9's status stays `not passed`; whether the amended D4 bar is met is a later call with
  fresh sealed passes, not something this run may award itself.
- **Touching the five defect branches, or the defect twin's behaviour in any way.** This run fixes
  the control; it does not make the exam easier or harder.
- **`src/baumeister/`, `renderer/`, `ci.yml`, `paste.yml`.** Out of scope by the launch note. The
  instrument was fixed twice already (D19, D20); this finding is the fixture's own fault and the
  fixture is where it is fixed.
- **Adding goldens for either twin.** See DP5: freezing the exam's text is a change to what the
  gate is, and it is not this run's call.
- **Widening or moving the stairwell opening, or the fence rail around it.** The opening is
  already the right size; that is the argument for the fourth tread, not a thing to change.
- **A handrail, a landing, or any other improvement to the stair.** The finding is one missing
  riser.

## Approach

One module, one helper. `_stair` in `fixtures/gate_p2_house.py` is rewritten so the run's length
comes out of the storey height instead of a literal tuple: a tread per riser from `GROUND + 1` to
`UPPER`, each one cell further south, with the stringer mass under it filled from the ground
course up to the tread below. Evaluated at today's constants that reproduces the three existing
treads and their three existing fill cells exactly, and adds the fourth tread plus the three
cells of mass beneath it. Nothing else in the house is read or written.

The seam this sits behind is the one step 9 built deliberately: `house(b, defects)` is one
construction and both twins call it, so a change here lands identically in both and cannot make
them drift. The defect branches stay where they are, inside the same helper, keyed on the same
condition.

The check that the fix is real is not the diff; it is a build. `uv run baumeister build` on the
clean twin, then `query stats`, `query plan --view plan_y04` and `query block 8 4 5` read back out
of `final.schem` through the Sponge reader (D16). The renders are the eyes: `sec_x09_e` is the
section that cuts east of the flight and shows its profile, and `cut_y09` is the dollhouse of the
upper storey.

The regression guard is a property test in `tests/test_gate_p2.py`, which is where properties of
the twins live. That file's doctrine is strict and stays intact: properties and counts, never
coordinates of a planted defect, and no test that would find a defect for a hunter. The new test
asserts the shape of the flight on the **clean** twin only, in terms of `GROUND`, `UPPER` and
`STAIR_X`, and touches nothing about any defect.

## Deviations from the decisions doc

**None.** D4 is the reason this run exists rather than something it bends: "nothing in the clean
variant reads as a defect" is the line the three rounds failed on with a true positive, and this
closes it. The 2026-09-20 amendment to D4 is untouched; this run does not run a pass, so it
neither spends nor earns one of the three.

Two instructions in the launch note bind the plan beyond the decisions doc, and neither
contradicts it:

- **The hunt is not re-run.** D4 as amended describes how a hunt is run; the note says this run
  runs none. Recorded so nobody reads step 9's status afterwards and assumes a fourth round
  happened.
- **The cell is derived and proved, not quoted.** The note explicitly distrusts the coordinates in
  its own text, because build space and world differ by one. The plan derives world `(7,4,4)` from
  `GROUND`, `UPPER`, `NORTH` and `STAIR_X`, and every number in it was read off a build.

## Decisions made during planning

The run is non-interactive, so these were settled against the code rather than asked.

- **DP1 · The fourth tread is world `(7, 4, 4)`, build `8 4 5`, `spruce_stairs[facing=south]`.**
  Derived: the treads climb one riser and one cell south per step, from `GROUND + 1` to `UPPER`,
  at `STAIR_X`. The fourth therefore sits in the upper floor course, replacing the
  `spruce_planks` `_floors` laid there. Proved by building: the tread lands, the finalizer gives
  it `shape=straight`, and `query block 8 4 5` reads it back.
- **DP2 · The stringer mass extends under the new tread**, world `(7,1,4)`, `(7,2,4)`, `(7,3,4)`,
  `spruce_planks`. The alternative, leaving the underside open, was rejected: the tread itself
  would still be sound, because the floor course holds it on three sides, but `plan_y01` would
  then draw the stair mass stopping at `z=3` while the tread it serves sits invisible a storey
  up, which is the exact "the stair stops short" read this run exists to kill. With the mass, the
  ground plan draws one solid four-cell flight running south. Measured cost: one cell of the level
  signal, `101 standing` to `100 standing` on level 1, which changes no detected level, no cut and
  no view name.
- **DP3 · The run is derived from the constants, not from a literal `(1, 2, 3, 4)`.** The launch
  note asked for the derivation, and it is also the durable fix: the flight's length is now a
  consequence of the storey height rather than a number that has to be remembered.
- **DP4 · The `STAIR_FACING_WRONG_WAY` branch keeps its condition literally.** It turns the tread
  at `z == 2`, which is the second tread, world `(7,2,2)`, build `8 2 3`, before and after.
  Verified on a build of the defect twin: that cell reads `facing=north` and every other tread
  reads `facing=south`. Nothing about which tread is wrong has moved, and the ledger says so in
  words.
- **DP5 · No golden is added for either twin, and none may change.** No golden covers a P2 twin
  today. Adding one would freeze the exam's text in the repository, which is a change to what the
  gate is and not this run's call; the goldens that exist cover `hut` and `gate_p1`, which this
  diff cannot reach. So the operator's "regenerate the goldens and read the diff" becomes:
  regenerate, and **prove the diff is empty**. That emptiness is a validation command. The
  human-eye read the note asks for happens instead on the real `query` output of a real build,
  before and after, and lands in the ledger.
- **DP6 · The regression guard is a property test on the clean twin**, in
  `tests/test_gate_p2.py`, expressed in `GROUND`, `UPPER` and the treads' own geometry. No test
  is added that names a planted defect's cell or that would tell a reader which tread is turned
  around, because that file's whole doctrine is that a test which finds the defects replaces the
  thing the gate measures.
- **DP7 · The fence rail around the stairwell is unchanged.** It guards the two open floor cells,
  and those two cells are exactly what they were.

## Phase 1: The fourth tread

The fix itself, and the test that keeps it. One phase, because the fixture edit and the property
that proves it are the same thought and neither is verifiable without the other.

### Changes

#### The flight

**File**: `fixtures/gate_p2_house.py`
**Change**: rewrite `_stair`'s placement loop so the run climbs from the ground walking surface to
the loft's, derived from the constants, with the stringer mass under each tread. The defect branch
and the fence rail below it are untouched.

```python
def _stair(b: BuildContext, defects: frozenset[str]) -> None:
    for step in range(1, UPPER - GROUND + 1):
        y, z = GROUND + step, NORTH + step
        facing = "north" if STAIR_FACING_WRONG_WAY in defects and z == 2 else "south"
        b.set_block(STAIR_X, y, z, f"{STAIR}[facing={facing}]")
        for under in range(GROUND + 1, y):
            b.set_block(STAIR_X, under, z, STAIR_FILL)
    for x in (STAIR_X - 1, STAIR_X + 1):
        for z in (2, 3):
            b.set_block(x, UPPER + 1, z, FENCE)
```

`b.fill` is deliberately not used for the mass: its corners are inclusive and ordered either way
(`src/baumeister/grid.py:103`), so the first tread, whose mass is empty, would fill downward
through the ground floor instead of writing nothing.

The module docstring's account of the house stays true and needs no edit: it already says the
stair between floors is a stair.

#### The property that keeps it

**File**: `tests/test_gate_p2.py`
**Change**: one test on the clean twin asserting the flight is continuous from the ground walking
surface to the loft's. Counts and geometry, no planted cell, no defect twin. The invariant, stated
so it reads as the finding it closes:

```python
def test_the_stair_climbs_every_riser_to_the_loft(fixture_grid: GridFactory) -> None:
    """One tread per riser from the ground walking surface to the loft's, each one cell on from
    the last, so a climber walks up rather than jumping the last block."""
    treads = sorted(
        cell for cell, state in fixture_grid(CLEAN.stem).blocks() if state.name == STAIR_NAME
    )

    assert [cell.y for cell in treads] == list(range(GROUND + 1, UPPER + 1))
    assert len({cell.x for cell in treads}) == 1
    assert [cell.z for cell in treads] == [cell.y - GROUND + NORTH for cell in treads]
```

`NORTH` joins the names imported from `fixtures.gate_p2_house` at `tests/test_gate_p2.py:38`.

### Success criteria

Automated (each line is something an agent runs, with the result it expects):

- [x] `uv run pytest tests/test_gate_p2.py` passes, including the new test and the unchanged
      `test_the_twins_differ_in_a_handful_of_cells_and_nothing_else` at `DEFECT_CELLS = 10`.
- [x] `uv run pytest -m "not paste and not assets"` passes with no test skipped that was not
      skipped before (1444 passed, 41 deselected at the time of writing).
- [x] `uv run ruff check .`, `uv run ruff format --check .` and `uv run pyright` are clean.
- [x] A one-off script the implementer writes, over both twins finalized at seed 1, prints and
      asserts: four `minecraft:spruce_stairs` in the clean twin at world `(7,1,1)`, `(7,2,2)`,
      `(7,3,3)`, `(7,4,4)`; every tread `facing=south` in the clean twin; the defect twin's only
      differing tread at world `(7,2,2)` with `facing=north`; exactly **10** differing finalized
      cells between the twins; `detect_levels` giving floor/cut `(0, 4)` and `(4, 9)` on both;
      `default_views` giving the same eight names on both; `floor_openings` giving `{}` and
      `{(8,3), (8,4)}` on the clean twin and `{}` and `{(6,3), (8,3), (8,4)}` on the defect twin.
- [x] `BAUMEISTER_UPDATE_GOLDENS=1 uv run pytest tests/test_views_projection.py
      tests/test_query_answers.py` then `git status --porcelain tests/goldens/` prints **nothing**.
      A changed golden means this diff reached the instrument and is a stop, not a regeneration.
- [x] `uv run baumeister build fixtures/gate_p2.py --runs /tmp/gate-stair --seed 1` exits 0 and
      prints the eight default renders, and against that run
      `uv run baumeister query stats` reports `minecraft:spruce_stairs 4`, `blocks 1186`,
      `level 1 ... 0 open` and `level 2 ... 2 open`;
      `uv run baumeister query block 8 4 5` answers
      `minecraft:spruce_stairs[facing=south,half=bottom,shape=straight,waterlogged=false]`;
      `uv run baumeister query plan --view plan_y04` draws that cell as a stair with its facing in
      the legend rather than as `spruce_planks`. (Needs Node and the asset cache; both are present
      on this machine.)
- [x] `uv run baumeister build fixtures/gate_p2_defects.py --runs /tmp/gate-stair --seed 1` exits 0
      and its `query stats` reports the same eight views and `minecraft:spruce_stairs 4`.

Manual (needs a human or a browser):

- [ ] Open `iter_01/renders/sec_x09_e.png` from the clean run. The stepped profile of the flight
      reaches the top of the loft floor rather than stopping flush under it, and nothing new reads
      as floating or as a blocked doorway on the ground floor.
- [ ] Open `iter_01/renders/cut_y09.png`. The head of the stair meets the loft floor and the
      stairwell rail still frames the opening.
- [ ] Read `query plan --level 1` and `query plan --view plan_y04` before and after side by side.
      Expect exactly two changes: one more cell of stair mass on the ground plan, and the floor
      course drawing a stair instead of a plank where the flight arrives.

### Missions

- M1 · the fourth tread
  class: specified · deterministic
  taste: med · difficulty: low
  writes: `fixtures/gate_p2_house.py`, `tests/test_gate_p2.py`
  pattern: `fixtures/gate_p2_house.py` itself, `_floors` and `_partitions`, for how this house
  derives every cell from its named constants and keeps each defect as one branch in one helper;
  `tests/test_gate_p2.py` for a property of the twins written as counts and geometry
  forbid: no change to `src/baumeister/`, `renderer/`, `ci.yml`, `paste.yml`, `fixtures/gate_p2.py`,
  `fixtures/gate_p2_defects.py` or any other fixture; no change to any of the five defect
  branches, to `DEFECTS`, to the stairwell opening in `_floors`, or to the fence rail; no change
  to any file under `tests/goldens/`; no test that opens the defect twin's plan, names a planted
  defect's cell or asserts a defect is visible; no new defect and no change to `DEFECT_CELLS`
  stop: Phase 1 Automated criteria
  depends on: none

## Phase 2: The ledger

What the run decided, written where the next reader of the gate will find it. This comes second
because every number in it is measured from Phase 1's build, and it is a phase of its own because
`docs/work/p2.md` is the working record: it is appended to, never rewritten, and the Results of a
hunt that has already happened do not get edited into looking different.

### Changes

#### The Results

**File**: `docs/work/p2.md`
**Change**: append a closing paragraph to the step 9 Results, directly after **The clean twin is
not clean**, saying that the finding was real, what was done about it, and what did not change.
It names: the fourth tread at world `(7,4,4)`, build `8 4 5`; `blocks` 1183 to 1186;
`spruce_stairs` 3 to 4; the twins still differing in 10 cells; the clean twin still at `0 open`
and `2 open`. It states in one sentence that no fourth hunt was run and that step 9's status line
is unchanged, so nobody reads the fix as a pass.

The status table row for step 9 is **not** edited.

#### The ruling

**File**: `docs/work/p2.md`
**Change**: one dated Ledger line, D21, in the numbered-parts style of the 2026-09-20 D19 and D20
lines. It carries five parts:

1. **The cell, and how it was derived.** Ground surface `y=1`, loft surface `y=5`, a four-block
   climb, three treads topping out with feet at `y=4`. The floor opening `_floors` cuts is two
   cells, which is exactly the headroom a four-tread run needs and one more than a three-tread run
   needs, so the opening is the evidence that the fourth tread was always intended. The run is now
   derived from `GROUND` and `UPPER` rather than written out.
2. **The stringer mass, and what it cost.** Why the mass under the fourth tread is there (DP2),
   and the one measured consequence: level 1's signal moves from `101 standing` to `100 standing`,
   which changes no detected level, no cut and no view name.
3. **The exam is unchanged, stated as the invariant it is.** The `STAIR_FACING_WRONG_WAY` branch
   still turns the second tread of the run, world `(7,2,2)`, build `8 2 3`, the same cell it
   turned before the fourth tread existed; the condition it is keyed on was not touched. The twins
   still differ in exactly 10 finalized cells. The five defects are otherwise bit for bit what
   they were.
4. **The floor course still reads right.** D20's marking is unchanged on both twins: the clean
   twin's only open cells are the two stairwell cells on `plan_y05`, and the defect twin's are
   those two plus the planted hole at build `(6,3)`. The clean twin gains no spurious open cell,
   because the fourth tread replaces a floor plank rather than leaving a gap.
5. **The goldens, and why the diff is empty.** No golden in `tests/goldens/` covers either gate
   twin; the eighteen that exist cover `hut` and `gate_p1`, which this diff cannot reach.
   Regenerating them produces no change, and that was checked rather than assumed. The
   human-eye read was done on the real `query` output of a build before and after, and part 1 of
   this line is what it found.

The line also says, in one sentence, that this is the third thing the step 9 hunt named and the
first that was the exam's own fault rather than the instrument's, after D19 and D20.

### Success criteria

Automated:

- [x] `git diff --stat docs/work/p2.md` shows the only changed file of this phase, and
      `git diff docs/work/p2.md` shows additions only: no line of the three-round table, the
      protocol paragraph or the status table is removed or reworded.
- [x] `grep -n "8 2 3" docs/work/p2.md` finds the sentence that says which tread the wrong-facing
      branch still turns.

Manual:

- [ ] Read the appended Results paragraph cold. It should be impossible to come away thinking a
      fourth hunt was run or that the gate now passes.

### Missions

- M2 · the ruling
  class: specified · eyes
  taste: high · difficulty: low
  writes: `docs/work/p2.md`
  pattern: the 2026-09-20 D19 and D20 Ledger lines in `docs/work/p2.md`, for a ruling in numbered
  parts that carries its own measurements
  forbid: no change to `fixtures/`, `tests/`, `src/`, `renderer/` or any decisions doc; no edit to
  the step 9 status table row, to the three-round result table or to any existing Results
  paragraph; no claim that the gate passed and no new hunt
  stop: Phase 2 Automated criteria
  depends on: M1

## Validation Commands

In order, fastest first.

- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run pyright`
- `uv run pytest -m "not paste and not assets"` (the fast lane; it never starts a container and
  never reaches the asset cache. 1444 passed, 41 deselected, about ten seconds on this machine)
- `uv run pytest tests/test_gate_p2.py` (the changed contract, named explicitly)
- `BAUMEISTER_UPDATE_GOLDENS=1 uv run pytest tests/test_views_projection.py tests/test_query_answers.py`
  followed by `git status --porcelain tests/goldens/`, which must print nothing
- the one-off twin script from Phase 1's criteria, over both twins at seed 1, which is the
  measurement the gate turns on
- `uv run baumeister build fixtures/gate_p2.py --runs /tmp/gate-stair --seed 1` and, against that
  run, `uv run baumeister query stats`, `uv run baumeister query block 8 4 5` and
  `uv run baumeister query plan --view plan_y04`, with the values Phase 1 names. Needs Node and
  the asset cache; on a machine without them this step is reported as not run rather than passed.

Not run, and why:

- `uv run pytest -m paste` is **omitted**. The paste lane is required when a phase touches the
  registry, the finalizer, the schematic writer or delivery. This diff touches none of them: it is
  a fixture and a test. The paste gate also reads `fixtures/gate_p1.py` and never a P2 twin
  (`tests/test_paste_gate.py:27`), so there is nothing in that lane this change could move.
- `uv run pytest -m assets` is **omitted**. Nothing here reads the asset cache or moves the
  version pin.
- `uv run pytest -m render` is **not** a gate, but the CLI build above exercises the same path end
  to end on a machine that has Node, which is the stronger check and the one the launch note asks
  for.
- No production build step is configured for this repo, so there is no expensive final gate.
- Never `uv run pytest` unqualified: it pulls in the paste lane and turns a seconds-long gate into
  a multi-minute one.

## Testing

The tests sit where the twins' properties already live, `tests/test_gate_p2.py`, and nowhere else.
That file's prior art is the right model for the new one: `test_the_house_is_cottage_scale_with_two_storeys`
and `test_the_stair_climbs_on_the_side_the_section_keeps` both assert a structural fact about the
clean twin out of the module's own constants, and `test_the_twins_differ_in_a_handful_of_cells_and_nothing_else`
is the count that guards the exam. The new test joins the first group.

Nothing is added to `tests/test_views_floors.py` or `tests/test_views_orientation.py`: those are
the instrument's tests, their own docstrings say no test there opens a twin, and this change is
in the exam rather than the instrument.

The change is small enough that the test can be written first and watched fail on the current
fixture: before the edit it fails on `[1, 2, 3] != [1, 2, 3, 4]`, which is the finding stated as
a failing assertion.

## Manual test steps

1. `uv run baumeister build fixtures/gate_p2.py --runs /tmp/gate-stair --seed 1`. It prints the
   run path and eight render paths.
2. `uv run baumeister query stats --run <that run>`. Look for `blocks 1186`,
   `minecraft:spruce_stairs 4`, and the two level rows reading `0 open` and `2 open`.
3. `uv run baumeister query plan --run <that run> --view plan_y04`. The floor course now draws a
   `spruce_stairs[facing=south]` at build `(8, 5)`, one cell south of the two stairwell cells.
   Before the fix that cell was `spruce_planks`.
4. `uv run baumeister query plan --run <that run> --level 1`. The stair mass on the ground plan is
   one cell longer to the south, reading as a single run rather than stopping short.
5. Open `iter_01/renders/sec_x09_e.png` and `iter_01/renders/cut_y09.png`. Confirm by eye that the
   flight arrives at the loft floor level and that nothing else about the house looks different.
6. `uv run baumeister build fixtures/gate_p2_defects.py --runs /tmp/gate-stair --seed 1`, then
   `query stats` on it. The five defects are still there to be found; nothing about this run's
   output should make any of them easier or harder to see than the three rounds recorded.

## Status notes

- 2026-09-20 Approved as written, non-interactively, under the Factory plan phase's
  auto-approval rule. Every question the procedure would have asked the owner is settled in
  Decisions made during planning, DP1 to DP7, each against a measurement on this checkout rather
  than a preference.
