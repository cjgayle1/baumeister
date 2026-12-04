---
type: plan
title: The instrument pass, both frames in stats and lint, and the reference's two owed sentences
date: 2026-09-23
status: approved
work-order: docs/work/p4.md, step 1
phase: P4
upstream:
  - docs/work/p4.md, step 1
  - docs/decisions/2026-09-22-p4-skill.md
  - docs/research/2026-09-23-p4-s01-instruments.md
tags: [plan, query, lint, reference, build-space]
---

# Plan: the instrument pass

The P3 gate author spent turns working out by hand that their blueprint's coordinates and the
coordinates every instrument prints differ by a constant, and got no help from the reference on
how big a build can get before its pictures lose detail. After this step `query stats` prints that
constant as one line, every location lint prints (terminal and `lint.json`) is given in both the
author's own coordinates and build space, and the reference states the free render scale and stops
claiming the roofs are the only calls that write outside their region. No new artifact: the number
is already stored in every `.schem` and is only dropped on the way back in.

**Sources**: the work order's step 1 (what to build and the done condition); the P4 decisions doc,
D11 in particular (binding: fix the offset and the scale sentence, leave the default view set
alone); the step's research doc (the evidence base, re-verified against `bc402ae` for this plan).
The decisions doc wins on disagreement.

## Current state

- The offset is on disk. The writer stores the placed cells' minimum corner, in the blueprint's
  frame, as the Sponge `Offset` (`src/baumeister/schematic/writer.py:89`) and the reader parses it
  into `Schematic.offset` (`src/baumeister/schematic/reader.py:56`).
- `read_run` drops it: it rebuilds the grid from `schematic.blocks` and returns only `path` and
  `grid` (`src/baumeister/query/source.py:19-53`). Every `query` subcommand and `lint --run` go
  through it (`src/baumeister/cli.py:243-299`).
- `stats_answer(grid)` has no frame row and no way to receive one
  (`src/baumeister/query/answers.py:103-141`). Rows go through `_row`, a 10-wide heading
  (`answers.py:43`, `:282`).
- Lint converts every coordinate to build space once, from `grid.bounds()`
  (`src/baumeister/lint/checks.py:118-125`, `src/baumeister/lint/run.py:59`). A `Finding` holds one
  build-space `cell` (`src/baumeister/lint/report.py:41-53`); text prints `(x, y, z)  detail`
  (`src/baumeister/lint/text.py:89-90`); `lint.json` writes `x, y, z, detail` per location, under
  `"schema": 1` (`src/baumeister/lint/sidecar.py:24`, `:33`).
- On `build`, lint runs over the finalized grid still in the blueprint's frame
  (`src/baumeister/pipeline.py:159`), so `grid.bounds().min` is the blueprint origin. On
  `lint --run` the grid comes out of the schematic at `(0, 0, 0)` and the blueprint frame is gone
  unless the schematic's Offset is handed in.
- `LintReport` is constructed in exactly one place (`src/baumeister/lint/run.py:61`, `:67`).
  `stats_answer` is called by the CLI (`cli.py:253`) and by `tests/test_query_answers.py`.
- Measured at `GOLDEN_SEED = 1` for this plan: the gate cottage's blueprint minimum is
  `(-3, -1, -3)`, the P2 defect twin's `(-1, 0, -1)`, the hut's `(-1, 0, -2)`, the P1 gate's
  `(0, 0, 0)`. The twin's first `floating_blocks` finding is build `(12, 13, 1)`, so blueprint
  `(11, 13, 0)`.
