---
type: plan
title: P3 addendum two, reserve on every technique that runs along a face
date: 2026-09-21
status: approved
work-order: docs/work/p3.md, addendum after step 13
phase: P3
upstream:
  - docs/validations/2026-09-20-p3-s13-gate.md (the specification; the gate author's own words, verbatim)
  - docs/decisions/2026-09-20-p3-building-api.md (D3, D6, D7, D8, D11, D13, D16; "What the gate named")
  - docs/work/p3.md (step 13, the Results section, the Ledger)
  - the operator's launch note for p3-fix-reserve
  - docs/plans/2026-09-21-p3-fix-traps-addendum-one.md (the addendum that landed first, c7495c9)
tags: [plan, building-api, techniques, reference]
---

# Plan: P3 addendum two, reserve on every technique that runs along a face

A technique that runs along a face runs across whatever is already in that face. The gate cottage's
plinth ring runs straight through the front threshold, so the door opens into stone; its author cut
that back with a one-cell box of air, twice, with magic numbers kept in step with the door by hand.
`window_row` already has the right idea in `reserve=`, and it is the only technique that has it, and
it takes one bay where a real wall has several. This addendum designs the parameter once, gives it
the same name, the same shape and the same rule on all five techniques that run along a face or
around a building, and stops `window_row` and `wall_relief` from silently dropping a stretch of wall
that is too short to hold what was asked for.

Afterwards an author writes `DOOR_BAY` once and hands it to `plinth`, `apron`, `quoins` and
`window_row` alike, gets a plinth that stops at the threshold and starts again past it, a north wall
with a woodstore in the middle and a window each side of it from one `window_row` call, and a
refusal, not a picture, when a bay leaves a stretch that cannot hold a window.

**Sources**:

- `docs/validations/2026-09-20-p3-s13-gate.md`: **the specification**. The author's words on
  `plinth`, `apron`, `window_row(reserve=)`, the silent drop and "reserve everywhere, as a list"
  are in "Where a technique did almost, but not quite" and "The three things I would most want".
  Where this plan and that document disagree about what happened, that document wins.
- The operator's launch note for `p3-fix-reserve`: **binding**. It fixes the five techniques, the
  one-shape-one-name rule, the write set, the D8 constraint on the silent-drop answer, and the gate
  cottage as the verification that matters more than any test.
- `docs/decisions/2026-09-20-p3-building-api.md`: **binding**. D8 fixes what a primitive returns,
  D6 and D16 what a registered function looks like, D11 that the reference is generated, D13 how
  techniques are tested and that the sheet is the inspectable artifact. Its "What the gate named"
  section is where the owner ruled this rework its own run.
- `docs/plans/2026-09-21-p3-fix-traps-addendum-one.md`: prior art for the shape of an addendum,
  and the source of the "beside the call" pattern (`RoofPlan`) the launch note points at.

## Current state

**`window_row` takes one bay and drops short runs in silence.**
`src/baumeister/api/techniques/openings.py:186` declares `reserve: Region | None = None`; `_runs`
at `:227` cuts the band into at most two runs, before and after the one bay, and refuses only a bay
whose plane is not this wall's. Each run is laid out by `offsets` (`src/baumeister/api/openings.py:256`),
which returns an empty tuple when the run is shorter than `width + 2 * (margin + 1)`, and nothing
reads that as a problem: `:215` refuses only when **no** run produced a hole. The docstring says
"A band that holds no opening in any run is refused rather than left blank", which is true and is
exactly the gap: a band whose second run holds nothing is left blank in that run, and the return
value is a tuple of holes the author would have to count against an expectation the call never
knew. The Conventions chapter of the reference promises "Nothing is silently skipped and nothing
is approximated" (`src/baumeister/reference/layout.py:321`); this is the one place the library
breaks that promise.

**Four techniques have no way to keep a bay clear.** `wall_relief` (`depth.py:59`) writes a band
or a panel at every position of the face and the docstring's own advice is "hand it a face that
stops short of them", which works for an opening at one end and not for one in the middle.
`quoins` (`depth.py:118`) writes the corner and its reach at every course. `plinth` (`depth.py:155`)
writes each ring through `walls` on a one-course region (`:183`, `:187`), so it cannot leave a
notch. `apron` (`ground.py:44`) writes the turf ring through `walls` (`:106`) and the path through
`floor` (`:108`).

**The gate cottage carries the workaround.** `fixtures/cottage.py:131` and `:132` are the two
`box(..., "air")` calls that carve the plinth ring and drip back at the door and at the woodstore
mouth; `:154` is the pair of hand-placed `framed_opening` calls on the north wall, "the one place
in the build where I wrote positions a technique should have spaced for me." The file is frozen:
the launch note says a fix that changes it invalidates the gate. Measured in the checkout today,
twice, at `--seed 1`:

| what | value |
|---|---|
| placed cells | 1800 |
| lint | 9 of 9 clean, 0 findings |
| raw share | 0.0 percent |
| `final.schem` md5 | `ceb0627ffe1f6dc27ed4c65fd8e16f89` |
| `events.jsonl` md5 | `da0d523013d4a6c1aa627fb472e05b2d` |

The build is byte-deterministic at a fixed seed (two runs, identical checksums). Both numbers are
this plan's regression stake. Without `--seed` the seed is random and the checksums differ run to
run, so every comparison below passes `--seed 1`.

**How draw order reaches the checksum.** `walls`, `floor` and `box` all go through `_written`
(`src/baumeister/api/massing.py:207`), which walks `region.cells()` in y, then z, then x, and draws
one pick from `b.rng` per kept cell. Any rewrite of the plinth or apron ring that walks the cells
in another order draws the cottage's cobblestone variants in another order, and every later
`weather` and `scatter` draw moves with them. The cottage would still be 1800 cells and still lint
clean, and its renders would be a different building. So the ring rewrite in Phase 2 must walk the
same order.

**The sheet.** `fixtures/techniques.py:381` is the plinth row, `based`, with `nothing` prepared on
either box. `fixtures/techniques.py:204` is `south_door`, which the `window_row` row already uses
to put the same door on both boxes before the technique runs.

**The reference.** `SHARED_PARAMETERS` (`layout.py:47`) names the five parameters explained once
in Conventions; the prose test `tests/test_reference_prose.py` requires every other parameter to be
named in its own docstring. `tests/test_reference_conventions.py:132` pins the K-row count at 13.
Budget: 38 entries, 21,910 of 24,000 estimated tokens; per entry, against a 450 cap, `apron` 433,
`wall_relief` 408, `window_row` 368, `plinth` 256, `quoins` 231. `apron` has 17 characters of
room, so its docstring cannot grow without giving something up.

**The shared-invariant table.** `tests/test_api_techniques.py:121` already calls `window_row` with
`reserve=BAY`, a single `Region`; the cottage does the same at `fixtures/cottage.py:143`. Both are
the one-bay spelling and both must keep working unchanged.

## End state

- Five techniques take `reserve: Region | Sequence[Region] | None = None`, spelled identically:
  `window_row`, `wall_relief`, `quoins`, `plinth`, `apron`. A single `Region` still works.
- One rule, stated once in the reference's Conventions under **`reserve`** and honoured three ways:
  a technique writes nothing inside a bay; one that stands outside the walls (`plinth`, `apron`)
  writes nothing in the ground in front of a bay; one that lays things out along a run
  (`window_row`, `wall_relief`) cuts the run at every bay and lays out each stretch on its own.
- A stretch too short to hold one opening or one band is **refused**, naming the stretch, the bay
  beside it and the two ways out. The refusal says how to leave a stretch blank on purpose: grow
  the bay to the wall's end.
- A bay that stands in none of the walls a call is dressing is refused, on all five, with one
  message shape.
- `fixtures/cottage.py` is untouched and, built at `--seed 1`, produces the same `final.schem`
  checksum, 1800 cells, nine of nine clean, 0.0 percent raw. `fixtures/cottage_early.py` builds.
- The sheet's plinth row shows a plinth stopping at a door's bay.
- `uv run baumeister reference --check` passes under 24,000 tokens with no entry over 450.
- `uv run pytest -m "not paste and not assets"` passes, `ruff` and `pyright` are clean.

## Not doing

- **Editing `fixtures/cottage.py`.** The gate cottage is frozen; the launch note makes an unchanged
  rebuild the verification that matters most. Its two `box` carves and two hand-placed north
  windows stay as the record of what this addendum fixes. A P4 author gets the fix; the P3 gate
  artifact does not move.
- **A mask on `b`** (a `with b.reserved(bays):` context that makes `set_block` skip cells). It
  would give every primitive a reserve for free and preserve draw order trivially, and it is the
  wrong seam: `src/baumeister/blueprint.py` is outside the write set, D16 says `b` gains only what
  a function needs to write through it, and a write that silently does nothing inside a region the
  author cannot see from the call is the quiet failure the Conventions chapter forbids.
- **A richer report beside the call** (a `RowPlan` value the way `RoofPlan` answers a roof). The
  launch note allows it; DP2 below chooses a refusal instead and says why. Nothing stops a later
  step adding a pure planner if an author asks for one.
- **`reserve` on `lean_to`, `dormer`, `roof_trim`, `chimney`, `light_rhythm`, `furnish`, `hearth`,
  `stairwell`, `weather`, `framed_opening`.** None runs along a face across things already in it.
  The gate author named five; five is the scope.
- **Bays that read courses on `window_row` and `wall_relief`.** A bay cuts the run at its columns
  whatever its height, as `window_row` does today. See DP4.
- **Roofs that meet, thatch, a step primitive, a bracket technique, the raw counter seeing a
  carve.** All named by the gate author; none is this addendum. The carve blindness is carried to
  P5 in the decisions doc.
- **`docs/work/p3.md`.** Outside the write set. The addendum row and the Ledger line are the
  orchestrator's after this lands.

## Approach

Two vertical phases, each leaving the tree green and the reference regenerated, plus one small
mission that can run beside the first: the regression net for the gate cottage, written before
anything moves.

**Phase 1 states the rule once and applies it to the technique that already had half of it.** A new
module inside the techniques package, `bays.py`, holds what `reserve` means: how a bay is spelled,
which wall it stands in, how a run is cut into stretches around several bays, which ground columns
lie in front of a bay, and a ring writer that leaves those columns out. `window_row` moves onto it
and gains several bays and the strict stretch rule. The reference's Conventions chapter explains
**`reserve`** once, and `SHARED_PARAMETERS` grows by one so every docstring can rely on it.

**Phase 2 applies the same rule to the other four.** `wall_relief` cuts its run the way `window_row`
does. `quoins` skips a cell inside a bay. `plinth` and `apron` write their rings through the ring
writer, cell by cell in the order `walls` walks, so the gate cottage's draw sequence is unchanged
to the byte. The sheet's plinth row gains a door and reserves it.

The seams, in the vocabulary of `docs/glossary.md` and `docs/03-architecture.md`:

- **`baumeister.api.techniques`** is the module touched, and the interface every author sees. The
  package docstring already says `Face` is "the arithmetic, stated once and shared" for the four
  walls; `bays.py` is the same move for the other idea five techniques share. It is a new file
  inside an existing seam, not a new seam: nothing outside the package imports it, `baumeister.api`
  exports nothing from it, and the reference never prints it. Putting the arithmetic beside `Face`
  in `openings.py` was the alternative; it was rejected because `ground.py` and `depth.py` would
  then import "openings" for something that is not about openings, and because the ring writer is
  a writer and `openings.py` holds none.
- **`baumeister.reference`** keeps its interface. One tuple entry and one Conventions bullet in
  `layout.py`, which is the one file hand-written reference prose lives in. No change to
  `render.py`.
- **`baumeister.api`'s import surface** does not change. No new export, no new value in `VALUES`:
  the annotation `Region | Sequence[Region] | None` is made of names the reference already
  documents (`Region`) or the prose test already accepts (`Sequence`, from typing). An alias such
  as `Bays` would have to be exported, added to `VALUES` and given an `ALIASES` sentence, to say
  less than the annotation says on its own.
- **Nothing under `src/baumeister/finalize/`, `registry/`, `schematic/` or `delivery.py`.** Every
  block a reserved technique writes is a block it wrote before, in fewer places. The paste lane is
  therefore not run, and the omission is stated in Validation Commands.

Patterns to follow: `Face.of(region, outward, refuse, what)` in `techniques/openings.py:64` for a
shared helper that raises the calling module's own error; `_runs` at `:227` for the cut-into-runs
arithmetic this generalises; `quoins`' cell-by-cell writes under its own label in `depth.py:118`
for a technique that writes what no primitive names; `_written` in `massing.py:207` for the walk
order the ring writer must keep; `tests/test_api_techniques_openings.py:365` for a reserve test that
computes the expected cells without `Face`; `tests/test_lint_cottage_early.py` for a fixture linted
in the fast lane; `tests/test_reference_conventions.py` K13 rows for a fact pinned by pattern.

## Deviations from the decisions doc

**None from `docs/decisions/2026-09-20-p3-building-api.md`.** Two places look like deviations and
are not:

- **D8** says every primitive takes and returns a `Region`. `window_row` already returns
  `tuple[Region, ...]`, one hole per opening, since step 10; the Conventions chapter records
  `window_grid` as the exception and `window_row` mirrors it. This plan does not change any return
  type, and the answer to the silent drop is a refusal, not a richer return (DP2), which is the
  constraint the launch note put on it.
- **D13** says `fixtures/techniques.py` shows every registered technique, one row each. Phase 2
  changes what the plinth row prepares and reserves; it adds no row and reorders none.

**None from the launch note.** The note asks for `reserve` on the four, `window_row` widened to
several bays, one shape and one name, a decided answer to the silent drop that is not a changed
return, an unchanged gate cottage, and the write set held. Every one is planned as written. The
note's "apron does the same to a path" is read as: the turf ring is laid across ground the author
wanted for something of their own, and the fix is that `apron` keeps the ground in front of a bay
clear of turf and of its own path. DP5 says what that leaves under it.

## Decisions made during planning

This plan was written non-interactively. These are the calls made on the user's behalf.

- **DP1. The annotation is `Region | Sequence[Region] | None = None`, spelled the same on all five,
  and no alias.** A single `Region` is the one-bay spelling, so the cottage's and the invariant
  table's existing calls do not change. The union reads on its own in a signature; an alias would
  need an export, a `VALUES` row and an `ALIASES` sentence to say the same thing one lookup away.
- **DP2. A stretch that cannot hold one opening or one band is refused.** The launch note allowed a
  report beside the call; a refusal is chosen because the Conventions chapter already promises
  "nothing is silently skipped and nothing is approximated" and the gate author called the refusals
  "the best part of the API". A blank stretch is still expressible, explicitly: grow the bay to the
  wall's end, and there is no stretch to refuse. The refusal names the stretch's positions, the bay
  beside it, the shape that did not fit, and both ways out. The same rule holds for `wall_relief`,
  because one rule on two techniques is the point of the addendum.
- **DP3. Three honourings, one rule.** "A technique writes nothing inside a bay" is literal for
  `quoins`, whose cells are in the wall. `plinth` and `apron` never write inside a wall, so for them
  the rule is the ground in front of the bay: every column between the bay and the open air, at
  every course the technique writes. `window_row` and `wall_relief` lay things out, so for them the
  rule is the run cut at the bay's columns and each stretch laid out on its own. The Conventions
  bullet says all three in four sentences.
- **DP4. A bay reads as columns on `window_row`, `wall_relief`, `plinth` and `apron`, and as cells
  on `quoins`.** A bay is a vertical division of a facade; a threshold is open from the ground up
  whatever the door's height; a run is cut whatever the band's courses, which is what `window_row`
  does today and what the cottage relies on. `quoins` is the one technique whose work continues
  above and below an opening on the same column (the teeth above a lintel and below a sill), so it
  reads the bay as the box it is. This is the least surprising reading of each, and it is stated
  in each docstring.
- **DP5. `apron` reserves the turf course and the path, never the subsoil.** A bay is a thing that
  stands on the ground, not a hole in it; leaving the subsoil out would float whatever the author
  puts there and fire `floating_blocks` on the next lint. The docstring says the subsoil is laid
  regardless.
- **DP6. Every bay must stand in a wall the call is dressing, or it is refused.** `window_row`
  already refuses a bay in another plane, and that refusal caught the gate author's first mistake.
  The check is the same on all five: the bay's span on a wall's thin axis contains that wall's
  plane. For a face it is one wall; for a region it is any of four. A bay that stands in a wall but
  touches nothing the technique would have written is not refused, because nothing was in the way
  and a refusal here is about something being impossible.
- **DP7. `plinth` and `apron` write their rings cell by cell under their own names.** A ring with a
  notch is not a thing `walls` draws. The ring writer walks the one-course ring region in
  `region.cells()` order and draws one pick per written cell, which is exactly what `walls` does,
  so a call with no bays produces the same grid and the same draw sequence as before. What changes
  is the label on those cells: `plinth` and `apron` instead of `walls` and `floor`. The raw share
  does not care which label a cell carries, only that it has one, and the package rule already
  says a technique writing what no primitive names writes under its own name.
- **DP8. `bays.py` is a new module inside the techniques package.** Reasoned under Approach.
- **DP9. The sheet's plinth row gains the door and reserves it.** The sheet is the inspectable
  artifact and this is the gate's own picture: a plinth that stops at the threshold. The
  `window_row` row keeps its one bay: a 13-wide box cannot hold two bays and a window in every
  stretch, and a refusal is not a picture.
- **DP10. The gate cottage gets a fast-lane test.** `tests/test_lint_cottage.py` pins the frozen
  file at 1800 placed cells, nine checks clean and a raw share of zero at the golden seed, built the
  way `tests/test_lint_cottage_early.py` builds the early cottage. It is written first so every
  later phase runs against it. The byte checksum stays a CLI check in Validation Commands, because
  the test lane builds the grid and never writes a schematic.
- **DP11. The paste lane is not run.** Reasoned under Approach; stated in Validation Commands.
- **DP12. `docs/work/p3.md` is not changed by this plan.** Outside the write set.

## Phase 1: bays, stated once, and `window_row` with several

The rule and the arithmetic land in one place, the technique that already had a `reserve` moves
onto it, and the reference explains the parameter before the other four take it. The cottage
regression net is written in this phase, before anything else moves, so Phase 2 is held against it.

### Changes

#### The regression net for the gate cottage

**File**: `tests/test_lint_cottage.py` (new)
**Change**: the frozen gate cottage built through `fixture_grid("cottage")` at the golden seed;
three assertions, each its own test: the grid holds exactly 1800 placed cells; every one of the
nine checks reports a count of zero; `raw_share(grid.events, grid)` reports zero raw cells of 1800.
Modelled on `tests/test_lint_cottage_early.py`, which names no cell.

#### What a bay means

**File**: `src/baumeister/api/techniques/bays.py` (new)
**Change**: the arithmetic five techniques share, and the ring writer two of them use. Module
docstring in the package's voice: what `reserve` is, the three honourings, why a ring is written
here and not through `walls`, why the walk order matters. Every function takes the calling
module's error type where it can refuse, the way `Face.of` does.

```python
def bays(reserve: Region | Sequence[Region] | None) -> tuple[Region, ...]:
    """One bay, several, or none, as a tuple; a single Region is the one-bay spelling."""


def sides_of(region: Region, bay: Region) -> tuple[Direction, ...]:
    """The horizontal faces of `region` whose plane the bay stands in, clockwise from north.

    Empty when the bay stands in none of them. A face region is its own wall, so for one the
    answer is that wall or nothing.
    """


def in_walls(region: Region, bay: Region, refuse: type[ApiError], what: str) -> None:
    """Refuses a bay that stands in none of the region's walls, naming the bay, the region's
    planes and the fix: reserve the opening's own cells in the wall being dressed."""


def stretches(face: Face, reserved: tuple[Region, ...]) -> tuple[tuple[int, int], ...]:
    """The maximal runs of positions along the face covered by no bay, low to high.

    Bays may overlap or touch; the run is cut wherever any of them stands. A bay grown to the
    wall's end leaves no stretch on that side.
    """


def shadow(region: Region, reserved: tuple[Region, ...]) -> frozenset[tuple[int, int]]:
    """The ground columns (x, z) in front of every bay: outward of the wall it stands in, across
    the bay's span along that wall, as far out as any ring could reach."""


def ring(
    b: BuildContext,
    region: Region,
    wide: int,
    y: int,
    palette: MaterialSet,
    role: Role,
    shadowed: frozenset[tuple[int, int]],
) -> None:
    """A one-course ring `wide` cells outside `region` at `y`, written cell by cell in the order
    `walls` walks it, one pick per written cell, leaving every shadowed column unwritten."""
```

Invariants the implementer holds, each with a test:

- `stretches` on a face with no bays is the whole span; with one bay it is what `_runs` returns
  today for the same inputs, so `window_row` with one bay lays out exactly as before.
- `ring` with an empty shadow writes the same cells, in the same order, with the same picks as
  `walls(b, ring_region, palette, thickness=wide, role=role)` at the same seed. This is the
  invariant that keeps the gate cottage's checksum.
- `shadow` for a bay in the south wall of a region is every `(x, z)` with `x` in the bay's x span
  and `z > region.max.z`; the four walls by symmetry; a bay in a corner casts both.

#### `window_row` with several bays and the strict stretch rule

**File**: `src/baumeister/api/techniques/openings.py`
**Change**: `reserve: Region | Sequence[Region] | None = None`; `_runs` is deleted and its two
callers become `bays`, `in_walls` and `stretches`. Every stretch is laid out by `offsets` as today;
a stretch whose `offsets` is empty is refused on the spot:

```python
raise BadOpening(
    f"the {length}-cell run from {face.along} = {start} to {end}{beside} holds no {width} by "
    f"{region.height} framed opening with a gap of {gap} and a margin of {margin}; grow the bay "
    f"to the wall's end to leave the run blank, or narrow the opening, the gap or the margin"
)
```

where `beside` names the bay the stretch borders ("west of the bay (3, 2, 1) at (5, 2, 10)") or is
empty for a band with no bays. The existing refusal for a band that holds no opening at all stays
for the case where the bays cover the whole band. Docstring: the first line becomes "One row of
framed openings spaced along a face, with bays kept clear for a door or an outshot"; the `reserve`
sentence says one bay or a list, that the band is cut at every bay and each stretch centred on its
own, that a stretch too short for one opening is refused rather than left blank, and how to leave
one blank on purpose. The module docstring's last paragraph is updated to say several bays.

#### The reference explains `reserve` once

**File**: `src/baumeister/reference/layout.py`
**Change**: `"reserve"` joins `SHARED_PARAMETERS`; the Conventions list heading becomes **Six
parameter names mean the same thing everywhere**; a new bullet, last in the list, carries the whole
rule. The load-bearing phrases the K14 rows pin, which the implementer keeps verbatim:

- "`reserve` takes one bay or a list of them"
- "writes nothing inside a bay"
- "nothing in the ground in front of a bay"
- "cuts the run at every bay"
- "too short to hold one opening or one band is refused"
- "grow the bay to the wall's end"

The bullet names the five techniques, says a bay is a `Region` and that an opening's region grown
a cell each side is the usual one so its frame is clear too, that a bay must stand in a wall the
call is dressing or it is refused, and the three honourings in DP3's order.

**File**: `tests/test_reference_conventions.py`
**Change**: six K14 rows, one per phrase above, and the count at `:132` becomes `range(1, 15)`.

**File**: `docs/api-reference.md`
**Change**: regenerated with `uv run baumeister reference --out docs/api-reference.md`.

### Success criteria

Automated:

- [x] `uv run pytest tests/test_lint_cottage.py` passes: 1800 cells, nine clean, zero raw
- [x] `uv run pytest tests/test_api_techniques_openings.py` passes, including new cases: the
      author's north wall (band `(0, 2, 0)` to `(12, 3, 0)`, one bay `(4, 1, 0)` to `(8, 4, 0)`,
      `width=2, margin=0`) yields exactly two holes at x 1..2 and x 10..11 and nothing in x 4..8;
      two bays in one band yield three stretches each centred on its own; a single `Region` and a
      one-element list give the same holes; the same band at the default width and margin is
      refused and the message names the 4-cell run, the bay and "grow the bay to the wall's end";
      a bay grown to the wall's end leaves no stretch on that side and is not refused; a bay not in
      the wall is refused with the existing wording; every existing case passes unchanged
