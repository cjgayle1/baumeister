---
type: plan
title: The render command
date: 2026-09-18
status: approved
work-order: docs/work/p2.md, step 6
phase: P2
upstream:
  - docs/work/p2.md, step 6
  - docs/decisions/2026-09-18-p2-renderer.md (D3, D8, D9, D10, D11, D12, D13, D15)
  - the operator's launch note for p2-s06-render-command
  - docs/plans/2026-09-18-p2-s04-view-contract.md (the job, the result, the sidecar)
  - docs/plans/2026-09-18-p2-s05-build-integration.md (the run layout and the retry rule)
  - docs/plans/2026-09-18-p2-s07-query.md (run resolution, reading final.schem)
tags: [plan, renderer, views, cli, run-directory, sidecar]
---

# Plan: The render command

`baumeister build` draws a fixed set of seven or eight pictures and then the run is frozen: if the
picture you need is `iso_090`, or a cutaway one course lower, the only way to get it is to build
the whole thing again. After this step `baumeister render <run> --views iso_090,cut_y03` draws
exactly the views named, into the latest iteration of a run that already exists, and folds them
into that iteration's `views.json` so the sidecar keeps telling the truth about what is on disk
beside it. Nothing is rebuilt: the build is read back out of `final.schem`, which is the same
finalized truth `query` reads.

The whole step is the merge. A re-render replaces one view's record and leaves every other record
alone; it never drops the iteration-level facts `build` measured (dimensions, block count, the
material histogram, the level report), and it never turns a sidecar `build` wrote into a thinner
one written by a redraw.

**Sources**:

- `docs/decisions/2026-09-18-p2-renderer.md`: **binding**, and it wins on any disagreement. D3
  (`build` renders a fixed default set; `render` re-renders any named view without rebuilding), D8
  (the view grammar), D9 (`unrendered`), D10 (the iteration layout), D11 (one job, one process,
  clipping in Python), D12 (the `views.json` schema), D13 (property and determinism tests behind
  the `render` marker), D15 (a renderer failure is loud).
- **The operator's launch note** for this run, which amends the scope line of the work order and is
  recorded under Deviations: reuse everything on `main` and reimplement nothing; the merge
  semantics, spelled out; the run argument defaults to the newest run under `runs/`; three named
  failures each get one clear line; the flat names are handled the way `build` handles them or the
  ledger records that `build` writes none.