- Reference prose is literal text in `src/baumeister/reference/layout.py`. The build-space
  paragraph is `:211-216`, the scale paragraph `:218-221` ("Keep the ground tight to what the
  building needs"), the `region` bullet `:329-331` ("The four roofs are the one exception").
  `tests/test_reference_conventions.py` pins the scale paragraph (K8, three rows) and build space
  (K9); nothing pins the region bullet. The generator writes `docs/api-reference.md` and
  `baumeister reference --check` refuses stale output.
- Render scale: `min(max(1024 // longest, 8), 48)` for the textured views
  (`src/baumeister/render/job.py:49-58`), so the cap of 48 holds for a longest side of 21 or less.
  The flat colour diagrams use a different rule (`src/baumeister/views/diagram.py:46-49`, 1600 and
  a cap of 32).
- Pinned shapes this step moves: `tests/test_lint_sidecar.py:107-116` (a location's keys are
  exactly `{x, y, z, detail}`, all non-negative); `tests/test_cli_lint.py:137-149` (takes the
  **last** parenthesised group on the first location line as build space and feeds it to
  `query block`); `tests/goldens/hut_query_stats.txt` and `tests/goldens/gate_p1_query_stats.txt`
  (byte for byte, through both `tests/test_query_answers.py:115-119` and
  `tests/test_cli_query.py:62-74`).

## End state

1. `baumeister query stats --run <cottage run>` prints the row
   `origin      build = blueprint + (3, 1, 3)` immediately after `dimensions`.
2. `baumeister lint --run <P2 defect twin run>` prints its first `floating_blocks` location as
   `blueprint (11, 13, 0)  build (12, 13, 1)  1 cell`, and every other location (the nine and the
   raw share) in the same two-frame shape.
3. Every location in `lint.json`, from `build` and from `lint --run` alike, carries
   `"blueprint": {"x": .., "y": .., "z": ..}` beside the unchanged build-space `x`, `y`, `z`.
4. `docs/api-reference.md` regenerates with the scale sentence (21 or fewer blocks on the longest
   side, ground inside that costs nothing), the build-space paragraph naming the `origin` row, and
   a `region` bullet that no longer says the roofs are the only exception.
5. The fast suite, ruff and pyright pass.

## Not doing

- **The straight-on isos in the default view set.** D11 keeps the default set unchanged; the skill
  (step 4) tells the author to ask for `iso_090` and `iso_180`. Do not touch
  `src/baumeister/views/defaults.py`.
- **Moving the reference into `skills/baumeister/`.** Step 3's job. This step regenerates
  `docs/api-reference.md` where it is today.
- **Blueprint coordinates as input anywhere.** `query block` keeps taking build space only
  (`cli.py:217-221`); `origin` is a printed fact, never a second input frame.
- **Changing the schematic writer or reader, delivery, or the renderer.** They already carry the
  number; ADR-003 is untouched, so the paste lane is not needed.
- **Unifying `lint/raw.py`'s `_origin` or `views/space.py`'s `BuildSpace`.** Both derive the same
  corner for their own internal arithmetic and are correct; this step prints a frame, it does not
  refactor the three helpers.
- **A frame line in `build`'s one-line lint summary.** The summary carries no locations
  (`lint/text.py:38-45`); the offset belongs to `query stats`.

## Approach

One fact, named once: the **origin** is the blueprint coordinate of build-space `(0, 0, 0)`. It is
the schematic's `Offset` on the run-directory path and `grid.bounds().min` on the in-memory path,
and the two are the same number because the writer writes one from the other. Then
`blueprint = build + origin` and `build = blueprint - origin`.

Seams, highest first:

- **`RunSource`** (`query/source.py`) gains `origin: Cell`, read from `schematic.offset`. One change
  serves both `query stats` and `lint --run`. The grid stays in build space and nothing converts
  with it, which keeps the class's stated rule.
- **`stats_answer`** takes the origin as a required keyword and prints one row. The answers module
  stays pure; the CLI owns the read.
- **`LintReport`** carries the origin. Checks and `Finding` stay in build space untouched; the
  blueprint frame is added at the two rendering seams (`text.py` and `as_dict`), by adding the
  origin to a build-space cell. That follows lint's own rule, "one frame, converted once": the
  second frame is printed, never computed with, and nine checks plus the raw share get it without
  any of them changing.
- **`lint_build`** gains `origin: Cell | None = None`, defaulting to `grid.bounds().min`, which is
  right for `build` (the grid is still in the blueprint's frame). The `lint --run` CLI passes
  `source.origin`. A test on the twin, whose origin is not zero, is what catches a caller that
  forgets.

```python
@dataclass(frozen=True)
class RunSource:
    path: Path
    grid: Grid
    origin: Cell
    """The blueprint coordinate of build-space (0, 0, 0): the schematic's Offset. Reported, never
    converted with; the grid is already build space."""

def stats_answer(grid: Grid, *, origin: Cell) -> Answer: ...

def lint_build(grid: Grid, *, ..., origin: Cell | None = None) -> LintReport: ...
    # origin defaults to grid.bounds().min, or Cell(0, 0, 0) for an empty grid

@dataclass(frozen=True)
class LintReport:
    checks: tuple[Check, ...]
    raw: RawShare | None
    origin: Cell   # required; lint_build is the only constructor

# Finding.as_dict(origin) / Check.as_dict(*, limit, origin) / RawShare.as_dict(*, limit, origin)
# location: {"x", "y", "z", "blueprint": {"x", "y", "z"}, "detail"}
```

Printed shapes, fixed by this plan so tests and the reference can name them:

```text
origin      build = blueprint + (3, 1, 3)
  floating_blocks     1 cell      blueprint (11, 13, 0)  build (12, 13, 1)  1 cell
```

The stats row prints the negated origin, the direction the author used ("build = mine +
(3, 1, 3)"). The lint location prints blueprint first and build last, always both, even when the
origin is zero, so a parser never meets two formats and the last parenthesised group stays build
space.

## Deviations from the decisions doc

None from D1 to D15. Launch notes ("step 1: instrument pass") amend nothing.

One deviation from the work order's wording, not from a decision: step 1 says "under 21 blocks on
the longest side". The arithmetic caps at 48 for a longest side of 21 or less (`1024 // 21 = 48`,
`1024 // 22 = 46`), so the reference says "21 or fewer". A sentence the author relies on has to be
the true boundary.

## Decisions made during planning

- **P1 The origin is one named value.** `origin` means the blueprint coordinate of build `(0, 0, 0)`
  everywhere in code, equal to `Schematic.offset`. Printing negates it once, in the stats row.
- **P2 The stats row** is `origin` followed by `build = blueprint + (dx, dy, dz)`, placed directly
  after `dimensions`, printed for every build including a zero offset. Chosen because it is the
  sentence the gate author wrote down, so it answers their question in their words.
- **P3 The blueprint frame is derived at format time from `LintReport.origin`**, not stored on each
  `Finding`. Ten constructors of `Finding` (nine checks and the raw share) stay untouched and every
  test that reads `finding.cell` as build space keeps passing.
- **P4 Text order is blueprint then build, both labelled, always both.** Build last keeps
  `tests/test_cli_lint.py`'s parser and anyone else's `rpartition("(")` feeding `query block` the
  right numbers.
- **P5 `lint.json` gains a per-location `blueprint` object and keeps `"schema": 1`.** The key is
  additive, `x`, `y`, `z` keep their meaning, and nothing in the repo or the loop reads the lint
  schema number, so a bump would announce a break that is not one.
- **P6 `stats_answer`'s origin is required; `lint_build`'s defaults.** `stats_answer` has one
  production caller, which has the origin; a default there would be silently wrong for every
  grid read from a run. `lint_build`'s default is correct for `build` and for every test that lints
  a fixture grid, and the twin test proves the `--run` caller passes the real one.
- **P7 The `region` bullet states the rule, not a list.** "The roofs and the techniques that dress a
  region reach around it by design, and each one's entry says how far." A list of fourteen names
  rots at the next technique; the rule does not, and each entry already says its reach.
- **P8 The scale sentence is scoped to the textured views**, which are the whole default set; the
  flat colour diagrams scale by another rule and are not claimed.

## Phase 1: both frames in `query stats` and lint

The instruments themselves. First because the reference sentence names the `origin` row, and the
row should exist before anything tells an author to read it.

### Changes

#### Run source

**File**: `src/baumeister/query/source.py`
**Change**: `RunSource` gains `origin: Cell` (shape above), filled from `schematic.offset` in
`read_run`. Update the class docstring's frame paragraph in one sentence: the origin is carried as
a fact and the grid is still never converted.

#### Stats answer

**File**: `src/baumeister/query/answers.py`
**Change**: `stats_answer(grid, *, origin: Cell)`. Insert
`_row("origin", f"build = blueprint + ({-origin.x}, {-origin.y}, {-origin.z})")` as the second
line, after `dimensions`. Mention the row in the docstring.

**File**: `src/baumeister/cli.py`
**Change**: `query_stats` passes `origin=source.origin`; its help docstring says it also prints
the offset from the blueprint's own coordinates to build space. `lint` passes
`origin=source.origin` to `lint_build`, and its help docstring replaces "Counts and locations are
build space, the same numbers `query` prints" with: each location is printed in the blueprint's
own coordinates and then in build space, the numbers `query block` takes.

#### Lint report and its two renderings

**File**: `src/baumeister/lint/report.py`
**Change**: `LintReport.origin: Cell` (required). `Finding.as_dict(origin)` adds
`"blueprint": {"x": cell.x + origin.x, ...}` between `z` and `detail`; `Check.as_dict` and
`RawShare.as_dict` take `origin` and pass it down; `LintReport.as_dict` passes `self.origin`.
Module docstring: every coordinate is build space, and each location is also rendered in the
blueprint's frame from the report's origin.

**File**: `src/baumeister/lint/run.py`
**Change**: `lint_build(..., origin: Cell | None = None)`; resolve to `frame.min` when `None`, and
to `Cell(0, 0, 0)` when the grid is empty and none was given. Pass it into both `LintReport`
constructions. Docstring: what origin means and that `lint --run` must pass the schematic's.

**File**: `src/baumeister/lint/text.py`
**Change**: `_where(finding, origin)` returns
`blueprint (bx, by, bz)  build (x, y, z)  detail`; `_check` and `_raw` pass `report.origin`
through (thread the report's origin into `_check(check, origin)` and `_raw(share, origin)`).

`src/baumeister/lint/sidecar.py` needs no change; `LINT_SCHEMA` stays 1 (P5).

#### Tests

- `tests/goldens/hut_query_stats.txt` gains `origin      build = blueprint + (1, 0, 2)` as line 2;
  `tests/goldens/gate_p1_query_stats.txt` gains `origin      build = blueprint + (0, 0, 0)`.
  Update by hand, not by regenerating blind, and diff to confirm only that line moved.
- `tests/test_query_answers.py`: `stats_answer` calls pass the origin read from the run
  (`read_run(...).origin`); the `hut` helper may need to return the `RunSource` or a second helper.
- `tests/test_query_source.py`:
  `read_run(run_directory("cottage")).origin == Cell(-3, -1, -3)`.
- `tests/test_cli_query.py`: a new test that `query stats --run <run_directory("cottage")>` prints
  a line equal to `origin      build = blueprint + (3, 1, 3)`. This is the work order's done
  condition for the gate cottage.
- `tests/test_cli_lint.py`:
  - the existing parser test keeps passing unchanged (build is the last group);
  - a new test on `run_directory("gate_p2_defects")`: the `floating_blocks` line contains
    `blueprint (11, 13, 0)  build (12, 13, 1)`. Put it here and not in `tests/test_gate_p2.py`,
    which forbids naming a defect's cell.
  - a new test that every location line in `lint --run --limit 0` output on the twin has both
    labels, and that for each, blueprint minus build equals `(-1, 0, -1)`.
- `tests/test_lint_sidecar.py:107-116`: the key set becomes `{"x", "y", "z", "blueprint",
  "detail"}`; the non-negative rule stays on `x`, `y`, `z` only. Add: on a fixture grid,
  `location["blueprint"]` equals the build cell plus `grid.bounds().min` for every location in the
  checks and in `raw`.
- `tests/test_lint_twins.py` or `tests/test_lint_sidecar.py`: `lint_build(grid, origin=Cell(...))`
  with an explicit origin wins over the default (a report built with `origin=Cell(5, 0, 0)` renders
  every blueprint x as build x plus 5).

### Success criteria

Automated:

- [x] `uv run pytest tests/test_query_answers.py tests/test_cli_query.py tests/test_cli_lint.py tests/test_lint_sidecar.py tests/test_lint_twins.py tests/test_lint_cottage.py tests/test_lint_raw.py tests/test_lint_checks.py` passes
- [x] `uv run pytest -m "not paste and not assets and not render"` passes
- [x] `uv run pyright` is clean; `uv run ruff check .` and `uv run ruff format --check .` are clean
- [x] `git diff --stat tests/goldens/` shows exactly the two stats goldens, each one line added

Manual:

- [ ] On a machine with the gate run on disk: `uv run baumeister query stats --run runs/20260921-111701-cottage` prints `origin      build = blueprint + (3, 1, 3)` on its second line.

### Missions

- M1 · both frames in stats and lint
  class: specified · deterministic
  taste: low · difficulty: med
  writes: `src/baumeister/query/source.py`, `src/baumeister/query/answers.py`,
  `src/baumeister/cli.py`, `src/baumeister/lint/report.py`, `src/baumeister/lint/run.py`,
  `src/baumeister/lint/text.py`, `tests/test_query_*.py`, `tests/test_cli_query.py`,
  `tests/test_cli_lint.py`, `tests/test_lint_*.py`, `tests/goldens/*_query_stats.txt`
  pattern: `src/baumeister/lint/report.py` (the `as_dict` chain) and `tests/test_cli_lint.py`
  forbid: the schematic writer and reader, delivery, `views/`, `lint/checks.py`, `lint/raw.py`'s
  arithmetic, `query block`'s input frame, `LINT_SCHEMA`
  stop: Phase 1 Automated criteria
  depends on: none

## Phase 2: the reference's sentences

The three prose changes in the generated reference, each pinned by a K-row so a later tidy cannot
drop the fact. Also the two docs that describe lint locations as build space only.

### Changes

#### Reference layout

**File**: `src/baumeister/reference/layout.py`

- **Build-space paragraph** (`:211-216`): add one sentence saying where to read the difference:
  `baumeister query stats` prints it on its `origin` row, as `build = blueprint + (dx, dy, dz)`,
  and every lint location is printed in both frames, yours first. Keep every K9 phrase.
- **Scale paragraph** (`:218-221`): keep the K8 phrases ``` `1024` divided by the longest side of
  its bounding box ``` and `floored at 8 pixels a block and capped at 48`. Scope it to the textured
  views (the default set) rather than "every picture". Replace the last two sentences with the
  true boundary: the box is everything placed, terrain included; up to 21 blocks on the longest
  side the scale sits at the cap, so ground within that costs nothing; past 21, every extra block
  on the longest side shrinks every view, including the ones only about the building. Drop "Keep
  the ground tight to what the building needs", which is the opposite advice under 21.
- **`region` bullet** (`:329-331`): replace "The four roofs are the one exception, and the
  paragraph below says how far outside they reach" with the rule (P7): the roofs, and the
  techniques that dress a region (an opening, a wall face, a plinth, a chimney, the ground in front
  of a building), reach around it by design, and each one's entry says how far. Keep the pointer to
  the roof paragraph for the roofs. Before writing, read the fourteen reach notes named in
  `docs/work/p3.md:412-415`, `:487-490`, `:548-551` and confirm each entry's docstring does state
  its reach; if one does not, say so in the run's notes rather than widening this step.

Keep inside the 24,000-token budget; three sentences against a last measure of about 19,900 is
well inside it, and the existing budget test says so.

#### Pins

**File**: `tests/test_reference_conventions.py`

- K8: keep the first two rows; replace `"K8 terrain costs the building detail"` with rows matching
  the fact, e.g. `r"21 blocks or fewer"` (or the phrasing chosen) and `r"costs nothing"`.
- K9: add a row that the build-space paragraph names the stats row, e.g. `r"query stats`?
  prints .{0,80}`origin`"` (loose on phrasing, strict on the two load-bearing words).
- New K-row for the region rule, next free number after the file's last (K14 today, so K15):
  `r"each one's entry says how far"` or the phrasing chosen. Add a negative assertion in a
  separate small test that `"The four roofs are the one exception"` no longer appears, so the old
  claim cannot drift back.

#### Generated file and the two docs

- `docs/api-reference.md`: regenerated with `uv run baumeister reference`, never hand-edited.
- `docs/glossary.md:43-46` (Build space): add that `query stats` prints the offset to the
  blueprint's own coordinates on its `origin` row. `docs/glossary.md:112-115` (Lint): locations are
  given in build space and in the blueprint's frame.
- `docs/09-evaluation.md:79-80`: "the locations of what it found, in build space" gains "and in the
  blueprint's own coordinates".

### Success criteria

Automated:

- [x] `uv run pytest tests/test_reference_conventions.py tests/test_reference.py tests/test_reference_prose.py tests/test_cli_reference.py` passes
- [x] `uv run baumeister reference --check` exits 0
- [x] `grep -c "The four roofs are the one exception" docs/api-reference.md` prints 0
- [x] `grep -c "21 blocks or fewer\|21 or fewer" docs/api-reference.md` prints at least 1
- [x] `uv run pytest -m "not paste and not assets and not render"` passes

Manual:

- [ ] Read the three changed passages in `docs/api-reference.md` as a blueprint author would: each
  says one true thing, with no em dashes.

### Missions

- M2 · the reference's sentences
  class: specified · deterministic
  taste: med · difficulty: low
  writes: `src/baumeister/reference/layout.py`, `tests/test_reference_conventions.py`,
  `docs/api-reference.md`, `docs/glossary.md`, `docs/09-evaluation.md`
  pattern: `tests/test_reference_conventions.py` (the `(label, regex)` rows) and the existing K8 and
  K9 paragraphs in `layout.py`
  forbid: moving the reference's output path (step 3), any other Conventions paragraph, hand edits
  to `docs/api-reference.md`, `src/baumeister/views/defaults.py`
  stop: Phase 2 Automated criteria
  depends on: none (the `origin` row's wording is fixed by this plan; M1 and M2 have disjoint
  write sets and can run side by side)

## Validation Commands

Fastest first:

1. `uv run ruff check .`
2. `uv run ruff format --check .`
3. `uv run pyright`
4. `uv run pytest tests/test_query_answers.py tests/test_cli_query.py tests/test_cli_lint.py tests/test_lint_sidecar.py tests/test_lint_twins.py tests/test_lint_cottage.py tests/test_lint_raw.py tests/test_lint_checks.py tests/test_reference_conventions.py tests/test_reference.py tests/test_reference_prose.py tests/test_cli_reference.py`
5. `uv run baumeister reference --check`
6. `uv run pytest -m "not paste and not assets"` (the baseline gate; it includes the render lane,
   which skips with a message when Node or the asset cache is missing)
7. `uv run pytest -m "not paste and not assets and not render"` (the fast suite, for a validator
   without Node)

Omitted on purpose: `uv run pytest -m paste`, because nothing in the registry, the finalizer, the
schematic writer or delivery changes; `uv run pytest -m assets`, because neither the asset cache
nor the version pin changes. No expensive final-gate check is configured for this repo, so there
is no production build step.

## Testing

The tests sit at the seams named in Approach. `RunSource.origin` is proved on the cottage fixture
through `run_directory`, which writes the schematic through `SchematicDelivery`, so its Offset is
the real one. `stats_answer` is held by the two byte-for-byte goldens (a nonzero and a zero
origin) and by one CLI assertion on the cottage for the done condition. Lint's two renderings are
proved on the P2 defect twin, whose origin `(-1, 0, -1)` is nonzero on two axes, through the CLI
(`--run`, the path that would silently print equal frames if the origin were not passed) and
through `lint.json` on fixture grids (the `build` path). The existing parser test in
`tests/test_cli_lint.py` is the guard that build space stays the last group. The reference is
pinned by K-rows in the file's existing `(label, regex)` shape, plus one negative test for the
retired roof claim. Prior art: `tests/test_cli_lint.py`, `tests/test_lint_sidecar.py`,
`tests/test_reference_conventions.py`.

## Manual test steps

1. `uv run baumeister query stats --run runs/20260921-111701-cottage` (on a machine that holds the
   gate run): the second line reads `origin      build = blueprint + (3, 1, 3)`.
2. Build the twin, `uv run baumeister build fixtures/gate_p2_defects.py` (needs the renderer), then
   `uv run baumeister lint`: the `floating_blocks` line reads
   `blueprint (11, 13, 0)  build (12, 13, 1)  1 cell`, and `query block 12 13 1` answers about the
   same stray cell.
3. Open the new run's `iter_01/lint.json`: every location has a `blueprint` object whose numbers
   are its `x`, `y`, `z` plus `(-1, 0, -1)`.
4. Read the build-space, scale and `region` passages of `docs/api-reference.md`.

## Status notes

- 2026-09-23 Written and approved in one non-interactive pass (Factory plan phase, run
  `p4-s01-instruments`); decisions taken on the owner's behalf are P1 to P8 above.
