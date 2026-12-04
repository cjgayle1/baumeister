---
type: plan
title: P3 addendum one, the six traps the gate named
date: 2026-09-21
status: approved
work-order: docs/work/p3.md, addendum after step 13
phase: P3
upstream:
  - docs/validations/2026-09-20-p3-s13-gate.md (the specification; the gate author's own words, verbatim)
  - docs/decisions/2026-09-20-p3-building-api.md (D3, D6, D7, D8, D9, D11, D12, D13, D16, D17)
  - docs/work/p3.md (step 13, the Results section, the Ledger)
  - the operator's launch note for p3-fix-traps
  - docs/plans/2026-09-20-p3-s12-techniques-3.md (the package rules the technique batches settled)
tags: [plan, building-api, lint, reference, roofs, openings]
---

# Plan: P3 addendum one, the six traps the gate named

The gate cottage came out clean on all nine checks with zero raw placements, and the sealed author
spent most of its build cycles not on the building but on six places where the vocabulary lets you
do something reasonable and then punishes you for it without saying why. A chimney ships a lint
finding with it. A lean-to's posts build a plate nobody mentioned, and the plate seals a pocket
that lint reports as a whole storey. A framed opening always lays a sill, which is wrong in the
middle of a room. Nothing cuts a plain hole. The build knows its own roof heights and will not say
them. And the flat-wall check counts things the reference never says it counts, at a threshold the
reference never states.

None of these is a missing feature. Each is a diagnosis problem: the author could see the finding
and could not tell what had caused it or what to do about it. This addendum fixes the diagnosis.
Afterwards a P4 agent running lint every loop can read a flat-wall finding and know whether it is
looking at a roof course or a wall, can build a chimney and a shed without tripping four checks by
accident, can cut an interior doorway with one call, and can ask the roof how high its ridge is
instead of doing the arithmetic from a paragraph.

**Sources**:

- `docs/validations/2026-09-20-p3-s13-gate.md`: **the specification**. The six traps and the
  author's verbatim account of each are in "What the gate named" and "The author's notes". Where
  this plan and that document disagree about what happened, that document wins.
- The operator's launch note for `p3-fix-traps`: **binding**, and it amends the specification where
  it narrows it. It fixes the write set, forbids the `reserve` rework and the roof-valley work, and
  fixes the shape of the roof answer (a pure function, not a changed return).
- `docs/decisions/2026-09-20-p3-building-api.md`: **binding**. D8 fixes what a primitive returns,
  D6 and D16 fix what a registered function looks like, D11 fixes that the reference is generated,
  D17 fixes the nine checks and that the flat-wall threshold is hand-set.

## Current state

**The flat-wall check.** `src/baumeister/lint/checks.py:319` builds a depth profile of each of the
four sides at every course from a storey's `plan_y` to its `cut_y - 1`, and reports every maximal
run at one depth longer than `FLAT_WALL_RUN`. `FLAT_WALL_RUN` is 8
(`src/baumeister/lint/thresholds.py:13`), so a run of 9 is a finding and a run of 8 is not. Depth
is the distance to the first placed cell on that line (`checks.py:361`), so only occlusion breaks a
run: a different block, a glass pane or a quoin in a second stone at the same depth does not. The
courses a storey spans routinely include roof slopes, plinth rings, gable fill and terrace edges,
all of which therefore read as faces. The finding's detail is
`f"{side} face, {end - start + 1} long"` (`checks.py:342`), which never says which of those it is.
The reference says, once, "exterior wall runs longer than the threshold with no depth change"
(`src/baumeister/reference/layout.py`, `WRITING_A_BLUEPRINT`), and says nothing else at all.

**The chimney.** `src/baumeister/api/techniques/roof.py:361` carves a flue up the middle of any
stack 3 or more across on both axes, from one course above the firebox cavity to `region.max.y`,
and the pot on the top course is a ring (`walls(..., Role.ACCENT)`), so the flue is open to the
sky. The firebox cavity belongs to the derived ground-floor room, so `roof_coverage`
(`src/baumeister/lint/checks.py:299`) reports that room's flue columns as open to the sky. There is
no way to turn the flue off and the docstring does not mention the interaction.

**The lean-to.** `src/baumeister/api/techniques/roof.py:212` stands a post at each end of the outer
edge whenever `posts` is given, and always lays a beam between them at `top - _course(depth) - 1`.
The docstring says "a post at each end of the outer edge with a plate between them" and does not
say what the plate does. Between the wall, a plinth drip, the plate and the skin, a shallow outshot
encloses a one-high pocket, which `rooms/derive.py` derives as a storey, and
`unreachable_levels`, `sealed_rooms` and `unlit_rooms` all fire on it at once. None of the three
findings says "your shed".

**The framed opening.** `src/baumeister/api/techniques/openings.py:161` always writes the sill,
one course under the hole and one cell proud, from the `secondary` role. There is no way to turn it
off, so an interior doorway gets a slab standing in the floor.

**Nothing cuts a plain hole.** `door` (`src/baumeister/api/openings.py:100`) places a door.
`framed_opening` dresses a hole with jambs, a lintel, a sill and optional shutters. `window` glazes
one. `box(b, region, "air")` carves one and is a raw-looking call in the blueprint even though it
is attributed. There is no primitive whose job is the hole.

**The roof will not say what it did.** `gable_roof`, `hip_roof`, `shed_roof` and `flat_roof`
(`src/baumeister/api/roofs.py`) each compute a skin, write it, and return a `Region`. The skin
holds exactly the numbers an author needs for a dormer face or a chimney height, and it is thrown
away. The reference states the ridge arithmetic in prose, in Conventions, and the gate author
worked its dormer and chimney heights out of that paragraph by hand.

**The reference budget.** The generated file is 37 entries, 70,535 characters, about 20,153
estimated tokens against a budget of 24,000 (`src/baumeister/reference/budget.py`). The ceiling
that bites first is the per-entry one, 450 estimated tokens, and `chimney` is already at 435,
`lean_to` at 404 and `framed_opening` at 405. Adding a parameter and a sentence to any of those
three overruns the per-entry ceiling unless something comes out of the same docstring.

## End state

- A flat-wall finding reads, for example, `(0, 6, 4)  north roof face, 15 long at depth 1`, and
  names one of three kinds: `wall`, `roof` or `fill`.
- The reference states, in the author's own reading order, what the flat-wall check reads, that the
  threshold is a run of 9, that depth means occlusion and not material, what each of the three
  kinds means, and that whatever breaks a run has to be deterministic.
- `chimney(..., flue=False)` builds a solid shaft, so a stack and a `roof_coverage` finding no
  longer ship together, and the docstring says what an open flue does to the check.
- `lean_to(..., posts=..., plate=False)` stands the posts alone, and the docstring says that
  `posts` builds a plate and what the plate can enclose.
- `framed_opening(..., sill=False)` lays no sill, and the docstring says which openings want one.
- `doorway(b, region, materials)` is a registered primitive: it cuts the hole, and dresses it with
  jambs and a lintel if given a material. It never lays a sill.
- `RoofPlan.gable(region, ...)`, `.hip`, `.shed` and `.flat` are pure functions that answer
  `eave_y`, `ridge_y`, `region` and `skin_y(x, z)` without building anything, computed by the same
  code that builds the roof. No roof primitive's return type changes.
- `uv run baumeister reference --check` passes, the whole file stays under 24,000 estimated tokens
  and no single entry exceeds 450.
- `uv run pytest -m "not paste and not assets"` passes, `ruff` and `pyright` are clean, and
  `tests/goldens/` is unchanged.

## Not doing

- **Roofs that meet.** No valley, no abutment, no `gable_roof(against=)`, no cross-wing technique.
  It is the gate author's own top ask and it is a roof-geometry project, not a diagnosis fix. Out
  of scope by the launch note.
- **`reserve` on `plinth`, `apron`, `wall_relief` and `quoins`, and `reserve` as a sequence.**
  Explicitly the next run's whole job, per the launch note. Nothing in this plan touches
  `src/baumeister/api/techniques/depth.py` or `ground.py`.
- **Changing what `flat_walls` counts, or `FLAT_WALL_RUN`.** The threshold stays 8 and the courses
  read stay `plan_y` to `cut_y - 1`. D17 makes the number hand-set until P6's corpus tables settle
  it, and moving it now would silently invalidate the gate cottage's clean result. Only the
  finding's wording and the documentation change.
- **A `chimney(cap=...)` parameter.** One off switch, not two ways to say the same thing. See DP3.
- **Thatch or shingle roof skins, a `step` primitive, a `bracket` technique, a true elevation view,
  `iso_090` and `iso_180` in the default set, a `--origin` line in `query stats`.** All named by
  the gate author, none of them one of the six traps.
- **The raw counter seeing one-cell `box` calls.** The author's methodological objection is real
  and is recorded for whoever writes P5's scored lint. It is not a P3 change.
- **`docs/work/p3.md`.** Outside the write set the launch note fixed. The step row and the Ledger
  line are the orchestrator's to add after this lands.

## Approach

Four vertical phases, each one leaving the tree green and the reference regenerated. The order is
independence first and budget pressure second: the lint and reference work touches nothing else,
the three off switches are the phase that has to make room in three docstrings, the new primitive
changes the import surface, and the roof answer is the only one that refactors code that already
works.

The seams, in the vocabulary of `docs/glossary.md` and `docs/03-architecture.md`:

- **`baumeister.lint`** keeps its interface. `flat_walls` gains a `registry` argument, which
  `lint_build` already holds and hands to three other checks, so the change is inside the one seam
  and `LintReport`, `Check` and `Finding` are untouched. The kind lands in `Finding.detail`, which
  is already documented as "one short phrase a reader can act on", so `lint.json`, `lint_text` and
  every reader of the sidecar keep working with no schema change.
- **`baumeister.reference`** keeps its interface. The flat-wall paragraphs are hand-written prose
  and belong in `layout.py`, which is the one file where hand-written reference prose lives. No
  change to `render.py`.
- **`baumeister.api.techniques`** gains three keyword parameters, each defaulting to today's
  behaviour, so every existing blueprint and every row of `fixtures/techniques.py` builds
  identically. This is the highest workable seam: the alternative, teaching lint to recognise a
  flue and a lean-to plate, puts building knowledge inside the judge and would have to be kept in
  step with every technique that ever encloses a pocket.
- **`baumeister.api.openings`** gains `doorway` beside `door`, `window` and `window_grid`. It is a
  primitive and not a technique because its job is one structural thing, the hole, the same way
  `window`'s job is the glazing; and it lives with its siblings so the reference's Openings section
  reads as the three things that go through a wall plus the hole under them.
- **`baumeister.api.roofs`** gains `RoofPlan` as a value, not a new return type. D8 says every
  primitive takes and returns a `Region` and that stays true. The four roof primitives are
  refactored to compute their plan and write from it, so the plan and the build cannot drift: they
  are one arithmetic with two readers.

Patterns to follow: `roof_trim(verge=, fascia=, ridge=)` for a technique's part switches;
`framed_opening`'s `Face` value for wall-plane arithmetic; `Region`'s own classmethod constructors
for a value built by named constructors; `tests/test_lint_checks.py`'s broken-and-sound twin table
for a lint change; `tests/test_reference_conventions.py`'s K-rows for a fact that cost a build
cycle.

## Deviations from the decisions doc

**None from `docs/decisions/2026-09-20-p3-building-api.md`.** Two places are worth stating because
they look like deviations and are not:

- **D8** says every primitive takes and returns a `Region`. `RoofPlan` is returned by a pure
  function that is not a primitive, is not registered, takes no `b` and writes nothing. No roof
  primitive's signature or return changes. This is the shape the launch note asked for in as many
  words.
- **D4's amendment** names fifteen techniques. `doorway` is a **primitive**, not a sixteenth
  technique, so the technique list and `fixtures/techniques.py`'s one-row-per-technique rule are
  both untouched.

**One deviation from the launch note**, recorded here because the note wins over anything else:

- **The note says "Add `sill=None`" to `framed_opening`. This plan adds `sill: bool = True`.** In
  this API `None` is the word for "no material was given" (`glazing=None`, `shutters=None`,
  `ends=None`), and the sill's material is not given: it is already answered by the set's
  `secondary` role. A boolean is what the library already uses for switching a part of a dressed
  thing off, in `roof_trim(verge=, fascia=, ridge=)`. The behaviour asked for is exactly what is
  built: `framed_opening(..., sill=False)` lays no sill. Only the spelling differs, and reverting
  to `sill: Materials | None` would be a one-line change if a reader prefers the literal form.

## Decisions made during planning

This plan was written non-interactively. These are the calls made on the user's behalf.

- **DP1. `flat_walls` keeps exactly what it counts.** The trap is that the check is illegible, not
  that it is wrong. Changing the threshold, the courses read or the definition of depth would
  invalidate the clean result the gate cottage was measured on and would move a number D17 says is
  hand-set until P6.
- **DP2. Three face kinds: `wall`, `roof`, `fill`.** Classified structurally, in this order: the
  run is a **roof** face when every cell of it is a stairs or a slab, which is what a skin, a
  fascia and a verge are made of; otherwise a **wall** face when room air lies behind it on that
  course; otherwise a **fill** face, which is a gable end, a chimney breast, a plinth ring below
  the floor or a terrace edge. Roof is tested first, because a roof course over a knee wall has
  room air behind it and is still a roof course. Three kinds and not five: a plinth ring in a
  course a room stands in genuinely is a wall face at its own depth, and the reference says so
  rather than inventing a fourth word for it.
- **DP3. `chimney(flue: bool = True)` and no `cap=`.** Both answer one lint finding. The flue
  switch is what the gate author asked for first, it is one parameter, and the interior of a flue
  is invisible in every view, so a cap buys a look nobody sees at the price of a second way to say
  one thing.
- **DP4. `framed_opening(sill: bool = True)` rather than the literal `sill=None`.** Reasoned above
  under Deviations.
- **DP5. `lean_to(plate: bool = True)`, read only when `posts` is given.** `plate=False` with no
  `posts` is not refused: there is nothing to switch off, and refusing a redundancy would be noise
  in a library whose refusals are all about something being impossible.
- **DP6. `doorway` takes no `outward`.** A doorway has no outside. The wall plane is the axis the
  region is one cell thick on, which `api/openings.py` already reads with `_across`, so the
  signature carries nothing the author has to think about twice. This also keeps `doorway` in
  `api/openings.py` without dragging `Face` down from `api/techniques/openings.py`, which would
  invert the package's import direction.
- **DP7. The orientation helper is lifted into `api/materials.py` as `oriented(...)`,** not
  exported on `baumeister.api`, and both `framed_opening` and `doorway` call it. A log lintel
  laying its grain along the opening and a log jamb standing upright is one arithmetic; writing it
  twice is the drift this repository keeps refusing elsewhere.
- **DP8. `RoofPlan` exposes everything through properties and methods, never through dataclass
  fields.** The reference's values renderer prints classmethods, properties and documented methods
  and does not print fields, so a field would be state the author cannot look up. The stored skin
  is private, which also keeps the internal `Course` type out of every printed signature, where the
  prose test would rightly fail it.
- **DP9. The paste lane is not run.** Nothing in this plan touches `src/baumeister/finalize/`,
  `src/baumeister/registry/`, `src/baumeister/schematic/` or `src/baumeister/delivery.py`. Every
  block written is a block the finalizer already completes in a shape it has already pasted: jambs
  and lintels are `framed_opening`'s own blocks, a solid chimney shaft is `box`, and carving to air
  removes cells rather than adding a new neighbour set. The omission is stated in Validation
  Commands. If an implementer finds itself editing any of those four places, the lane becomes
  required, and it must not be run beside another worktree's because the fixture uses one shared
  Docker compose project name.
- **DP10. `fixtures/techniques.py` is not changed.** Every new parameter defaults to today's
  behaviour, so every sheet row builds the same grid, and the sheet's rule is one row per
  registered technique, not one per parameter. `doorway` is a primitive and gets no row.
- **DP11. `docs/work/p3.md` is not changed by this plan.** Outside the write set. The step row,
  the Results note and the Ledger line are the orchestrator's after this lands.

## Phase 1: the flat-wall check, told truthfully

First because it is the trap that cost the gate author the most build cycles, and because it is the
only one that touches nothing any other phase touches. It leaves the tree green on its own: the
check counts exactly what it counted before, and every existing assertion about counts still holds.

### Changes

#### The face kind

**File**: `src/baumeister/lint/checks.py`
**Change**: `flat_walls` takes the registry, classifies each run, and says the kind and the depth
in the finding. The classification is a pure function of the grid, the frame, the rooms and the
registry, so it is testable on its own.

```python
class FaceKind(StrEnum):
    """What a flat-wall finding is a face of, decided from the grid and never from a label."""

    WALL = "wall"
    ROOF = "roof"
    FILL = "fill"


SKIN_FAMILIES: Final = frozenset({ShapeFamily.STAIRS, ShapeFamily.SLAB})


def flat_walls(
    grid: Grid, frame: Bounds, rooms: RoomReport, registry: Registry, *, limit: int
) -> Check: ...


def _face_kind(
    grid: Grid,
    frame: Bounds,
    rooms: RoomReport,
    registry: Registry,
    side: str,
    start: int,
    end: int,
    depth: int,
    y: int,
    width: int,
    length: int,
) -> FaceKind: ...
```

The invariant the classifier holds: **roof is tested before wall.** Every cell of the run being a
stairs or a slab makes it a roof face whatever lies behind it, because a roof course over a knee
wall has room air behind it and is still a roof course. Room air behind means marching inward from
the face cell, at the same course, and finding a column that belongs to a room of the storey that
course falls in; `Room.footprint` is build space and the grid is world space, so the march goes
through `world()` and `build()` like everything else in this module.

The finding becomes:

```python
detail=f"{side} {kind} face, {end - start + 1} long at depth {depth}"
```

**File**: `src/baumeister/lint/run.py`
**Change**: `lint_build` passes `table` to `flat_walls`, the way it already does to
`unsupported_doors` and `opening_groups`.

**File**: `src/baumeister/lint/__init__.py`
**Change**: export `FaceKind` beside `CheckName`, so a test and a later reader can name a kind
without reaching into `checks`.

#### What the reference says about it

**File**: `src/baumeister/reference/layout.py`
**Change**: in `WRITING_A_BLUEPRINT`, correct the one-line description of the ninth check and add
the paragraphs that make the check designable against. The load-bearing facts, all of which the
gate author bought with build cycles:

- the check reads the outermost placed cell on each of the four sides, at every course a room
  stands in, from a storey's floor up to its ceiling, so roof slopes, plinth rings, gable fill and
  a terrace edge in those courses all read as faces;
- **a run of nine or more positions at one depth is a finding, and a run of eight is not**;
- **depth means occlusion, not material**: a cell standing one in front of the face breaks the run,
  and a different block, a glass pane or a quoin in a second stone at the same depth does not;
- every finding names its side, its kind and its depth, and the three kinds are `wall` (room air
  behind it), `roof` (the run is stairs or slabs) and `fill` (solid with nothing behind it);
- what breaks a run in practice: a shutter, a proud sill, a lean-to post, a chimney breast, a band
  standing proud of the wall, a buttress clearing the plinth by one;
- **whatever you do about it has to be deterministic.** A scattered moss lump moves when an
  unrelated region changes the draw sequence, and a run that was broken stops being broken. Use a
  weathering pass at certainty over a named strip, or place the cells.

### Success criteria

Automated:

- [x] `uv run pytest tests/test_lint_checks.py` passes, including new cases proving the three kinds:
      a long blank wall reports `wall`, a gable slope course reports `roof`, and a gable end
      triangle or a solid terrace edge reports `fill`
- [x] `uv run pytest tests/test_lint_twins.py tests/test_api_techniques_depth.py` passes with no
      change to any expected count: the check counts exactly what it counted before
- [x] `uv run pytest tests/test_lint_sidecar.py tests/test_cli_lint.py` passes: `lint.json` keeps
      its schema and the text report still reads
- [x] `uv run pytest tests/test_reference_conventions.py` passes, with new K-rows asserting the
      flat-wall facts survive a rewrite: the threshold of nine, occlusion and not material, the
      three kinds, and that the fix has to be deterministic
- [x] `uv run baumeister reference --out docs/api-reference.md && uv run baumeister reference --check`
      succeeds and the file is committed
- [x] `uv run pyright` is clean and `uv run ruff check .` and `uv run ruff format --check .` pass

Manual:

- [ ] Nothing. Every claim in this phase is a command.

### Missions

- M1 · the flat-wall check says what it found
  class: specified · deterministic
  taste: med · difficulty: med
  writes: `src/baumeister/lint/checks.py`, `src/baumeister/lint/run.py`,
  `src/baumeister/lint/__init__.py`, `src/baumeister/reference/layout.py`
  (`WRITING_A_BLUEPRINT` only), `docs/api-reference.md` (regenerated),
  `tests/test_lint_checks.py`, `tests/test_reference_conventions.py`
  pattern: `src/baumeister/lint/checks.py:299` for a check that walks rooms and the grid together
  and converts at one seam; `src/baumeister/lint/checks.py:401` for `_climbed` as a structural
  classifier taking the registry; `tests/test_lint_checks.py:230` for the broken-and-sound twin
  table; `tests/test_reference_conventions.py:25` for a K-row that matches the fact and not the
  wording
  forbid: do not change `FLAT_WALL_RUN`, the courses read, the definition of depth, or any
  check's `count`; do not change `Check`, `Finding` or the `lint.json` schema; nothing under
  `src/baumeister/api/`
  stop: Phase 1 Automated criteria
  depends on: none

## Phase 2: the three off switches

Three techniques, three keyword parameters, three docstrings that now say what the technique does
to its neighbours. Second because it is the phase with the budget problem: `chimney` sits at 435 of
a 450-token per-entry ceiling, so this phase has to make room in the docstring it is adding to.

### Changes

#### `chimney(flue=)`

**File**: `src/baumeister/api/techniques/roof.py`
**Change**:

```python
@technique
def chimney(
    b: BuildContext,
    region: Region,
    materials: Materials,
    *,
    batter: int = 2,
    firebox: Direction | None = None,
    hearth: int | None = None,
    fire: str | BlockState | None = FIRE,
    flue: bool = True,
) -> Region:
```

`flue=False` skips the carve entirely, so the shaft above the firebox is solid to the pot. Nothing
else changes: the pot ring, the drip, the batter and the firebox are what they are today. The
docstring gains the fact and the consequence, in the author's reading order: a stack three or more
across gets a flue up the middle; the flue is open at the pot, so the firebox's own columns have
nothing over them and the build lint reports the room the firebox opens into as open to the sky;
`flue=False` builds the shaft solid.

To stay under the per-entry ceiling, the material-role sentence and the "run it at least three
courses over the ridge" sentence are tightened, and anything about why the technique is shaped this
way moves to the module docstring, which the reference prints only the first paragraph of.

#### `lean_to(plate=)`

**File**: `src/baumeister/api/techniques/roof.py`
**Change**:

```python
@technique
def lean_to(
    b: BuildContext,
    region: Region,
    materials: Materials,
    *,
    outward: Direction,
    depth: int = 3,
    overhang: int = 1,
    posts: Materials | None = None,
    plate: bool = True,
    ends: Materials | None = None,
) -> Region:
```

`plate` is read only when `posts` is given. The docstring says that `posts` lays a plate between
the posts at head height, that the wall, the skin, the plate and anything at the foot can close a
one-high pocket which the build derives as a storey and reports as sealed, unlit and unreachable
all at once, and that `plate=False` stands the posts alone.

#### `framed_opening(sill=)`

**File**: `src/baumeister/api/techniques/openings.py`
**Change**:

```python
@technique
def framed_opening(
    b: BuildContext,
    region: Region,
    materials: Materials,
    *,
    outward: Direction,
    glazing: Materials | None = GLAZING,
    shutters: Materials | None = None,
    sill: bool = True,
) -> Region:
```

`sill=False` writes no sill. The returned region still reports the box the call **may** have
written, which is what `tests/test_api_techniques.py` holds every technique to, so the return does
not shrink when the sill is off. The docstring says the sill is right for a window and for a front
door, where it makes a threshold step, and wrong in the middle of a room, and names `sill=False`
and `doorway` as the two answers for an interior opening. The `doorway` mention lands in Phase 3;
this phase writes the sentence without it and Phase 3 adds the pointer.

### Success criteria

Automated:

- [x] `uv run pytest tests/test_api_techniques_roof.py tests/test_api_techniques_openings.py`
      passes, including: `flue=False` leaves every cell of the shaft placed and `flue=True` leaves
      them air; a chimney with a firebox and `flue=False` lints clean on `roof_coverage` where the
      same chimney with `flue=True` does not; `plate=False` with `posts` writes the posts and no
      beam; a lean-to whose plate seals a pocket fires `sealed_rooms` and the same call with
      `plate=False` does not; `sill=False` leaves the course under the hole untouched
- [x] `uv run pytest tests/test_api_techniques.py` passes unchanged: every technique still writes
      only labelled cells, still returns the box it may have written, and the sheet still has
      exactly one row per registered technique
- [x] `uv run pytest tests/test_reference_prose.py` passes: each of `flue`, `plate` and `sill` is
      named in its own docstring
- [x] `uv run baumeister reference --out docs/api-reference.md && uv run baumeister reference --check`
      succeeds; this is the command that enforces the 450-token per-entry ceiling and the 24,000
      whole-file budget, and it is the criterion this phase is most likely to fail first
- [x] `git diff --stat -- fixtures/techniques.py tests/goldens/` prints nothing: every default
      preserves today's behaviour
- [x] `uv run pyright` is clean and `uv run ruff check .` and `uv run ruff format --check .` pass

Manual:

- [ ] Read the three regenerated entries in `docs/api-reference.md` end to end and confirm that an
      author who has never seen the source learns, from the entry alone, what the flue does to the
      lint, what the plate can enclose, and when a sill is wrong.

### Missions

- M2 · flue, plate and sill
  class: specified · deterministic
  taste: med · difficulty: med
  writes: `src/baumeister/api/techniques/roof.py`,
  `src/baumeister/api/techniques/openings.py`, `docs/api-reference.md` (regenerated),
  `tests/test_api_techniques_roof.py`, `tests/test_api_techniques_openings.py`
  pattern: `src/baumeister/api/techniques/roof.py:235` for `roof_trim`'s part switches and their
  docstring; `tests/test_api_techniques_depth.py:175` for a lint check shown to fire and then fall
  silent, which is the exact shape of the flue and plate tests; `src/baumeister/reference/budget.py`
  for why an entry is trimmed rather than the ceiling raised
  forbid: no change to any default, so every existing blueprint builds the same grid; no change to
  `fixtures/techniques.py`; nothing under `src/baumeister/lint/`; do not raise
  `ENTRY_BUDGET_TOKENS` or `BUDGET_TOKENS`
  stop: Phase 2 Automated criteria
  depends on: M1

## Phase 3: `doorway`, the primitive that cuts a hole

Third because it changes the author's import surface, and because its docstring is the one place
that should point at `framed_opening(sill=False)` as the dressed alternative, which Phase 2 has to
exist for.

### Changes

#### The primitive

**File**: `src/baumeister/api/openings.py`
**Change**:

```python
@primitive
def doorway(
    b: BuildContext,
    region: Region,
    materials: Materials | None = None,
    *,
    jambs: bool = True,
    lintel: bool = True,
) -> Region:
```

What it guarantees:

- **`region` is the hole**, one cell thick on x or z, and every cell of it is carved to air. That
  is the whole job when `materials` is left out, and it is the thing nothing in the vocabulary did.
- **The wall plane is the axis the region is thin on.** There is no `outward`: a doorway has no
  outside. A region thick on both axes is refused with `BadOpening`, the way `window_grid` already
  refuses one, and `_across` is the existing reader of that fact.
- **With `materials`**, a jamb one cell each side of the hole at every course of it, and a lintel
  one course above spanning the hole and both jambs, both from the `primary` role, oriented the way
  `framed_opening` orients them: a log jamb stands upright, a log lintel lays its grain along the
  opening. `jambs=False` and `lintel=False` switch each off.
- **Never a sill.** That is the whole point of the primitive, and the docstring says so and points
  at `framed_opening` for an opening that wants one.
- **Returns** the box from the hole out to the jambs and up to the lintel: everything the call may
  have written.

#### The shared orientation

**File**: `src/baumeister/api/materials.py`
**Change**: lift the orientation helper out of `api/techniques/openings.py` so both callers share
one arithmetic. Not exported on `baumeister.api`, so the reference's import surface is unchanged.

```python
def oriented(materials: MaterialSet, role: Role, key: str, value: str) -> MaterialSet:
    """One role of the set as a set of its own, with `key=value` written on every block of it
    that carries the property, so a primitive drawing from it writes the orientation."""
```

**File**: `src/baumeister/api/techniques/openings.py`
**Change**: `_oriented`, `_answering` and `_carried` are deleted and the calls go to
`materials.oriented`. `framed_opening`'s behaviour is unchanged, which the existing tests prove.

**File**: `src/baumeister/api/__init__.py`
**Change**: `doorway` joins the imports and `__all__`. The file's sort rule is constants, then
classes, then functions, so `doorway` lands between `door` and `dormer`;
`tests/test_api_surface.py` asserts it.

### Success criteria

Automated:

- [x] `uv run pytest tests/test_api_openings.py` passes, including: a doorway with no materials
      leaves the hole air and writes nothing else; a doorway through an `interior_wall` writes the
      jambs and lintel and nothing in the course below the hole; a region thick on both axes is
      refused with `BadOpening` and the message names the size; the returned region contains every
      cell the call wrote and nothing outside it
- [x] `uv run pytest tests/test_api_techniques_openings.py` passes unchanged after the orientation
      helper moves: `framed_opening` writes the same grid it wrote before
- [x] `uv run pytest tests/test_api_surface.py tests/test_api_registration.py` passes: `doorway` is
      registered, exported, and `__all__` is sorted
- [x] `uv run pytest tests/test_lint_raw.py` passes and a doorway's cells are labelled, so cutting
      a hole is no longer a raw-looking call
- [x] `uv run pytest tests/test_reference_prose.py tests/test_reference.py` passes: every parameter
      of `doorway` is named in its own docstring and the entry is under 450 estimated tokens
- [x] `uv run baumeister reference --out docs/api-reference.md && uv run baumeister reference --check`
      succeeds, and `doorway` appears under Openings in the Primitives chapter
- [x] `uv run pyright` is clean and `uv run ruff check .` and `uv run ruff format --check .` pass

Manual:

- [ ] Nothing. The sheet is a technique sheet and `doorway` is a primitive, so there is no picture
      to judge here.

### Missions

- M3 · the doorway primitive
  class: specified · deterministic
  taste: med · difficulty: med
  writes: `src/baumeister/api/openings.py`, `src/baumeister/api/materials.py`,
  `src/baumeister/api/techniques/openings.py` (the helper move and the `framed_opening`
  cross-reference only), `src/baumeister/api/__init__.py`, `docs/api-reference.md` (regenerated),
  `tests/test_api_openings.py`, `tests/test_api_surface.py`
  pattern: `src/baumeister/api/openings.py:100` for `door` as a sibling primitive with its own
  refusal; `src/baumeister/api/openings.py:134` for `_across` reading the thin axis;
  `src/baumeister/api/techniques/openings.py:124` for the jamb and lintel arithmetic and the
  orientation being written by the caller; `tests/test_api_openings.py` for the existing opening
  tests' shape
  forbid: no `outward` parameter; never write a sill; no change to `framed_opening`'s output grid;
  nothing under `src/baumeister/lint/` or `src/baumeister/reference/layout.py`
  stop: Phase 3 Automated criteria
  depends on: M2

## Phase 4: `RoofPlan`, the roof's own arithmetic

Last because it is the only phase that refactors code that already works, and it should land on a
tree that is otherwise finished.

### Changes

#### The value

**File**: `src/baumeister/api/roofs.py`
**Change**: a frozen dataclass holding the same skin the roof primitives compute, with four pure
constructors mirroring the four roof primitives and everything an author reads exposed as a
property or a method.

```python
@dataclass(frozen=True)
class RoofPlan:
    """Where a roof's cells land, worked out without building it.

    Same arithmetic the roof primitives use, so a plan and the roof it describes cannot disagree.
    """

    _footprint: Region
    _base: int
    _skin: Mapping[Column, Course]

    @classmethod
    def gable(
        cls, region: Region, *, pitch: int = 1, overhang: int = 1, ridge: Ridge | None = None
    ) -> RoofPlan: ...

    @classmethod
    def hip(cls, region: Region, *, pitch: int = 1, overhang: int = 1) -> RoofPlan: ...

    @classmethod
    def shed(
        cls,
        region: Region,
        *,
        fall: Direction = Direction.SOUTH,
        pitch: int = 1,
        overhang: int = 1,
    ) -> RoofPlan: ...

    @classmethod
    def flat(cls, region: Region, *, overhang: int = 1) -> RoofPlan: ...

    @property
    def region(self) -> Region:
        """The box the roof fills, which is the region the roof primitive hands back."""

    @property
    def eave_y(self) -> int:
        """The lowest course the skin tops out at."""

    @property
    def ridge_y(self) -> int:
        """The highest course the skin tops out at: the ridge of a gable, the peak of a hip,
        the high edge of a shed, the one course of a flat roof."""

    def skin_y(self, x: int, z: int) -> int | None:
        """The course the skin tops out at in that column, or None where the roof does not
        reach. The course a dormer face starts one above, and the course a chimney has to
        clear."""
```

Three invariants:

- **Every constructor refuses exactly as its primitive refuses**, with the same `BadRoof` message,
  because it runs the same `_pitched`, `_footprint` and `_spanned` guards. An author who asks the
  plan first gets the answer the build would have given, including the refusal.
- **Every stored field is private, and everything an author reads is a property or a method.** The
  reference renders classmethods, properties and documented methods and does not render dataclass
  fields, so a field would be state the author cannot look up. It also keeps `Course` and `Column`,
  which are internal, out of every printed signature.
- **The plan is the build.** The four roof primitives are refactored to build the plan and write
  from it, so there is one arithmetic with two readers and there is no second implementation to
  keep in step.

**File**: `src/baumeister/api/roofs.py`, the four primitives
**Change**: each takes the form `plan = RoofPlan.<family>(region, ...)`, writes `plan`'s skin, does
its `ends` fill where it has one, and returns `plan.region`. Signatures, returns and written grids
are unchanged, which the existing tests prove.

**File**: `src/baumeister/api/__init__.py`
**Change**: `RoofPlan` joins the imports and `__all__`.

**File**: `src/baumeister/reference/layout.py`
**Change**: `RoofPlan` joins `VALUES`, after `Ridge`, so it reads next to the enum its gable
constructor takes. Add nothing to `EXTRAS`: the class docstring and the rendered members carry it.

**File**: `src/baumeister/api/roofs.py`, the four docstrings
**Change**: one sentence each, pointing at the plan. The Conventions paragraph in
`reference/layout.py` that states the ridge arithmetic stays exactly as it is, because it is what
the `tests/test_reference_conventions.py` K2 rows hold and because an author still wants to know
the shape of the sum; it gains a clause saying the build will answer the same question directly.

### Success criteria

Automated:

- [x] `uv run pytest tests/test_api_roofs.py` passes, including the property that binds the plan to
      the build: for each of the four families, over a table of footprints, pitches and overhangs,
      build the roof into a grid and assert that for every column of `plan.region`,
      `plan.skin_y(x, z)` equals the highest placed course in that column, that `plan.eave_y` and
      `plan.ridge_y` are that set's minimum and maximum, and that `plan.region` equals the region
      the primitive returned
- [x] `uv run pytest tests/test_api_roofs.py -k refus` passes: for each guard (a pitch below one, a
      span under two, a negative overhang, a non-horizontal fall) the constructor and the primitive
      raise `BadRoof` with the same message
- [x] `uv run pytest tests/test_api_techniques_roof.py` passes unchanged: `dormer`, `chimney`,
      `lean_to` and `roof_trim` read the same skin out of the grid they read today
- [x] `uv run pytest tests/test_reference_prose.py tests/test_reference_conventions.py tests/test_api_surface.py`
      passes: every type in every printed signature resolves, the K2 ridge rows still match, and
      `__all__` is sorted
- [x] `uv run baumeister reference --out docs/api-reference.md && uv run baumeister reference --check`
      succeeds and the whole file is still under 24,000 estimated tokens
- [x] `git diff --stat -- tests/goldens/` prints nothing: no roof writes a different grid
- [x] `uv run pyright` is clean and `uv run ruff check .` and `uv run ruff format --check .` pass

Manual:

- [ ] Read the `RoofPlan` entry in the regenerated `docs/api-reference.md` and confirm an author
      can get from "I want a dormer" to a face base course without opening anything else.

### Missions

- M4 · the roof answers what it did
  class: specified · deterministic
  taste: med · difficulty: high
  writes: `src/baumeister/api/roofs.py`, `src/baumeister/api/__init__.py`,
  `src/baumeister/reference/layout.py` (the `VALUES` row and one Conventions clause only),
  `docs/api-reference.md` (regenerated), `tests/test_api_roofs.py`
  pattern: `src/baumeister/api/region.py:131` for a value built by named classmethod constructors;
  `src/baumeister/api/techniques/roof.py:82` for `Skin` as the same idea read out of the grid,
  which is the shape `RoofPlan` mirrors before the build; `src/baumeister/reference/render.py:258`
  for which members of a documented value are printed and which are not
  forbid: do not change any roof primitive's signature or return type; do not register `RoofPlan`
  or any of its constructors as a primitive or a technique; do not touch the K2 Conventions
  sentences that state the ridge arithmetic; nothing under `src/baumeister/lint/`
  stop: Phase 4 Automated criteria
  depends on: M3

## Validation Commands

In order, fastest first. The paste lane is **not run**: nothing in this plan touches the
finalizer, the registry, the schematic writer or delivery (DP9). If an implementer edits any of
those, `uv run pytest -m paste` becomes required, and because the fixture uses one shared Docker
compose project name it must not be run beside another worktree's lane. The assets lane is not run
either: nothing touches the asset cache or the version pin.

- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run pyright`
- `uv run pytest -m "not paste and not assets and not render"` (the fast suite; `not render` on top
  of the baseline because the render lane needs Node, `renderer/node_modules` and the asset cache;
  seconds, no container)
- `uv run pytest -m "not paste and not assets"` (the baseline, once, on buildbox where Node and the
  cache are present)
- `uv run pytest tests/test_lint_checks.py tests/test_lint_twins.py tests/test_lint_sidecar.py tests/test_cli_lint.py`
  (the changed check and everything that reads it)
- `uv run pytest tests/test_api_techniques_roof.py tests/test_api_techniques_openings.py tests/test_api_techniques.py`
  (the three off switches and the shared technique invariants)
- `uv run pytest tests/test_api_openings.py tests/test_api_roofs.py tests/test_api_surface.py tests/test_api_registration.py`
  (the new primitive, the roof plan, the import surface)
- `uv run pytest tests/test_reference.py tests/test_reference_prose.py tests/test_reference_conventions.py tests/test_cli_reference.py`
  (the reference, its prose conditions and its budget)
- `uv run baumeister reference --check` (the committed file is what the code makes; on a failure,
  `uv run baumeister reference --out docs/api-reference.md` and re-run. This is also the budget
  gate: it fails if any entry passes 450 estimated tokens or the file passes 24,000)
- `git diff --stat -- tests/goldens/ fixtures/techniques.py` (must print nothing: no default
  changed, so no golden and no sheet row moved)
- `uv run baumeister build fixtures/techniques.py --seed 1 --runs /tmp/p3-traps-sheet` (needs Node
  and the asset cache, present on buildbox; must leave `final.schem`, `events.jsonl`, `lint.json`,
  `views.json` and the default set under `iter_01/renders/`, and the sheet must build with no edit
  to the fixture)
- `uv run baumeister lint --run /tmp/p3-traps-sheet/<run>` (raw share 0.0 percent; every
  `flat_walls` finding now names a kind and a depth, which is the phase-1 change seen on a real
  build rather than on a fixture grid)

Never `uv run pytest` unqualified: it pulls in the paste lane and turns a seconds-long gate into a
multi-minute one on every phase, including the ones that cannot break it. No production build or
other expensive final-gate check is configured for this repo, so none is run; the sheet build and
the lint read above are the closest thing.

## Testing

**The lint change sits where every other lint change sits.** `tests/test_lint_checks.py` holds a
table of a broken grid and its sound twin per check, and asserts that the broken one fails exactly
one check and the sound one is clean. The kind classifier gets its own small table on top of that:
a grid, a run, and the kind it must report. Those are fixture grids built by hand in the test file,
not builds, so they are seconds and they are exact. `tests/test_lint_twins.py` and
`tests/test_api_techniques_depth.py` are the regression net for "the counts did not move": neither
is edited, and both must pass untouched.

**The three off switches are tested as lint going quiet.** `tests/test_api_techniques_depth.py:175`
is the prior art: build the thing, lint it, assert the check fires; build it with the new parameter,
lint it, assert the check is clean. That is the strongest possible statement of what each parameter
is for, because it is the sentence from the gate author's notes turned into an assertion. The
chimney pair is `roof_coverage`, the lean-to pair is `sealed_rooms` (and its two companions), and
the framed-opening pair is a cell-level assertion about the course under the hole, because no check
fires on a sill.

**`doorway` is tested as a primitive.** `tests/test_api_openings.py` already holds `door`, `window`
and `window_grid`: what each writes, what each refuses, what each returns. `doorway` joins it with
the same four questions, plus the one that is its whole reason for existing, that the course below
the hole is untouched.

**`RoofPlan` is tested against a real build, not against itself.** The refactor makes the plan and
the build one code path, which would make a test that compares them to each other vacuous. The test
that is not vacuous builds the roof into a grid and compares the plan to **the grid**: every column
of the plan's region, the highest placed course in it, against `skin_y`. That catches a change in
`_write`, in the `ends` fill or in the extent arithmetic, none of which the plan computes. The
refusal table is the second half: the constructor and the primitive have to refuse the same inputs
with the same message, or an author who asks first gets a different answer from an author who
builds first.

**The reference is tested by its own conditions, and the new facts get K-rows.**
`tests/test_reference_conventions.py` exists because the first author handed the reference spent
four probe builds recovering things the library knew and did not say. The flat-wall facts are the
most expensive example of that in the project's history, and they go in as rows that match the fact
and not the wording, so a later tidy-up of the paragraph cannot quietly delete the threshold or the
occlusion rule.

## Migration notes

None. Every parameter added in this plan defaults to today's behaviour, no primitive's signature or
return type changes, and `lint.json` keeps its schema: only the text inside a finding's `detail`
field is different, and that field is already documented as free prose a reader acts on. No
blueprint, no fixture, no golden and no sidecar consumer has to change. `fixtures/cottage.py`, the
frozen gate cottage, builds and lints identically after all four phases, which is worth checking
once by hand (see below) because it is the one build in the tree that the six traps were found in.

## Manual test steps

1. Build the frozen gate cottage: `uv run baumeister build fixtures/cottage.py --seed 1 --runs /tmp/p3-traps-gate`.
   It must still produce 1800 cells and lint nine of nine clean at 0.0 percent raw. Nothing in this
   plan should move it, and if it moved, a default changed and something in Phase 2 is wrong.
2. Run `uv run baumeister lint --run /tmp/p3-traps-gate/<run> --limit 0` on a deliberately broken
   copy of that blueprint with the `weather` moss strips deleted, and read the `flat_walls` block.
   Every line must name a side, a kind and a depth, and the roof courses must read `roof` while the
   wall bands read `wall`. This is the whole point of Phase 1 and it is the only way to see it on a
   real building.
3. Read the regenerated `docs/api-reference.md` diff in the pull request. It is the prompt a P4
   author reads, so it is the product surface this addendum ships. Check the three changed
   technique entries, the new `doorway` entry, the new `RoofPlan` value and the flat-wall
   paragraphs, and confirm the header line still reports the file under the 24,000 budget.

## Status notes

- 2026-09-21 Written non-interactively as the plan phase of the `p3-fix-traps` Factory run, and
  approved after one pass under the run's auto-approval rule. Every question the procedure would
  have asked a human is settled in "Decisions made during planning" (DP1 to DP11); the one place
  this plan does not do what an input literally said, the `sill=None` spelling, is in "Deviations
  from the decisions doc" with the reason and the one-line reversal.
- 2026-09-21 Implemented non-interactively as the implement phase of the same run, in the
  worktree on `feat/p3-fix-traps`, five commits. Every Automated criterion of all four phases
  passed and is checked off above; the Manual lines are left for a human. Four adaptations are
  recorded in the run's verdict and repeated here because they change what a reader will find:
  the orientation helper is in a new `api/orientation.py` rather than in `api/materials.py`,
  because `tests/test_api_materials.py` holds that module to never reaching for the registry;
  a roof face is a run **mostly** of stairs and slabs rather than one made of nothing else,
  because the gate cottage's own weathered eave read as fill under the every-cell rule;
  `doorway` reads the wall it is cut in off the blocks beside the hole when the hole is one
  cell across both ways, which is what a plain door-sized opening is and which the region
  cannot answer; and `fixtures/cottage.py` was reformatted by `ruff format`, which it had
  needed since before this run, with the build proved identical at 1800 cells and nine of nine
  clean.