- [x] `uv run pytest tests/test_api_techniques.py` passes with the `reserve=BAY` case untouched
- [x] `uv run pytest tests/test_reference.py tests/test_reference_prose.py tests/test_reference_conventions.py tests/test_cli_reference.py`
      passes, K14 rows included
- [x] `uv run baumeister reference --check` passes; `window_row`'s entry is under 450 tokens
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright` clean
- [x] `uv run baumeister build fixtures/cottage.py --seed 1 --runs /tmp/p3-reserve-p1` prints
      `9 clean; raw 0.0% of 1800 cells` and `md5sum <run>/final.schem` is
      `ceb0627ffe1f6dc27ed4c65fd8e16f89`

Manual:

- [ ] Read the **`reserve`** bullet in the regenerated Conventions chapter as a P4 author would:
      one bay or several, what is kept clear, what happens to a short stretch, how to leave one
      blank.

### Missions

- M1 · the gate cottage's regression net
  class: specified · deterministic
  taste: low · difficulty: low
  writes: `tests/test_lint_cottage.py`
  pattern: `tests/test_lint_cottage_early.py`; `tests/test_lint_raw.py:59` for `raw_share`
  forbid: `fixtures/cottage.py`; anything under `src/`
  stop: the first Automated criterion of Phase 1
  depends on: none

- M2 · bays stated once, `window_row` with several, the reference
  class: specified · deterministic
  taste: med · difficulty: med
  writes: `src/baumeister/api/techniques/bays.py`, `src/baumeister/api/techniques/openings.py`,
  `src/baumeister/reference/layout.py`, `docs/api-reference.md` (regenerated),
  `tests/test_api_techniques_openings.py`, `tests/test_reference_conventions.py`, a new
  `tests/test_api_techniques_bays.py` for the module's own invariants
  pattern: `src/baumeister/api/techniques/openings.py:64` (`Face.of`) and `:227` (`_runs`);
  `src/baumeister/api/massing.py:207` for the walk order `ring` keeps;
  `tests/test_api_techniques_openings.py:365` for a reserve test
  forbid: `fixtures/cottage.py`; `depth.py`, `ground.py`, `fixtures/techniques.py` (Phase 2);
  no export from `baumeister.api`; no new value in `VALUES`; nothing under `src/baumeister/finalize/`,
  `registry/`, `schematic/` or `delivery.py`
  stop: Phase 1 Automated criteria
  depends on: none (M1 and M2 have disjoint write sets and run side by side)

## Phase 2: reserve on the other four

The same parameter, the same rule, on `wall_relief`, `quoins`, `plinth` and `apron`, with the sheet
showing the plinth's version. Comes second because every one of the four reads `bays.py` and the
Conventions bullet that Phase 1 wrote.

### Changes

#### `wall_relief` cuts its run the way `window_row` does

**File**: `src/baumeister/api/techniques/depth.py`
**Change**: `reserve: Region | Sequence[Region] | None = None`. The face's run is cut with
`stretches`; each stretch is laid out by `offsets` on its own length; a stretch with no band is
refused with the `window_row` shape of message ("grow the bay to the face's end to leave the run
blank, or narrow the band, the pitch or the margin"). A position inside a bay is written nowhere:
no band, no panel, at any course. The docstring's sentence "Dress the wall before cutting its
openings, or hand it a face that stops short of them, because a band or a panel overwrites what is
in its way" is **replaced** by the `reserve` sentence, which is the same advice made into a
parameter; this is what keeps the entry under 450. Return value unchanged.

#### `quoins` skips a cell inside a bay

**File**: `src/baumeister/api/techniques/depth.py`
**Change**: `reserve: Region | Sequence[Region] | None = None`; every bay checked with `in_walls`
against the region; a quoin cell that lies inside any bay is not written, and the teeth carry on
above and below it. Docstring gains one sentence saying so. Return value unchanged.

#### `plinth` stops at the threshold

**File**: `src/baumeister/api/techniques/depth.py`
**Change**: `reserve: Region | Sequence[Region] | None = None`; each ring and the drip are written
through `bays.ring` with `shadow(region, reserved)`, in place of `walls` at `:183` and `:187`. The
returned box is unchanged. Docstring gains: `reserve` is the bays to keep clear, the door's region
grown a cell each side is the usual one, every ring and the drip stop at the ground in front of a
bay and start again past it, so the threshold is open and nothing has to be cut back afterwards.
The module docstring's paragraphs on the plinth and on what writes through `walls` are corrected:
the plinth writes its rings under its own name, and why.

#### `apron` keeps the ground in front of a bay

**File**: `src/baumeister/api/techniques/ground.py`
**Change**: `reserve: Region | Sequence[Region] | None = None`; the turf ring is written through
`bays.ring` in place of `walls` at `:106`; the path's cells are written one by one in
`strip.cells()` order from the `trim` role, skipping shadowed columns, in place of `floor` at
`:108`; the subsoil stays `box` at `:104` and is never reserved. Return value unchanged. Docstring:
`reserve` keeps the turf and the path off the ground in front of a bay, for a threshold stone or a
floor of your own, and the subsoil is laid under it regardless so nothing floats. To make room the
final paragraph is shortened to two sentences that keep the K8 fact ("1024 over the longest side",
"terrain included", ground costs detail in every view); the implementer measures the entry and it
must sit under 450. The module docstring's last paragraph is corrected to match.

#### The sheet's plinth row

**File**: `fixtures/techniques.py`
**Change**: row 4 becomes `_row(4, "plinth", south_door, based)`, and `based` reserves the door's
bay, the same three-wide bay `row_of_windows` computes, grown to the door's two courses. The
module docstring's "What to check" sentence for the plinth becomes: two pale stepped courses proud
of the wall on all four sides with a grey slab drip on the upper step, cut back at the door's bay
on both steps and the drip so the threshold is open, and nothing inside the box moved.

### Success criteria

Automated:

- [x] `uv run pytest tests/test_api_techniques_depth.py` passes, including new cases: a relief with
      one bay in the middle of the long face writes nothing at the bay's positions at any course,
      lays out each stretch on its own, and the lint check still falls silent on all four faces; a
      relief whose bay leaves a stretch with no band is refused naming the stretch; quoins with a
      bay grown around a corner-adjacent hole write no cell inside the bay and every quoin cell
      above and below it; a plinth with a door bay writes exactly `ring_of(...)` per course minus
      the bay's shadow columns, on every ring and on the drip, and its cells carry the label
      `plinth`; a plinth with no bays writes exactly the cells the existing test expects; a bay in
      no wall is refused by all three with the shared wording
- [x] `uv run pytest tests/test_api_techniques_ground.py` passes, including new cases: an apron
      with a bay in the south wall writes no turf and no path in the bay's shadow at the turf
      course and the full subsoil under it; labels are `{"box", "apron"}`
- [x] `uv run pytest tests/test_api_techniques.py tests/test_coverage_sheet.py` passes, with the
      plinth row's before box carrying the door and the sheet's stands, seeds and scale invariants
      unchanged
- [x] `uv run pytest tests/test_lint_cottage.py tests/test_lint_cottage_early.py` passes
- [x] `uv run pytest tests/test_reference.py tests/test_reference_prose.py tests/test_reference_conventions.py`
      passes; `uv run baumeister reference --check` passes with `apron` and `wall_relief` under 450
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright` clean
- [x] `uv run baumeister build fixtures/cottage.py --seed 1 --runs /tmp/p3-reserve-p2` prints
      `9 clean; raw 0.0% of 1800 cells` and `md5sum <run>/final.schem` is
      `ceb0627ffe1f6dc27ed4c65fd8e16f89`; a one-off script reads `<run>/events.jsonl` beside
      `/tmp/p3-reserve-base/<run>/events.jsonl` and reports the two sequences equal in every field
      but `label`, and differing in `label` only on cells whose new label is `plinth` or `apron`