- `docs/work/p2.md` step 6 and its Ledger: the done-condition ("a named view lands in an existing
  run and the sidecar updates"), the retry rule step 5 settled, and the launch shape that puts
  steps 6, 7 and 8 in flight together, which is why the CLI edits here stay additive.
- `docs/12-rendering.md`: the reader-facing account of the renderer, which this step extends with a
  section on re-rendering.
- `docs/glossary.md`: **View**, **Default set**, **Iteration**, **Unrendered**, **Build space**.
  This plan adds no noun.

## Current state

Everything below was read or run on this checkout today.

### The whole render path has landed and none of it knows about runs

- `render/runner.py:153` is `render_views(grid, names, out_dir, cache=..., source=...)`: write one
  job, run one Node process, read one result. It already refuses a flat name
  (`render/runner.py:284`) and a name asked for twice (`render/runner.py:289`), which is the
  duplicate rule the launch note says to lean on rather than re-derive.
- `render/runner.py:173` writes the job into `out_dir/job.json` and leaves it there as "the exact
  input that produced the pictures". A second job written into the same directory **overwrites it**.
- `render/iteration.py:50` is `render_iteration(grid, renders, sidecar_directory=..., source=...,
  cache=..., report=...)`: the default set, the retry, the sidecar, in one call. Its docstring
  states the design this step depends on: "it takes plain paths rather than a run directory, so the
  dependency runs one way: `render` knows nothing about the run layout, and the `render` command in
  step 6 can point this at an iteration it did not create."
- The retry lives in `render/iteration.py:82` (`_drawn`): kinds `view` and `renderer` earn one
  redraw of the whole job, `job` and `assets` never do, and the redraw is said on `report` and
  recorded in the sidecar. Its warning line is hardcoded to say "drawing the default set again
  once" (`render/iteration.py:105`).
- `render/sidecar.py` **writes** `views.json` and has no reader. `ViewsSidecar.of(grid, job, result,
  directory=..., wall_ms=..., retries=...)` (`render/sidecar.py:157`) derives every field from the
  build, the job and the result; `write_views_json` (`render/sidecar.py:229`) serialises it.
  `_record` (`render/sidecar.py:239`) re-derives `camera` and `clip` from the view **name** through
  `parse_view`, so the name is already the single source of truth for those two fields.
- `views/` is pure: `parse_view` (`views/names.py:117`), `clipped` (`views/names.py:146`),
  `materials` (`views/stats.py:24`), `detect_levels`, `default_views`. No Node, no assets.

### What a `build` actually leaves, measured

Driven through `tests/fake_renderer.py` on this checkout, `fixtures/hut.py` at seed 1:

```
runs/20260918-225551-hut/
  manifest.json  prompt.txt  events.jsonl  final.schem
  iter_01/
    blueprint.py
    views.json
    renders/  cut_y04.png iso_045.png iso_135.png iso_225.png iso_315.png sec_z05_s.png top.png job.json
```

`views.json` is schema 1 with `drop`, `renderer`, `deepslate`, `dimensions` (9 x 5 x 10), `blocks`
(222), `materials` (7 names), `top_materials`, `levels` (threshold 4, signal `(32,0,0,0,0)`, one
level `floor_y=0 plan_y=1 cut_y=4 standing=32`), `unrendered` (empty), `render`
(`atlas_ms`, `views_ms`, `total_ms`, `wall_ms`, `retries`) and `views`, keyed in default-set order:
`iso_045 iso_135 iso_225 iso_315 top cut_y04 sec_z05_s`. One record:

```json
"cut_y04": {
  "file": "renders/cut_y04.png",
  "camera": {"kind": "iso", "azimuth": 45, "elevation": 30},
  "clip": {"axis": "y", "coordinate": 4, "side": null},
  "pixels": [64, 64], "bytes": 27, "ms": 3, "cells": 141
}
```

`views_ms` equals the sum of the per-view `ms` (21 = 7 x 3). That invariant is what the merge rule
for timings below preserves.

### Re-rendering from `final.schem` draws the same pictures

The frame question is settled and measured, not assumed. `fixtures/hut.py` finalizes to bounds
`min=(-1, 0, -2)`; read back out of `final.schem` through `query.read_run` its bounds are
`min=(0, 0, 0)`. For `cut_y04`, `sec_z05_s` and `iso_045`, `job_view(...)` over the two grids
produces **identical** payloads, cell counts included (141, 110, 222), because `job_view`
(`render/job.py:276`) subtracts the build's own minimum corner and `clipped` converts a build-space
name through `BuildSpace` (`views/names.py:146`). So the run's own schematic is a sound source for a
redraw, exactly as D16 makes it a sound source for `query`.

### Finding the run and the iteration

- `run.latest_run(root)` (`run.py:229`) is step 7's helper: the greatest directory name holding a
  `manifest.json`, `NoRun` when there is none. **Nothing finds the latest iteration.**
- `run.IterationDirectory` (`run.py:160`) knows `iter_NN/`, `blueprint.py` and `renders/`;
  `read_manifest` (`run.py:300`) reads the iteration list back strictly; `iteration_name(index)`
  spells `iter_01`.
- `query.read_run(run=None, root=None)` (`query/source.py:32`) is the reader that gives back a
  `RunSource(path, grid)`: the named directory or the newest under `root`, `final.schem` through the
  Sponge v3 reader, `RunUnreadable` with one line when the path is not a directory or holds no
  schematic.
- `pipeline.build_run` (`pipeline.py:64`) is the composition root for `build`: it is the one place
  that knows the run layout, the delivery and the renderer at once. Nothing composes a redraw.

### The CLI and the test lanes

- `cli.py` is 190 lines: one `app`, an `assets` sub-app and a `query` sub-app added with
  `add_typer`, option constants as module-level `Final`s, and `cli_errors()` (`cli.py:67`), which
  turns any `BaumeisterError` or `OSError` into one red line on stderr and exit 1.
- `build` prints the run path and then every render path on stdout, and routes the retry warning to
  stderr (`cli.py:114`). `query` prints the run path and its context on stderr and the answer on
  stdout (`cli.py:147`).
- `tests/conftest.py` carries `fake_renderer` (the renderer replaced at the process boundary, no
  Node and no asset cache, with a crash that can be armed), `fixture_grid`, `run_directory` (a run
  on disk **without** an iteration) and `golden`.
- Markers: `paste`, `assets`, `render`. The fast lane is
  `uv run pytest -m "not paste and not assets and not render"`, about 1200 tests in three seconds.

### Where the ticket and the code disagree

- The launch note says to handle `elev_<side>` and `plan_yNN` "the way build does". **`build` does
  not write them at all**: `default_views` (`views/defaults.py:32`) names only `iso_NNN`, `top`,
  `cut_yNN` and `sec_<axis>NN_<side>`, `diagram_png` has no caller in `src/` (only
  `tests/test_views_diagram.py`), and `ViewsSidecar._record` refuses a flat name outright because a
  `ViewRecord` has nowhere to put a view with no camera. So this plan takes the note's own second
  branch: `render` refuses a flat name with the line the job writer already says, and the ledger
  records that no flat picture has a home in a run yet. Inventing one here would mean a second
  image path, a sidecar shape change and a decision D12 has not made.
- The launch note scopes the step to `cli.py`, `render/` and tests. Two files outside that are
  needed and are argued for under Deviations: `run.py` (finding the latest iteration, beside
  `latest_run`) and `pipeline.py` (composing run, iteration, schematic and renderer, which is the
  one thing `render/` states it must not learn).

## End state

- `baumeister render [RUN] --views a,b,c` draws the named views into the latest iteration of `RUN`,
  or of the newest run under `runs/` when `RUN` is left out, and merges them into that iteration's
  `views.json`. It prints the run path and then each picture it drew on stdout; a retry warning goes
  to stderr.
- After the call, `views.json` holds every record it held before, with the named ones replaced, and
  every iteration-level fact `build` wrote (`dimensions`, `blocks`, `materials`, `top_materials`,
  `levels`) unchanged, byte for byte.
- `views.json`'s `render` block reports what this call did: `atlas_ms`, `total_ms` and `wall_ms` are
  the redraw's, `retries` is the redraw's, and `views_ms` stays the sum of the per-view `ms` in the
  file.
- `unrendered` stays honest: a re-rendered view contributes the undrawable blocks its own grid holds
  and the entries it used to contribute go away; entries a view that was not re-rendered still
  contributes stay.
- Four refusals, each one line on stderr with exit 1 and no traceback: a path that is not a run, a
  run whose latest iteration is missing or was never rendered, a view name outside the D8 grammar
  (including a flat name), and a name asked for twice.
- `render/` still knows nothing about run directories; the run layout lives in `run.py` and the
  composition in `pipeline.py`, as `build` already does it.
- `docs/12-rendering.md` has a section on re-rendering, and `docs/work/p2.md`'s ledger records that
  `build` writes no flat pictures.

## Not doing

- **Drawing flat views into a run.** `build` writes none, the sidecar has no shape for one, and
  D12 has not ruled. Recorded in the ledger instead (see above).
- **Appending an iteration.** `build --into <run>` is P4 (D10). `render` writes into the latest
  iteration that exists and never creates one.
- **Touching `renderer/`, `ci.yml`, `paste.yml`, the view grammar, `query` or `fixtures/`.** The
  launch note forbids it and nothing here needs it: the job contract is unchanged.
- **A `--views` that also takes a default set** (`--all`, `--default`). D3 gives `render` named
  views; re-running the default set is `build`'s job, and the name list is in `views.json` for
  anyone who wants to pass it back in.
- **Per-view provenance in `views.json`** (which renderer version drew which picture). It would be a
  new field for a problem nobody has yet; the merge rule for `renderer`/`deepslate` is stated
  instead.
- **Rewriting `manifest.json`.** The iteration row already exists and nothing about it changes.

## Approach

Three seams, in the vocabulary `docs/12-rendering.md` and `docs/glossary.md` already use, each one
the highest place the work can sit:

1. **The sidecar is given a reader and a merge** (`render/sidecar.py`). `views.json` is the artifact
   the step is really about, so the merge is a pure function over two `ViewsSidecar` values and the
   grid, testable with no Node, no disk and no CLI. The reader mirrors `run.read_manifest`: strict,
   naming the file and the field, because a run directory is archival and a reader that guesses at a
   field it does not recognise only hides the drift.
2. **The iteration gets a second verb** (`render/iteration.py`). `render_iteration` draws the default
   set into a fresh sidecar; `render_again` draws named views and merges into one that exists. They
   share the retry loop, the timing and the sidecar write. The package's one-way dependency is kept:
   plain paths in, no knowledge of runs.
3. **The run layout and the composition stay where `build` put them.** `run.latest_iteration`
   sits beside `latest_run` and reads the manifest's iteration list. `pipeline.render_run` is the
   composition root for the verb, exactly as `pipeline.build_run` is for `build`: it resolves the
   run, the iteration and the grid, and calls into `render/`. `cli.py` gets one thin verb.

**The merge rules**, field by field. This is the spec; everything else is wiring.

| Field | Rule | Why |
|---|---|---|
| `schema` | 1, unchanged | Nothing about the shape changes |
| `dimensions`, `blocks`, `materials`, `top_materials`, `levels` | **kept from the existing file** | This call did not rebuild. Recomputing them would let a redraw quietly restate the build's own facts |
| `drop`, `renderer`, `deepslate` | **taken from this call** | They say what drew the newest pictures in the directory. A drop that does not match is refused before anything is drawn (below), so this can only ever be a renderer or deepslate bump |
| `views` | existing, with the drawn names replaced in place; names not seen before appended in the order asked | A dict update keeps the default-set order `build` wrote, so a diff of two sidecars is a diff of the pictures and not of their order |
| `unrendered` | recomputed; see below | The note's rule: a re-rendered view contributes its own entries and its old ones go away |
| `atlas_ms`, `total_ms`, `wall_ms`, `retries` | **taken from this call** | They are per-process facts. Summing them across calls would invent a measurement |
| `views_ms` | the sum of the per-view `ms` in the merged file | Each number in that sum is a real measurement, taken when that view was last drawn, and the invariant `views_ms == sum(views[*].ms)` that `build` writes stays true |

**The `unrendered` rule**, made mechanical. `unrendered` is job-level and names blocks, never views
(D9), so per-view attribution has to be computed in Python; Node is not asked and is not changed.
An undrawable block name belongs in the merged list when either

- the call that just ran named it (it is in this call's result), or
- some view that was **not** re-rendered still shows it: the name appears in
  `materials(clipped(grid, parse_view(view)))` and it was in the existing file's list.

Counts come from the two lists (both counted over the same grid, so they agree). Order is the
existing file's order for the names that survive, then the new names in the order the renderer named
them, so a redraw that changes nothing leaves the list byte-identical.

This is sound because the undrawable set is knowable: the default set always contains at least one
unclipped view (`iso_045`, `top`), so the list `build` wrote covers the whole build, and a name that
neither this call nor any surviving view can show is a name whose only picture was just replaced.

**One guard before anything is drawn.** If the existing sidecar's `drop` is not the drop of the
asset cache this call would render against, the call is refused with one line. Mixing two drops
inside one iteration makes `views.json`'s single `drop` field a lie about half its pictures, and
ADR-015 says one drop at a time.

**`job.json` is overwritten**, and that is the accepted cost. Node is handed one job per process
(D11) and `write_job` puts it in the output directory; after a redraw, `renders/job.json` is the job
that drew the named views, not the whole set. `views.json` is the record of what is in the
directory, and the whole set is reproducible with `baumeister render <run> --views <the names in
views.json>`. Keeping two job files, or naming them by call, would add a parameter to two functions
for a file nobody reads twice.

## Deviations from the decisions doc

- **D3 is followed as written.** `build` renders the fixed default set; `render` re-renders any
  named view without rebuilding.
- **The launch note's scope line is exceeded by two files**, and the note wins over itself here
  because its own "reuse it and reimplement nothing" is what forces it. `src/baumeister/run.py`
  gains `latest_iteration`, next to the `latest_run` the note points at, because run layout is that
  module's whole subject. `src/baumeister/pipeline.py` gains `render_run`, because composing a run
  directory, a schematic read and the renderer is what that module does for `build`, and
  `render/iteration.py`'s own docstring states that the render package must not learn the run
  layout. Putting either in `render/` would make the package a composition root and contradict a
  design statement step 5 landed and had reviewed.
- **The flat names are refused rather than drawn**, taking the note's second branch: `build` writes
  no flat picture into a run, `diagram_png` has no caller in `src/`, and `ViewRecord` cannot hold a
  view with no camera. A line goes in the work order's ledger.
- **D12 is not extended.** No field is added to `views.json`. The `render` block after a partial
  redraw describes the last call, which is documented in `docs/12-rendering.md` rather than encoded
  in a new key.

## Decisions made during planning

The run was non-interactive, so these were settled here rather than asked.

- **D-P1 The run is a positional, optional argument**, `baumeister render [RUN] --views a,b,c`, not
  a `--run` option. D3 and the work order both spell it `baumeister render <run>`, and `build`
  already takes its subject positionally. Defaulting to the newest run under `runs/` when it is
  omitted is the launch note's instruction and matches `query`.
- **D-P2 No `--runs` option.** `query` has none; the root is `BAUMEISTER_RUNS_DIR` or `./runs`
  through `default_runs_root()`, which is what the tests drive.
- **D-P3 `--views` is one required comma-separated option.** Entries are stripped and empty ones
  dropped, so `a, b` and `a,,b` work; a list that is empty after that is refused with one line.
  Duplicates are left to the job writer, which already refuses them.
- **D-P4 stdout gets the run path first, then each picture drawn**, which is `build`'s shape. The
  run path is the disambiguation that matters when `RUN` was omitted. `views.json`'s path is not
  printed, because `build` does not print it either and it is one join away.
- **D-P5 A latest iteration with no `views.json` is refused**, not given a fresh one. Writing one
  would mean deriving the iteration-level facts from the schematic and presenting them as if
  `build` had measured them, which is precisely the failure mode the step exists to prevent.
- **D-P6 The sidecar reader re-derives `camera` and `clip` from the view name** and reads only the
  measured fields from the file, because `_record` already writes them that way and the name is the
  view's identity. A key that is not a textured view name is refused.
- **D-P7 `read_views_json` ignores `top_materials` on the way in** and recomputes it on the way out
  from `materials`, which `as_dict` already does. `top_materials` is a total order over the
  histogram (`views/stats.py:30`), so the round trip is byte-stable.

## Phase 1: Read a sidecar back, and merge into it

The step's whole risk is in the merge, and it is pure: two `ViewsSidecar` values and a grid in, one
`ViewsSidecar` out. Doing it first means the rules are proved with no Node, no run directory and no
CLI in the way, and the two phases after it are wiring.

### Changes

#### The render package's refusals

**File**: `src/baumeister/render/errors.py`
**Change**: one more error, beside `RendererMissing` and `RenderFailed`.

```python
class SidecarInvalid(RenderError):
    """A views.json is missing, unreadable, or not the schema this build of baumeister reads."""
```

#### The sidecar reader

**File**: `src/baumeister/render/sidecar.py`
**Change**: `read_views_json(path) -> ViewsSidecar`, the inverse of `write_views_json`, strict in
the shape `run.read_manifest` is strict: every refusal names the file and the field, and a schema
that is not `VIEWS_SCHEMA` is refused by number rather than half-read. `camera` and `clip` are
re-derived from each view's name through `parse_view` (D-P6); a key that is not a `TexturedView`
name is refused. `top_materials` is ignored (D-P7).

```python
def read_views_json(path: Path) -> ViewsSidecar:
    """The inverse of write_views_json. Raises SidecarInvalid naming the file and the field."""
```

#### The merge

**File**: `src/baumeister/render/sidecar.py`
**Change**: one module-level function carrying the rules from Approach. `drawn` is an ordinary
`ViewsSidecar` built by `ViewsSidecar.of` over the job and result of the redraw, so there is one
constructor and the merge is the only new rule.

```python
def merged(existing: ViewsSidecar, drawn: ViewsSidecar, grid: Grid) -> ViewsSidecar:
    """`existing` with the views `drawn` holds replaced, and the build's own facts untouched.

    Kept from `existing`: dimensions, blocks, materials, levels. Taken from `drawn`: drop,
    renderer, deepslate, atlas_ms, total_ms, wall_ms, retries. `views_ms` is the sum over the
    merged views, so it stays the sum of the numbers in the file. `unrendered` is recomputed:
    what `drawn` named, plus what a view that was not redrawn still shows.
    """
```

`unrendered` is computed with what `views/` already exports and nothing else:

```python
kept = {
    name
    for view in views
    if view not in drawn.views
    for name in materials(clipped(grid, parse_view(view)))
    if name in dict(existing.unrendered)
}
```

#### The package surface

**File**: `src/baumeister/render/__init__.py`
**Change**: export `SidecarInvalid`, `read_views_json` and `merged`, keeping `__all__` sorted as it
is today.

### Success criteria

Automated:

- [x] `uv run pytest tests/test_render_sidecar.py` passes
- [x] A round-trip test: a sidecar written by `write_views_json` and read back by
      `read_views_json` is equal to the original, and writing the result again gives identical bytes
- [x] A merge test: with a seven-view sidecar and a one-view redraw, the six untouched records are
      identical objects by value, the seventh is the new one, and `dimensions`, `blocks`,
      `materials`, `top_materials` and `levels` are byte-identical in the written file
- [x] A timing test: `render.views_ms == sum(views[*].ms)` after the merge, and `atlas_ms`,
      `total_ms`, `wall_ms` and `retries` are the redraw's
- [x] An `unrendered` test over a grid with a planted undrawable name: re-rendering the only view
      that showed it and getting an empty list back drops it; re-rendering a view that never showed
      it while an unclipped view survives keeps it; a name the redraw newly names is appended
- [x] Refusal tests: a missing file, a non-JSON file, schema 2, a view key that is not in the D8
      grammar, a flat view key, and a `render.retries[].kind` outside the four `FailureKind` values,
      each a `SidecarInvalid` naming the file and the field
- [x] `uv run pyright` is clean

Manual: none.

### Missions

- M1 · sidecar reader and merge
  class: specified · deterministic
  taste: med · difficulty: med
  writes: `src/baumeister/render/sidecar.py`, `src/baumeister/render/errors.py`,
  `src/baumeister/render/__init__.py`, `tests/test_render_sidecar.py`
  pattern: `src/baumeister/run.py` (`read_manifest` and its `_problem` helpers) for the reader;
  `src/baumeister/render/sidecar.py` itself for the shape it inverts
  forbid: no change to `write_views_json`'s output bytes, no new `views.json` field, no import of
  `baumeister.run`, `baumeister.query` or `subprocess` into `render/sidecar.py`
  stop: Phase 1 Automated criteria
  depends on: none

## Phase 2: Draw named views again into an iteration that exists

With the merge proved, this is the second verb on the iteration: the same retry rule, the same
timing, the same writer, pointed at a sidecar that is already there. Still plain paths, so the
render package learns nothing about run directories.

### Changes

#### The second verb

**File**: `src/baumeister/render/iteration.py`
**Change**: `render_again`, beside `render_iteration`, sharing `_drawn`.

```python
def render_again(
    grid: Grid,
    names: Sequence[str],
    renders: Path,
    *,
    sidecar_directory: Path | None = None,
    source: str | None = None,
    cache: AssetCache | None = None,
    report: Callable[[str], None] | None = None,
) -> ViewsSidecar:
    """Draw these views into `renders`, merge them into the views.json beside them, write it back.

    Reads the sidecar first, so a directory that was never rendered is refused before a picture is
    drawn. Raises SidecarInvalid when there is no views.json to merge into or it cannot be read,
    RenderError when it was drawn against a different drop, UnknownView on a name outside D8, and
    RenderFailed when the renderer failed and there is no retry left.
    """
```

Order inside it: read the existing sidecar, check the drop against
`cache if cache is not None else default_cache()`, draw through `_drawn` with the same retry budget,
build `drawn = ViewsSidecar.of(grid, job, result, directory=beside, wall_ms=..., retries=...)`,
`merged(existing, drawn, grid)`, write.

#### The retry line says what is being redrawn

**File**: `src/baumeister/render/iteration.py`
**Change**: `_drawing_it_again` takes what is being redrawn as an argument, so the default set says
"the default set" and a redraw says "the views asked for". Nothing else about the retry changes:
budget `RETRIES`, kinds `RETRY_KINDS`, one line on `report`, recorded in the sidecar.

#### The package surface

**File**: `src/baumeister/render/__init__.py`
**Change**: export `render_again`.

### Success criteria

Automated:

- [x] `uv run pytest tests/test_render_again.py` passes
- [x] Drawing one name into a directory the fake renderer already filled with the default set
      leaves seven PNGs on disk, replaces only the named one's bytes and record, and leaves the
      other six records equal by value
- [x] A name not in the default set is appended to `views` and its PNG exists
- [x] The retry still applies: a crash of kind `view` on the named view costs two attempts, lands
      the picture, says one line on `report` naming what is being redrawn, and records one entry in
      `render.retries`; a crash of kind `job` is never retried
- [x] A directory with no `views.json` raises `SidecarInvalid` naming the file, and no `job.json`,
      no PNG and no directory is created by the attempt
- [x] A sidecar whose `drop` differs from the cache's raises before the renderer is started
      (`fake_renderer.attempts == 0`)
- [x] `uv run pytest tests/test_render_iteration.py` still passes unchanged except for the retry
      line's wording
- [x] `uv run pyright` is clean

Manual: none.

### Missions

- M2 · render_again on an existing iteration
  class: specified · deterministic
  taste: low · difficulty: med
  writes: `src/baumeister/render/iteration.py`, `src/baumeister/render/__init__.py`,
  `tests/test_render_again.py`, `tests/test_render_iteration.py`
  pattern: `src/baumeister/render/iteration.py` (`render_iteration` and `_drawn`);
  `tests/test_render_iteration.py` for the fake-renderer test shape
  forbid: no change to `render/runner.py` or `render/job.py`, no import of `baumeister.run`,
  `baumeister.query` or `baumeister.pipeline`, no second retry budget
  stop: Phase 2 Automated criteria
  depends on: M1

## Phase 3: The command

The run layout and the composition, then one thin verb, then the doc. This is the phase a person
can run.

### Changes

#### Finding the latest iteration

**File**: `src/baumeister/run.py`
**Change**: `latest_iteration`, beside `latest_run`, and one error.

```python
class NoIteration(BaumeisterError):
    """A run holds no iteration directory to render into."""


def latest_iteration(run: RunDirectory) -> IterationDirectory:
    """The newest iteration the run's manifest lists, as a directory that exists.

    By the manifest rather than by a scan of `iter_*`: the manifest is the record of what a run
    holds, and a directory nobody wrote a row for is not an iteration. Raises NoIteration when the
    list is empty or the directory it names is not there.
    """
```

#### Composing the redraw

**File**: `src/baumeister/pipeline.py`
**Change**: `render_run`, beside `build_run`, and the module docstring widened to say that this is
where the CLI's two run-shaped verbs are composed.

```python
@dataclass(frozen=True)
class RenderResult:
    """What one redraw left on disk: the run, the iteration it went into, the merged sidecar."""

    run: RunDirectory
    iteration: IterationDirectory
    views: ViewsSidecar
    drawn: tuple[str, ...]

    @property
    def renders(self) -> tuple[Path, ...]:
        """Only the pictures this call drew, in the order they were asked for."""


def render_run(
    run: Path | None,
    names: Sequence[str],
    *,
    runs_root: Path | None = None,
    report: Callable[[str], None] | None = None,
) -> RenderResult:
    """Draw these views into the latest iteration of `run`, or of the newest run under `runs_root`.

    Resolves in this order, so each failure is one line about the thing that is actually missing:
    the run directory, its latest iteration, and the build read back out of `final.schem` (D16).
    Nothing is written until the renderer succeeds.
    """
```

It reads the grid through `baumeister.query.read_run`, which is already the one reader of a
finished run, and calls `render_again(grid, names, iteration.renders_path,
sidecar_directory=iteration.path, source=..., report=report)`.

#### The verb

**File**: `src/baumeister/cli.py`
**Change**: one command, additive, in the shape of `build` and `query`, with its arguments as
module-level `Final` constants like every other option in the file.

```python
@app.command("render")
def render(
    run: Path | None = RENDER_RUN_ARGUMENT,
    views: str = VIEWS_OPTION,
) -> None:
    """Draw named views into the latest iteration of a finished run, without rebuilding it.

    Names are the D8 grammar: iso_045, top, cut_y04, sec_z05_s. The run defaults to the newest
    under ./runs. Each view replaces its own record in views.json and leaves the rest alone.
    """
```

The body is `cli_errors()`, split the list, call `render_run`, print the run path and then each
render path on stdout, with `report` writing to stderr as `build` does.

#### The reader-facing account

**File**: `docs/12-rendering.md`
**Change**: a `## Re-rendering` section after `## views.json`: what the command does, the merge
rules as a short table, what happens to `job.json`, and that flat names have no home in a run yet.
The one sentence in `## The default set` that says "Any other view is asked for by name through
`baumeister render` (P2 step 6)" drops its "(P2 step 6)".

#### The ledger

**File**: `docs/work/p2.md`
**Change**: one dated line recording that `build` writes no flat picture into a run, so `render`
refuses `elev_<side>` and `plan_yNN` rather than inventing a home for them, and that giving them one
is a D12 question whenever the coverage sheet or the gate asks for it. Status table row 6 is left to
`factory land`.

#### A run with an iteration, for the tests

**File**: `tests/conftest.py`
**Change**: a `rendered_run` fixture beside `run_directory`: the same run, plus a manifest carrying
the `iter_01` row, `write_iteration`, and `render_iteration` through the fake renderer. Returns the
run path. `run_directory` is left exactly as it is, because `query`'s tests depend on a run without
one.

### Success criteria

Automated:

- [x] `uv run pytest tests/test_cli_render.py` passes
- [x] `baumeister render <run> --views iso_090` exits 0, prints the run path and then the one PNG
      path on stdout, and the file and its record exist afterwards
- [x] With `BAUMEISTER_RUNS_DIR` pointing at a root with two runs, `--views top` with no run
      argument picks the newer one and says so on stdout
- [x] `--views iso_090, cut_y03` (with the space) draws both, and their records are appended after
      the default set's in `views.json`
- [x] Each of these is exit 1, one line on stderr, nothing on stdout and no traceback: a path that
      is not a run, a run whose manifest lists no iteration, an iteration with no `views.json`,
      `--views nope`, `--views plan_y01`, `--views top,top`, `--views ""`
- [x] `uv run pytest tests/test_run.py` covers `latest_iteration`: the row the manifest names, a
      run with an empty list, and a row naming a directory that is not there
- [x] `uv run pytest -m "not paste and not assets"` passes
- [x] `uv run ruff check .`, `uv run ruff format --check .` and `uv run pyright` are clean

Manual (needs Node and the asset cache):

- [x] `uv run baumeister build fixtures/hut.py --seed 1`, then
      `uv run baumeister render <that run> --views iso_090,cut_y02`: two new PNGs in
      `iter_01/renders/`, both readable and showing the hut, `views.json` holding nine views with
      the original seven untouched, and `blocks`, `materials` and `levels` unchanged.

### Missions

- M3 · the run verb end to end
  class: specified · deterministic
  taste: med · difficulty: med
  writes: `src/baumeister/run.py`, `src/baumeister/pipeline.py`, `src/baumeister/cli.py`,
  `tests/test_cli_render.py`, `tests/test_run.py`, `tests/conftest.py`, `docs/12-rendering.md`,
  `docs/work/p2.md`
  pattern: `src/baumeister/cli.py` (`build` and the `query` verbs) and `tests/test_cli_query.py`
  (the `refused` helper and the stdout/stderr split)
  forbid: no change to `render/`, `renderer/`, `views/`, `query/`, `.github/`, `fixtures/`, or to
  the `run_directory` fixture; no new CLI option beyond the run argument and `--views`; no
  manifest rewrite
  stop: Phase 3 Automated criteria
  depends on: M2

## Validation Commands

In order, fastest first.

- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run pyright`
- `uv run pytest -m "not paste and not assets and not render"` (the fast lane: about 1200 tests in
  seconds, no Node, no cache, no container)
- `uv run pytest tests/test_render_sidecar.py tests/test_render_again.py tests/test_cli_render.py
  tests/test_run.py tests/test_render_iteration.py` (the new and changed tests, named)
- `uv run pytest -m "not paste and not assets"` (the baseline gate; it also picks up the `render`
  marker, whose tests skip cleanly when Node or the asset cache is absent)

Omitted, with the reason:

- `uv run pytest -m paste` is **not** run: nothing here touches the registry, the finalizer, the
  schematic writer or delivery. The schematic is only read, through the reader `query` already uses.
- `uv run pytest -m assets` is **not** run: the asset cache is untouched. The render path passes its
  root and its drop through and reads neither.
- `uv run baumeister render ...` is **not** a validation command: it needs Node and the asset cache,
  which the validator cannot assume. It is in Manual test steps instead.
- No production build gate is configured for this repo, so none is run.

## Testing

The tests sit at the three seams from Approach, and each one can fail on its own.

- `tests/test_render_sidecar.py` (new): the reader, the round trip and every merge rule, as plain
  values. No disk beyond `tmp_path`, no subprocess. Prior art for the strict-reader tests is
  `tests/test_run.py`'s manifest refusals; prior art for the value assertions is
  `tests/test_render_job.py`.
- `tests/test_render_again.py` (new): the redraw against `tests/fake_renderer.py` through the
  `fake_renderer` fixture, in the shape of `tests/test_render_iteration.py`, which already proves
  all four retry cases that way. No Node and no asset cache anywhere in it.
- `tests/test_cli_render.py` (new): the wiring only, in the shape of `tests/test_cli_query.py`:
  exit codes, what lands on stdout against what lands on stderr, which run is read when none is
  named, and that every refusal is one line with no traceback. Its `refused` helper is
  `test_cli_query.py`'s.
- `tests/test_run.py` (extended): `latest_iteration`, beside the `latest_run` tests step 7 added.

Phase 1 is the architectural half and its tests are written before the implementation: the merge
rules in the Approach table are the test list.

Nothing here needs the `render` marker. The whole step is provable in the fast lane, which is what
makes the one manual step at the end a confirmation rather than the only evidence.

## Migration notes

None. No schema changes, no `views.json` field is added or given a new meaning, and every run on
disk today is readable by the new reader: `read_views_json(write_views_json(x))` is the round trip
the tests pin, and a run written by step 5's `build` is exactly what the tests read.

## Manual test steps

1. `uv run baumeister build fixtures/hut.py --seed 1`. Note the run path it prints and open
   `iter_01/views.json`: seven views, `blocks` 222, `unrendered` empty.
2. `uv run baumeister render <that run> --views iso_090`. It prints the run path and one PNG path.
   Open the PNG: the hut from due east-ish, same scale as `iso_045`, same background.
3. Open `views.json` again: eight views, `iso_090` appended after `sec_z05_s`, the other seven
   records unchanged, `dimensions`, `blocks`, `materials`, `top_materials` and `levels` unchanged,
   `render.views_ms` equal to the sum of the eight `ms` values, `render.wall_ms` now the redraw's.
4. `uv run baumeister render --views cut_y02` with no run argument, from the repository root. It
   picks the same run (the newest under `runs/`) and says so on the first line.
5. `uv run baumeister render <that run> --views plan_y01`: one red line saying a flat view is drawn
   by Python and naming the textured names, exit 1, nothing drawn.
6. `uv run baumeister render /tmp --views top`: one red line saying what is missing, exit 1.

## Status notes

- 2026-09-18 Implemented in three commits inside a non-interactive Factory `implement` phase.
  Every Automated criterion and every Validation Command passed. The Manual step is checked
  because this phase ran it rather than deferring it: `build fixtures/hut.py --seed 1` then
  `render <run> --views iso_090,cut_y02` against the real Node renderer and the 26.2 asset cache.
  Both PNGs were opened and read (the hut from due east, and a dollhouse cut two courses up
  showing the floor and the inner walls); `views.json` held nine views with the original seven
  byte-identical, `dimensions`, `blocks`, `materials`, `top_materials` and `levels` unchanged,
  `views_ms` 639 equal to the sum of the nine `ms` values, and `wall_ms` 526 the redraw's rather
  than the build's 798. The four refusals were run by hand too and each is one line and exit 1.
- 2026-09-18 Written and approved in one pass inside a non-interactive Factory `plan` phase. Every
  decision the procedure would have asked about is under "Decisions made during planning"; the two
  files outside the launch note's scope line are argued under "Deviations from the decisions doc".