- [x] `uv run baumeister build fixtures/cottage_early.py --seed 1 --runs /tmp/p3-reserve-p2`
      exits 0 and prints `raw 0.0% of 2344 cells`
- [x] `uv run baumeister build fixtures/techniques.py --seed 1 --runs /tmp/p3-reserve-sheet`
      exits 0 and its lint line reports 0.0 percent raw

Manual:

- [ ] `uv run python -m scripts.render_sheet /tmp/p3-reserve-rows --seed 1` and open the plinth
      row's `iso_045` and south section: the plinth's two steps and the drip stop each side of the
      door and the threshold is open; the plain box's plinth is uncut. The `window_row` row reads
      as before.
- [ ] Read the four changed technique entries in the regenerated `docs/api-reference.md` diff. Each
      names `reserve` in one sentence and none repeats the Conventions bullet.

### Missions

- M3 · reserve on the four, and the sheet
  class: specified · deterministic (the sheet row is eyes, and is a Manual line)
  taste: med · difficulty: med
  writes: `src/baumeister/api/techniques/depth.py`, `src/baumeister/api/techniques/ground.py`,
  `fixtures/techniques.py`, `docs/api-reference.md` (regenerated),
  `tests/test_api_techniques_depth.py`, `tests/test_api_techniques_ground.py`,
  `tests/test_api_techniques.py` (only if the invariant table needs a case; the existing rows stay)
  pattern: `src/baumeister/api/techniques/openings.py` after M2, for a technique on `bays`;
  `src/baumeister/api/techniques/depth.py:118` (`quoins`) for cell-by-cell writes under the
  technique's name; `tests/test_api_techniques_depth.py:299` (`ring_of`) for the expected ring;
  `fixtures/techniques.py:204` (`south_door`) for a row that prepares both boxes
  forbid: `fixtures/cottage.py`; `bays.py` beyond adding a test-proven helper it turns out to
  need; `src/baumeister/api/__init__.py`; nothing under `src/baumeister/finalize/`, `registry/`,
  `schematic/` or `delivery.py`; no change to any technique's return type; no change to
  `fixtures/techniques.py` rows other than the plinth row
  stop: Phase 2 Automated criteria
  depends on: M1, M2

## Validation Commands

In order, fastest first. The paste lane is **not run**: nothing in this plan touches the
finalizer, the registry, the schematic writer or delivery (DP11); every block a reserved technique
writes is a block it wrote before, in fewer places. If an implementer edits any of those four
places, `uv run pytest -m paste` becomes required, and because the fixture uses one shared Docker
compose project name it must not run beside another worktree's lane. The assets lane is not run:
nothing touches the asset cache or the version pin.

- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run pyright`
- `uv run pytest -m "not paste and not assets"` (the fast suite; seconds, no container)
- `uv run pytest tests/test_lint_cottage.py tests/test_lint_cottage_early.py` (the gate cottage's
  net and the early cottage, both in the fast lane)
- `uv run pytest tests/test_api_techniques_bays.py tests/test_api_techniques_openings.py tests/test_api_techniques_depth.py tests/test_api_techniques_ground.py tests/test_api_techniques.py tests/test_coverage_sheet.py`
  (the five techniques, the shared module, the invariant table and the sheet)
- `uv run pytest tests/test_reference.py tests/test_reference_prose.py tests/test_reference_conventions.py tests/test_cli_reference.py`
  (the reference, its prose conditions, the K14 rows and the budget)
- `uv run baumeister reference --check` (the committed file is what the code makes; on a failure,
  `uv run baumeister reference --out docs/api-reference.md` and re-run. Also the budget gate: it
  fails if any entry passes 450 estimated tokens or the file passes 24,000)
- `git diff --stat -- fixtures/cottage.py tests/goldens/` (must print nothing)
- `uv run baumeister build fixtures/cottage.py --seed 1 --runs /tmp/p3-reserve-final` (needs Node
  and the asset cache, present on buildbox; must print `lint: 0 findings across 0 checks, 9 clean;
  raw 0.0% of 1800 cells (ceiling 5%)`) followed by
  `md5sum /tmp/p3-reserve-final/*/final.schem` (must print `ceb0627ffe1f6dc27ed4c65fd8e16f89`; a
  baseline for the diff of `events.jsonl` is produced by the same command on `main` before the
  change, into `/tmp/p3-reserve-base`)
- `uv run baumeister build fixtures/cottage_early.py --seed 1 --runs /tmp/p3-reserve-final` (exit
  0; `raw 0.0% of 2344 cells`)
- `uv run baumeister build fixtures/techniques.py --seed 1 --runs /tmp/p3-reserve-final` (exit 0;
  the sheet builds with the plinth row's door and bay; lint line reports 0.0 percent raw)

Never `uv run pytest` unqualified: it pulls in the paste lane and turns a seconds-long gate into a
multi-minute one on every phase, including the ones that cannot break it. No production build or
other expensive final-gate check is configured for this repo, so none is run; the three CLI builds
above are the closest thing, and the cottage checksum is the one that matters.

## Testing

**`bays.py` is tested on its own, against independent arithmetic.** A new
`tests/test_api_techniques_bays.py` states what the module guarantees without going through any
technique: `stretches` with one bay equals what `_runs` returned for the same face and bay (the
old function's table, kept as data); with two touching bays there is one cut, not two; with a bay
past the wall's end there is no stretch on that side. `shadow` is computed in the test with the
step arithmetic `tests/test_api_techniques_openings.py` already uses, never with `Face`. `ring`
with an empty shadow is held cell for cell and pick for pick against `walls` on the same ring
region at the same seed, which is the invariant the cottage checksum rests on; with a shadow it is
held against `ring_of(...)` minus the shadowed columns.

**Each technique is tested where its siblings are.** `tests/test_api_techniques_openings.py`
already holds the one-bay `window_row` cases and gains the several-bay ones and the refusal table;
the north-wall case is the gate author's own wall, with the holes it hand-placed as the expected
answer. `tests/test_api_techniques_depth.py` holds `wall_relief`, `quoins` and `plinth`, and its
`ring_of` helper is the expected plinth; the flat-wall pair at `:169` stays the strongest statement
that a relief with a bay still answers the lint. `tests/test_api_techniques_ground.py` holds `apron`
and its label test moves from three primitive names to `{"box", "apron"}`.

**The gate cottage is the regression net, twice.** In the fast lane, `tests/test_lint_cottage.py`
pins cells, checks and raw share (DP10). On the CLI, the `--seed 1` checksum pins the grid to the
byte and the `events.jsonl` field-by-field comparison pins the draw order while allowing the one
change this plan makes to it, the label on the plinth's cells. Between them a change to the walk
order, the pick count or the ring's extent cannot pass.

**The reference is tested by its own conditions, and the new fact gets K-rows.** Adding `reserve`
to `SHARED_PARAMETERS` makes the prose test demand the **`reserve`** bullet in Conventions; the
K14 rows pin the six load-bearing phrases so a later tidy-up cannot lose the refusal rule or the
way to leave a stretch blank. The per-entry budget test is what holds `apron` and `wall_relief`
under 450.

## Migration notes

None for blueprints. Every `reserve` defaults to none, a single `Region` is still accepted where it
was accepted before, and no technique's return type changes. Two things change for a reader of a
run directory: cells a plinth or an apron's turf and path wrote carry the label `plinth` or
`apron` in `events.jsonl` where they carried `walls` or `floor`; and `window_row` or `wall_relief`
calls that were silently leaving a stretch blank now refuse. A grep of `fixtures/` for both
techniques shows no such call: the cottage's south band leaves two 5-cell stretches that each hold
one opening, and the early cottage uses neither technique. A blueprint outside this tree that hits
the new refusal reads the fix in the message.

## Manual test steps

1. On `main` before the change, `uv run baumeister build fixtures/cottage.py --seed 1 --runs /tmp/p3-reserve-base`
   and keep the run. After the change, build again into `/tmp/p3-reserve-final`; `md5sum` both
   `final.schem` files and confirm they match at `ceb0627ffe1f6dc27ed4c65fd8e16f89`. Open the
   `iso_045.png` of each side by side: they are the same picture. This is the gate held.
2. Write a ten-line blueprint of the gate author's north wall: a 13 by 7 by 11 shell, a woodstore
   bay `Region.corners((4, 1, 0), (8, 4, 0))`, `plinth(..., reserve=[bay])` and
   `window_row(b, Region.corners((0, 2, 0), (12, 3, 0)), FRAME, outward=Direction.NORTH,
   reserve=[bay], width=2, margin=0)`. Build it and look at `iso_315.png`: one framed window each
   side of a gap the store would fill, the plinth ring broken across the gap, no `box` call in the
   file. Then drop `width=2, margin=0` and rebuild: the build stops with one line naming the 4-cell
   run and saying to grow the bay to the wall's end.
3. `uv run python -m scripts.render_sheet /tmp/p3-reserve-rows --seed 1`; open the plinth row.
   The dressed box's plinth stops each side of the door on both steps and the drip; the plain box's
   plinth runs unbroken.
4. Read the regenerated `docs/api-reference.md` diff: the **`reserve`** bullet under Conventions,
   the five technique entries, and the header line still under 24,000.

## Status notes

- 2026-09-21 Written non-interactively as the plan phase of the `p3-fix-reserve` Factory run, and
  approved after one pass under the run's auto-approval rule. Every question the procedure would
  have asked a human is settled in "Decisions made during planning" (DP1 to DP12). The one call
  the launch note left open, what a technique owes an author when a stretch cannot hold what was
  asked for, is DP2: a refusal, on both `window_row` and `wall_relief`, with the blank stretch
  still expressible by growing the bay to the wall's end. The gate cottage's byte checksum at
  `--seed 1` was measured twice in the checkout before planning and is the regression stake.
