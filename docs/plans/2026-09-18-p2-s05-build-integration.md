---
type: plan
title: Build integration
date: 2026-09-18
status: approved
work-order: docs/work/p2.md, step 5
phase: P2
upstream:
  - docs/work/p2.md, step 5
  - docs/decisions/2026-09-18-p2-renderer.md (D3, D8, D10, D12, D15)
  - docs/work/p2.md Ledger (the four owed step-5 lines, the measured flake rate, the measured
    render times, the xvfb stream merge)
  - docs/plans/2026-09-18-p2-s03-slicing.md (levels, sections, build space)
  - docs/plans/2026-09-18-p2-s04-view-contract.md (the job seam this calls)
  - docs/08-decisions.md (ADR-003, ADR-013, ADR-014, ADR-015)
tags: [plan, build, renderer, run-directory, iterations, views-json]
---

# Plan: Build integration

Today `baumeister build` prints one line: a directory holding a manifest, a prompt, an event log
and `final.schem`. Nobody can see what was built without a second command that does not exist
yet. After this step, one `build` leaves a run the agent can look at: `iter_01/` beside the
schematic, holding a copy of the blueprint that made it, a `renders/` folder with the default set
of textured pictures (the four isometric views, the top-down view, one dollhouse cutaway per
detected storey and one section through the middle of the long axis), and `views.json` saying what
each picture is and what the build is made of. The command prints the run path and every render
path, so the agent's next move is to read them. A renderer that falls over still fails the build
and takes the directory with it, with one guard: a picture whose draw crashes is drawn again once
before the build is called dead, because the render lane flakes about one run in thirty and
throwing away a good build and its schematic over a transient is the worse trade.

**Sources**:

- `docs/decisions/2026-09-18-p2-renderer.md`: **binding**. D3 (`build` renders a fixed default
  set), D8 (the grammar, and which names the default set holds), D10 (`iter_01/` with the
  blueprint copy, `renders/` and `views.json`; the manifest's iteration list gets its first row;
  `final.schem` stays at the run root), D12 (the `views.json` schema), D15 (render time is a
  target, not a test; `build` prints the run path and every render path; a renderer failure fails
  the build and removes the run directory).
- **The operator's launch note**, which amends the decisions doc where they differ and is recorded
  under Deviations: the one-retry guard on a crashing view, its visibility on stderr and in
  `views.json`, the rule that a `job` or `assets` failure is never retried, and the four owed
  ledger lines paid here. Where the note and D15 disagree, the note wins.
- `docs/work/p2.md` Ledger: the measured flake (twice in about seventy lane runs, the deepslate
  renderer constructor throwing inside Node, not reproducible in fifty controlled repeats); the
  measured timings (seven views of the hut in 470 ms in one process, atlas 7 ms, largest image
  693 px and 248 KB), which say D15's ten seconds is not at risk and that the number to record is
  the measured one; the owed step-5 lines; the owed P1 line on the rich help test.
- `docs/03-architecture.md`: the run directory layout this finally fills in, and the Renderer
  section the new documentation page hangs off.
- `docs/glossary.md`: **Iteration**, **Default set**, **View**, **Dollhouse cutaway**,
  **Section**, **Level**, **Render lane**, **Unrendered**. This plan uses those nouns and adds
  none.

## Current state

Everything below was read or run on this checkout today.

### The pipeline stops at the schematic

- `build_run` (`src/baumeister/pipeline.py:30`) is load, build, refuse an empty grid, finalize,
  `write_run`, deliver. The delivery is wrapped so that any failure removes the directory the call
  created (`pipeline.py:65-69`). There is no render stage and nothing writes an iteration.
- `write_run` (`src/baumeister/run.py:199`) creates `<root>/<stamp>-<slug>/` and writes
  `manifest.json`, `prompt.txt` and `events.jsonl`; the Delivery writes `final.schem`
  (`run.py:134`). `Iteration` exists (`run.py:66`) and every manifest written so far carries an
  empty list (`run.py:95`), which `read_manifest` reads back strictly (`run.py:219`).
- The CLI's `build` (`src/baumeister/cli.py:89-106`) prints exactly one line, the run path.
  `tests/test_cli_build.py:43-48` asserts that one line, so the helper every CLI build test goes
  through changes with this step.
- `fetch_assets` already shows the house pattern for a command that has something to say while it
  works: a `report: Callable[[str], None] | None` argument, defaulted to silence
  (`src/baumeister/assets/fetch.py:216-218`), with the CLI passing `typer.echo`
  (`cli.py:80`).

### The renderer seam is finished and unused by the engine

- `render_views(grid, names, out_dir, cache=..., source=...)` writes one job, runs one Node
  process for the whole list and returns `(Job, JobResult)` (`render/runner.py:146`).
  `ViewsSidecar.of(grid, job, result, directory=...)` turns those into D12's facts and
  `write_views_json` writes them (`render/sidecar.py:102`, `render/sidecar.py:161`).
- A failure comes back as `RenderFailed`, carrying the renderer's own `RenderFailure` when the
  renderer named a reason: a `kind` of `job`, `assets`, `view` or `renderer`, the view it was
  drawing, the message and the stack, with `frame()` for the first stack frame
  (`render/job.py:203-262`). `renderer/src/headless.ts:79-131` is what produces it: every throw
  inside a draw is re-thrown as kind `view` naming that view, and anything else becomes kind
  `renderer` (`renderer/src/errors.ts:26-40`).
- **A view that throws aborts the whole job.** `renderJob` maps over the view list
  (`renderer/src/headless.ts:46`), so a crash on view five means no result JSON at all, even for
  the four pictures already written. Any retry policy in Python has to live with that.
- `_finished` (`render/runner.py:209`) uses `subprocess.run(..., timeout=TIMEOUT_SECONDS)` with
  `RENDER_SCRIPT = ("npm", "run", "--silent", "render", "--")`. On a timeout Python kills `npm`
  only, and `npm` has already spawned `xvfb-run`, which has spawned `node`; both survive. That is
  the owed line.
- `Spoken.of` and `RenderFailure.of` are pure parsers of the renderer's stdout
  (`render/runner.py:82`, `render/job.py:226`) whose only tests sit in `tests/test_render_lane.py`,
  which is marked `render` whole. On a machine without Node they are untested. That is the other
  owed line.
- The render lane's own test doubles already replace `RENDER_SCRIPT` with a shell command
  (`tests/test_render_lane.py:73-104`), so the process boundary is where this repo already fakes
  the renderer.

### The default set is derived in a script, not in the engine

- `scripts/render_views.py:33-42` holds `view_names(grid)`: four isometric azimuths, `top`, one
  `cut_y<NN>` per detected level and one `sec_<axis><NN>_<side>`. Its own docstring says the
  derivation belongs with `build` and is parked there until this step.
- The parts it is built from are all pure and already exported: `detect_levels`
  (`views/levels.py:67`) with the corrected clause from step 3, `default_section`
  (`views/levels.py:96`), and `label` for a name's zero padding (`views/space.py:88`).
- Measured on this checkout, at seed 1: `fixtures/hut.py` is 9x5x10, 222 blocks, and its default
  set is exactly `iso_045, iso_135, iso_225, iso_315, top, cut_y04, sec_z05_s`, which is the list
  the render lane already renders as `HUT_NAMES` (`tests/test_render_lane.py:47-55`).
  `fixtures/gate_p1.py` is 13x2x18, 46 blocks, detects no level, and its default set is the same
  list without the cutaway: six names. So both the with-cutaway and the without-cutaway shapes are
  already in the fixtures folder.

### Lanes

- `uv run pytest -m "not paste and not assets and not render"` is 1169 tests in 2.9 seconds.
  Nothing in it starts Node.
- `tests/test_cli_build.py::test_the_help_lists_every_option` (`:202`) reads typer's rich-rendered
  help. It passes today only because `ci.yml` exports `NO_COLOR`, `TERM=dumb` and `COLUMNS=200`
  for every job, and because this environment is not a tty. In a coloured or narrow terminal the
  option names it greps for can arrive wrapped or wearing escape codes. That is the owed P1 line.
- `renderer/package.json:3` is still `version: 0.1.0`, though step 4 gave the package its whole
  camera set, the placeholder and the budget. The result JSON reports that version and
  `views.json` records it, so every run so far is stamped with a version that does not describe
  what drew it.
- No page under `docs/` describes `src/baumeister/render/`, the `npm run render` script or the
  `render` marker. `renderer/README.md` documents the Node package from the inside; nothing
  documents the engine's half or the seam between them.

## End state

- `baumeister build fixtures/hut.py` writes a run directory holding `manifest.json`,
  `prompt.txt`, `events.jsonl`, `final.schem` and `iter_01/`. `iter_01/` holds `blueprint.py` (a
  byte copy of the source that was run), `renders/` with one PNG per name in the default set, and
  `views.json` (D12 schema 1) beside them. `job.json`, the exact input that drew the pictures,
  sits in `renders/` where the renderer left it.
- The manifest's iteration list has one row, `{"index": 1, "directory": "iter_01"}`, and
  `read_manifest` reads it back unchanged.
- The command prints the run path on stdout, then every render path, one per line, in the order
  the default set names them. Nothing else goes to stdout.
- `views.json` records what D12 asks for plus the wall-clock milliseconds the render cost the
  engine and the list of retries, which is empty on a clean run.
- A renderer failure fails the build and removes the whole run directory, schematic included, as a
  failed delivery does. The exception: the first failure whose kind is `view` or `renderer` is
  said on stderr, the default set is drawn again, and the retry is recorded in `views.json`. A
  second failure of any kind fails the build. A failure whose kind is `job` or `assets` is never
  retried.
- A renderer that outlives its timeout no longer leaves an orphaned `xvfb-run` and `node` behind:
  the child is started in its own process group and the group is killed.
- `Spoken.of` and `RenderFailure.of` are covered in the fast lane.
- The whole of `build` above the Node process is covered in the fast lane, through a fake renderer
  that speaks the same job and result contract, so a developer with no Node and no asset cache
  still has the run layout, the manifest row, the retry and the cleanup under test. The real thing
  end to end is one test in the render lane.
- `baumeister build` now needs Node and the asset cache, because a build that cannot be looked at
  is not a build (D3, D10). When either is missing the renderer says so by name and the build
  fails with that one line.
- `docs/12-rendering.md` describes how a picture gets made, `docs/03-architecture.md`'s run
  directory shows what `build` actually writes, and the four owed step-5 lines are gone from the
  P2 ledger.

## Not doing

- **`baumeister render <run> --views a,b,c`** is step 6. Nothing here re-renders into an existing
  run, and no CLI verb is added.
- **`query`** is step 7, the coverage sheet is step 8, the gate fixtures are step 9.
- **Flat views in the default set.** D8's default set is the textured names only. `plan_yNN` and
  `elev_<side>` are drawn by Python through `diagram_png` and are the text and diagram channel
  step 7 owns.
- **`build --into <run>`, or any second iteration.** D10 defers appending to P4. The index is a
  constant here and the layout is fixed so no run on disk is migrated later.
- **A `--no-render` flag.** D3 says `build` renders the default set; an escape hatch would give
  the agent a way to produce a run it cannot look at, which is the thing P2 exists to end.
- **A pre-flight check for Node or the asset cache.** The renderer's own refusal already names the
  fix ("fill the asset cache with `uv run baumeister assets fetch`"), and a second copy of that
  knowledge in Python would drift from it. The cost of learning late is one deleted run directory
  and about two seconds.
- **Retrying a renderer that died on a signal without naming a reason.** No instance has been
  measured; the flake that has been measured arrives as a parsed `view` failure. When a signal
  death is measured, the exit code is already in the message and the rule is one line to widen.
- **Touching `.github/workflows/`.** The render lane already runs `uv run pytest -m render` and
  `scripts/render_views.py`, and both keep working. `paste.yml` is out of scope by the launch
  note.
- **Changing `views.json`'s schema number.** See D12 under Deviations.

## Approach

The step adds one stage to the pipeline and nothing to the architecture. The seams are the ones
step 3 and step 4 left:

- **`views/`** stays the package that knows names, clipping and arithmetic and starts no process.
  It grows `default_views(grid)`, the policy "which pictures does a first look consist of", because
  that is a question about a build's shape, answerable without Node, and step 6 and `query` will
  both ask it. This is the move of `scripts/render_views.py:33` into the engine that its own
  docstring asks for.
- **`run.py`** stays the module that knows what a finished run leaves on disk. It grows the
  iteration layout: the directory name, the blueprint copy, the `renders/` folder and where
  `views.json` sits. It learns nothing about pictures.
- **`render/`** stays the only package that knows a subprocess exists. It grows
  `render_iteration(grid, renders, ...)`: ask `views` for the default set, run the job, retry
  once if the renderer crashed, write the sidecar, hand back the facts. It takes plain paths,
  never a `RunDirectory`, so the dependency runs one way and step 6 can point it at an iteration
  it did not create.
- **`pipeline.py`** stays the thin orchestrator: after the delivery, write the iteration directory,
  render into it, and let the existing `except BaseException: rmtree` cover both. One `try`, one
  cleanup rule, which is what makes D15's "as a failed delivery does" literally true.
- **`cli.py`** stays the printer.

Two shapes are worth stating because they are decisions rather than plumbing.

**The retry is one redraw of the whole set, triggered by a named view.** Node's result is
all-or-nothing: a view that throws aborts the job and no result arrives for the pictures already
drawn, so Python cannot merge a one-view retry into a partial result without inventing a
partial-result protocol and paying for a second atlas. The measured cost of drawing the whole set
again is about half a second of drawing on top of the process start, against a one-in-thirty
chance of throwing away a finished build. So the retry is view-level in the two ways that matter
(only a crash attributable to drawing earns it, and the view that crashed is named on stderr and
in `views.json`) and job-level in the one way that is cheap.

**The fast lane fakes the renderer at the process boundary, not behind a new interface.** The
engine gets no `Renderer` protocol: `Delivery` is an interface because ADR-003 says the schematic
writer is reachable only through it, and inventing a second interface only so tests can inject
would put a seam in the product that the product does not need. Instead `tests/fake_renderer.py`
is a Python script that reads a job file, writes stub PNGs and prints a schema 2 result, and the
fixture points `RENDER_SCRIPT` at it. Everything above the subprocess is then the real code: the
default set, the job writer, the retry, the sidecar, the iteration layout, the manifest row, the
cleanup. This is the double the render lane already uses (`tests/test_render_lane.py:73-104`),
one level up.

## Deviations from the decisions doc

- **D15, "a renderer failure fails the build and removes the run directory".** Kept, with one
  guard from the operator's launch note and the ledger line it rests on: the first failure whose
  kind is `view` or `renderer` is retried once. A second failure fails the build and removes the
  directory as written. A `job` or `assets` failure is never retried, because those say the input
  or the install is wrong and a second attempt would fail identically, more slowly. The reason for
  the guard is measured, not assumed: twice in about seventy lane runs the deepslate renderer
  constructor threw inside Node, and it did not reproduce in fifty controlled repeats.
- **D12, "the `views.json` schema".** Two fields are added and the schema number stays 1:
  `render.wall_ms`, the milliseconds the render cost the engine including process start and any
  retry, which is the honest answer to D15's "records the render time" (Node's own `total_ms`
  cannot see the two and a half seconds of starting `npm`, `xvfb-run` and `node`); and
  `render.retries`, a list naming every view that had to be drawn twice, so a flake that becomes a
  pattern is discoverable rather than silently absorbed. `run.py:26-34` states the rule this
  follows: a field added with a safe default does not bump a schema, a field removed, renamed or
  given a new meaning does. Nothing in the engine reads `views.json` back yet, so no reader has to
  grow a branch.
- **D8, "one cut per detected level".** The cutaway for a level is taken at `Level.cut_y`, the
  ceiling over that storey, which is step 3's correction to D8's literal rule and is already
  recorded in the ledger. Two levels that resolved to the same cut height would ask for one name
  twice, which `render_views` refuses (`render/runner.py:246`), so the default set is deduplicated
  in order before it is handed over. No build in the fixtures folder does this; the guard costs
  one line and turns a crash into a missing picture.

Nothing else in D3, D8, D10 or D15 is departed from.

## Decisions made during planning

This step ran unattended, so these calls were made here rather than in a grill. Each one is a
place the inputs left a choice.

- **DP1. The manifest is written once, and carries `iter_01` before the pictures exist.** The
  alternative is writing the manifest, rendering, then rewriting it with the row. The row's content
  is known up front (`iter_01`, index 1) and a build whose render fails takes the whole directory
  with it, so a manifest that promises an iteration is never left behind without one. `write_run`
  stays the pure function of its arguments that `run.py:11-17` says it is.
- **DP2. The renders directory is `iter_01/renders/` and the job file lands in it.** D10 and
  `docs/03-architecture.md:46-58` both say `renders/`, and the job file is written by the runner
  into the directory it renders into. Leaving it there is what makes the pictures reproducible by
  hand (`render/runner.py:12-14`), and it is the only artifact in the run that is not listed in
  `views.json`, which the documentation page says.
- **DP3. `build_run` returns a `BuildResult`, not a `RunDirectory`.** The CLI has to print the
  render paths, and the alternative is re-reading the `views.json` the call just wrote, through a
  reader that does not exist. `FetchResult` (`assets/fetch.py:112`) is the house shape for a
  command result that carries more than one fact.
- **DP4. Only the paths go to stdout.** The run path, then the renders. `views.json` and the
  timing stay off stdout so the list an agent reads stays one kind of thing; the timing is in the
  sidecar and the retry notice is on stderr, where a warning belongs.
- **DP5. Process-group kill is TERM, then a short grace, then KILL.** `xvfb-run` cleans up its
  display lock on TERM; going straight to KILL leaves stale locks behind on a machine that times
  out repeatedly. The grace is five seconds against a 300 second timeout.
- **DP6. The retry counts once per build, not once per view.** A per-view budget on a whole-set
  redraw can thrash: eight views could mean eight redraws of eight views. One retry bounds the
  worst case at two passes and still covers the measured fault, which is a single low-rate crash.
- **DP7. The rich help test is hardened, not the help.** The help stays rich, because that is what
  a person sees; the test strips ANSI escapes and asks for a wide terminal, which is what makes it
  read the text rather than the formatting.
- **DP8. The owed parser-coverage line is paid too.** The operator listed four owed lines; the
  ledger carries a fifth for step 5, conditioned on "when step 5 next touches the render package",
  which this step does. It is a test move, it is cheap, and leaving it would mean the next step
  inherits it for no reason.
- **DP9. The new documentation is one standing page, `docs/12-rendering.md`, plus edits where the
  run directory is already described.** A rendering subsystem with a Node package, a job contract,
  a lane and a sidecar is a standing concern, not a working-record note, and `docs/README.md`'s
  table is where a reader looks for it.
- **DP10. `renderer/package.json` goes to `0.2.0`, not `0.1.1`.** Step 4 gave the package its
  camera set, the magenta placeholder, the image budget and the failure contract. That is a minor
  version of a private package, and the number is stamped into every `views.json`.

## Phase 1: The default set and the iteration layout

The two pure pieces, both in modules that know nothing about processes. Nothing calls them yet, so
this phase changes no behaviour and can be proved entirely in the fast lane. It comes first
because every later phase consumes one of the two.

### Changes

#### The default set

**File**: `src/baumeister/views/defaults.py` (new)
**Change**: D8's default set as a pure function of the grid, moved out of
`scripts/render_views.py:33`. It spells names with `names.py`'s own constants rather than with
literals, so a change to the grammar's padding cannot drift from the set that uses it.

```python
ISO_AZIMUTHS: Final = (45, 135, 225, 315)
"""D8's four isometric azimuths, in the order `build` renders and prints them."""


def default_views(grid: Grid) -> tuple[str, ...]:
    """The names `build` draws without being asked (D8): the four isometric views, `top`, one
    dollhouse cutaway per detected level, and one section through the middle of the longer
    horizontal axis.

    Every name is in build space and in the D8 grammar, so `parse_view(name).name == name` holds
    for each. Duplicates are collapsed in order: two levels that resolve to one cut height would
    otherwise ask the renderer for one picture twice, which it refuses. Raises EmptyBuild on an
    empty grid.
    """
```

**File**: `src/baumeister/views/__init__.py`
**Change**: export `ISO_AZIMUTHS` and `default_views`, keeping `__all__` sorted as it is.

#### The iteration directory

**File**: `src/baumeister/run.py`
**Change**: the layout D10 fixes, beside `RunDirectory`. The module gains no knowledge of pictures:
it makes the directories and copies the blueprint, and whoever renders fills `renders/`.

```python
ITERATION_PREFIX: Final = "iter_"
ITERATION_PAD: Final = 2
RENDERS_NAME: Final = "renders"
BLUEPRINT_NAME: Final = "blueprint.py"
FIRST_ITERATION: Final = 1


def iteration_name(index: int) -> str:
    """`iter_01`. Zero-padded to ITERATION_PAD digits and wider when it must be, the same rule
    `views/space.label` states for a view name: the padding is a minimum, not a width."""


@dataclass(frozen=True)
class IterationDirectory:
    """One pass of the agent loop on disk (D10): the blueprint that made it, the pictures, and
    the sidecar that says what they are."""

    path: Path
    index: int

    @property
    def blueprint_path(self) -> Path: ...
    @property
    def renders_path(self) -> Path: ...

    def row(self) -> Iteration:
        """The manifest row for this iteration: its index and its directory name."""


def write_iteration(run: RunDirectory, index: int, blueprint: Path) -> IterationDirectory:
    """Creates `<run>/iter_NN/renders/` and copies the blueprint in verbatim.

    The copy is the source that produced this iteration, byte for byte, because a run is
    archival and a blueprint that has been edited since is no longer what was built.
    """
```

`IterationDirectory` carries no `views_path`, and `run.py` learns no file name the render package
already owns. `VIEWS_NAME` stays where it is (`render/sidecar.py:43`), and the one place the two
halves meet is `pipeline.py`, which already imports both `run` and `delivery` for exactly this
reason. So the dependency still runs one way: `render` never imports `run`, and `run` never
imports `render`.

### Success criteria

Automated:

- [x] `uv run pytest tests/test_views_defaults.py tests/test_run.py` passes
- [x] `uv run pytest -m "not paste and not assets and not render"` passes
- [x] `uv run ruff check . && uv run ruff format --check . && uv run pyright` are clean
- [x] A test asserts `default_views` on `fixtures/hut.py` at seed 1 is exactly
      `("iso_045", "iso_135", "iso_225", "iso_315", "top", "cut_y04", "sec_z05_s")`, and on
      `fixtures/gate_p1.py` is the same list without `cut_y04`, because that build detects no
      level
- [x] A test asserts `parse_view(name).name == name` for every name of both fixtures, so the
      spelling cannot drift from the grammar
- [x] A test asserts `write_iteration` makes `iter_01/renders/`, copies the blueprint byte for
      byte, and that `IterationDirectory.row()` round-trips through `new_manifest` and
      `read_manifest`

Manual:

- none.

### Missions

- M1 · The default set and the iteration layout
  class: specified · deterministic
  taste: low · difficulty: low
  writes: src/baumeister/views/defaults.py, src/baumeister/views/__init__.py,
  src/baumeister/run.py, tests/test_views_defaults.py, tests/test_run.py
  pattern: src/baumeister/views/levels.py (the module shape and docstring voice for a pure
  function of the grid), src/baumeister/run.py (`RunDirectory`, `run_slug`, `_free_path` for the
  path-value shape), tests/test_views_levels.py (how a test reaches a fixture blueprint and
  asserts measured names)
  forbid: src/baumeister/pipeline.py; src/baumeister/cli.py; src/baumeister/render/**;
  renderer/**; .github/**; docs/**; scripts/**; fixtures/**; no
  new dependency; no subprocess; no change to `MANIFEST_SCHEMA` or `VIEWS_SCHEMA`; no literal
  view-name spelling in defaults.py that bypasses `names.py`'s constants
  stop: Phase 1 Automated criteria
  depends on: none

## Phase 2: The renderer's process group, and the owed parser coverage

The owed line that has nothing to do with the rest of the step, done on its own so it can be
proved on its own. A renderer that outlives its timeout currently leaves `xvfb-run` and `node`
running; after this it does not. The pure parsers that read the renderer's stdout move into the
fast lane at the same time, because both are `runner.py`'s business and both are cheap.

### Changes

#### Kill the group, not the child

**File**: `src/baumeister/render/runner.py`
**Change**: `_finished` starts the renderer in its own process group and kills the group on
timeout. `subprocess.run` is replaced by `Popen` plus `communicate`, and the function keeps
returning a `CompletedProcess` so `run_job` above it does not change.

```python
KILL_GRACE_SECONDS: Final = 5
"""How long the group gets to go down politely.

TERM first, because `xvfb-run` removes its display lock on the way out and a machine that times
out repeatedly would otherwise collect stale locks; KILL after, because a wedged GL stack is
exactly the case where politeness is not answered.
"""


def _finished(path: Path) -> subprocess.CompletedProcess[str]:
    """Run the renderer once and collect both channels.

    `start_new_session` puts npm, the `xvfb-run` it spawns and the `node` underneath it in one
    process group of their own, so a timeout can take the whole tree. `subprocess.run` kills only
    the process it started, which left an orphaned X server and renderer behind on every timeout.
    """
```

The timeout message keeps naming the file and the limit, and adds that the process group was
killed. `FileNotFoundError` from `Popen` keeps raising `RendererMissing` with the same text.

#### The parsers move into the fast lane

**File**: `tests/test_render_runner.py` (new, unmarked)
**Change**: the cases that prove `Spoken.of` and `RenderFailure.of`, moved out of
`tests/test_render_lane.py` where the `render` marker hides them: the merged-stack buffer, the
result behind merged noise, the multi-line reason, the stream with no schema line, and the
malformed payloads `RenderFailure.of` has to tolerate rather than throw on. These need neither
Node nor the asset cache; they already drive `run_job` through a shell replay
(`tests/test_render_lane.py:98-104`). The process-group test lives here too.

**File**: `tests/test_render_lane.py`
**Change**: delete the moved cases and the constants only they used. What stays is what needs a
real renderer.

### Success criteria

Automated:

- [x] `uv run pytest tests/test_render_runner.py` passes without Node, without
      `renderer/node_modules` and without the asset cache
- [x] `uv run pytest -m "not paste and not assets and not render"` passes and its count grows by
      the moved cases
- [x] A test proves the orphan is gone: `RENDER_SCRIPT` is replaced by a shell command that
      spawns a grandchild which records its own pid and sleeps, `TIMEOUT_SECONDS` is
      monkeypatched down to a couple of seconds, `run_job` raises `RenderFailed` naming the
      timeout, and the recorded pid is gone afterwards (`os.kill(pid, 0)` raises
      `ProcessLookupError` within a few seconds of polling)
- [x] `uv run ruff check . && uv run ruff format --check . && uv run pyright` are clean
- [x] `uv run pytest -m render` still passes on a machine with Node and the asset cache

Manual:

- none.

### Missions

- M2 · The process group and the parser tests
  class: specified · deterministic
  taste: low · difficulty: med
  writes: src/baumeister/render/runner.py, tests/test_render_runner.py,
  tests/test_render_lane.py
  pattern: src/baumeister/render/runner.py itself (the docstring voice, `_exited`, the way a
  refusal message is assembled), tests/test_render_lane.py (the `RENDER_SCRIPT` replay doubles
  and the buffer fixtures the new module inherits)
  forbid: src/baumeister/render/job.py; src/baumeister/render/sidecar.py;
  src/baumeister/render/iteration.py; src/baumeister/views/**; src/baumeister/run.py;
  src/baumeister/pipeline.py; src/baumeister/cli.py; renderer/**; docs/**; .github/**; no new
  dependency; no change to `RENDER_SCRIPT`'s contents or to `run_job`'s three outcomes and their
  order; no `psutil`; no retry logic here
  stop: Phase 2 Automated criteria
  depends on: none

## Phase 3: Rendering an iteration, with one retry

The render package learns to fill a directory: ask `views` for the default set, run the job, draw
the set again once if the renderer crashed, write the sidecar. This is the phase the flake guard
lives in, and it is provable without Node through a fake renderer that speaks the same contract.

### Changes

#### The retry, recorded

**File**: `src/baumeister/render/sidecar.py`
**Change**: the sidecar carries what the render cost the engine and what had to be drawn twice.

```python
@dataclass(frozen=True)
class RenderRetry:
    """One view the renderer crashed on and was asked to draw again.

    Kept in views.json so a one-in-thirty fault is discoverable in the artifact rather than only
    in whatever terminal happened to be open. `frame` is the first stack frame the renderer
    named, which is what says whether two flakes are the same flake.
    """

    view: str | None
    kind: FailureKind
    message: str
    frame: str | None

    @classmethod
    def of(cls, failure: RenderFailure) -> RenderRetry: ...
```

`ViewsSidecar` gains `wall_ms: int | None` and `retries: tuple[RenderRetry, ...]`, both keyword
arguments to `of` with safe defaults (`None` and `()`), so the existing callers in
`scripts/render_views.py` and the render lane keep working. `as_dict` writes them inside the
existing `render` object:

```json
"render": {
  "atlas_ms": 7,
  "views_ms": 470,
  "total_ms": 480,
  "wall_ms": 2980,
  "retries": [
    {"view": "cut_y04", "kind": "view", "message": "invalid palette index 9", "frame": "at ..."}
  ]
}
```

`VIEWS_SCHEMA` stays 1 (see Deviations). `tests/test_render_lane.py:582` replaces the whole
`render` object before comparing two runs, so the determinism test is unaffected by the new
fields.

#### Rendering into a directory

**File**: `src/baumeister/render/iteration.py` (new)
**Change**: the one function that combines the default set, the runner and the sidecar, and the
one place the retry policy lives. It takes a directory rather than a run, so the render package
still knows nothing about the run layout.

```python
RETRY_KINDS: Final = (FailureKind.VIEW, FailureKind.RENDERER)
"""The two failures that look like a crash rather than a wrong input.

`job` and `assets` say the job file or the install is wrong, and a second attempt fails
identically and more slowly. `view` is what the measured flake arrives as: the renderer named
the picture it was drawing when it threw.
"""

RETRIES: Final = 1
"""One redraw per build.

Node's result is all-or-nothing, so a retry redraws the whole set (`renderer/src/headless.ts`
maps over the view list and a throw takes the job with it). A budget per view could mean eight
redraws of eight views; one bounds the worst case at two passes, which is what the measured
fault needs.
"""


def render_iteration(
    grid: Grid,
    renders: Path,
    *,
    sidecar_directory: Path | None = None,
    source: str | None = None,
    cache: AssetCache | None = None,
    report: Callable[[str], None] | None = None,
) -> ViewsSidecar:
    """Draw the default set into `renders`, write `views.json` into `sidecar_directory`, and say
    what it cost.

    Two directories rather than one, because D10 puts the pictures in `iter_01/renders/` and the
    sidecar one level up in `iter_01/`. `views.json` records each file relative to itself
    (`sidecar.py:8-11`), so a run's sidecar says `renders/iso_045.png` and the script's flat
    output says `iso_045.png`, and both are right. `sidecar_directory` defaults to `renders` for
    the caller that wants them side by side.

    Raises RenderFailed when the renderer failed and there is no retry left, which is the caller's
    cue to remove the run (D15). A crash is retried once: `report` is told, in one line, that a
    view is being drawn again, and the retry is recorded in the sidecar.
    """
```

**File**: `src/baumeister/render/__init__.py`
**Change**: export `RETRIES`, `RETRY_KINDS`, `RenderRetry` and `render_iteration`.

#### The fake renderer

**File**: `tests/fake_renderer.py` (new)
**Change**: a Python script that stands where `npm run render` stands. It reads a job file, writes
one stub PNG per view into the job's `out_dir`, and prints one schema 2 result line on stdout. It
never reads an asset and never starts Node, so everything above the process boundary is under test
in the fast lane. Environment variables make it crash on demand:

- `FAKE_RENDERER_COUNTER`: a file it appends one line to per invocation, so a test can count
  attempts.
- `FAKE_RENDERER_CRASH_VIEW`, `FAKE_RENDERER_CRASH_KIND` (default `view`),
  `FAKE_RENDERER_CRASH_TIMES` (default 1): on the first N attempts, print a schema 2 failure of
  that kind naming that view, with a stack, and exit 1.

It echoes the job's `drop` and reports itself as renderer `fake`, so a `views.json` written in the
fast lane says plainly that Node never ran.

**File**: `tests/conftest.py`
**Change**: a `fake_renderer` fixture that points `RENDER_SCRIPT` at the script through
`sys.executable`, returns a handle with the attempt count and a way to arm a crash, and needs
neither the `populated_cache` nor the `renderer` fixture.

### Success criteria

Automated:

- [x] `uv run pytest tests/test_render_iteration.py` passes with no Node and no asset cache
- [x] A test renders the hut's default set through the fake and asserts: seven PNG files named
      after the seven names, `views.json` beside them with `schema: 1`, its `views` keyed in
      default-set order, `render.wall_ms` a whole number, `render.retries` empty
- [x] A test arms a `view` crash on `cut_y04` for one attempt and asserts: the call succeeds, the
      fake was invoked twice, `render.retries` holds one entry naming `cut_y04` with kind `view`
      and a frame, the report callback was given one line naming the view, and every picture is
      on disk
- [x] A test arms the same crash for every attempt and asserts `RenderFailed` after exactly two
      invocations
- [x] A test arms an `assets` crash and a `job` crash and asserts `RenderFailed` after exactly one
      invocation each, so a wrong input is never retried
- [x] `uv run pytest -m "not paste and not assets and not render"` passes
- [x] `uv run ruff check . && uv run ruff format --check . && uv run pyright` are clean

Manual:

- none.

### Missions

- M3 · Rendering an iteration, with the retry
  class: specified · deterministic
  taste: med · difficulty: med
  writes: src/baumeister/render/iteration.py, src/baumeister/render/sidecar.py,
  src/baumeister/render/__init__.py, tests/fake_renderer.py, tests/conftest.py,
  tests/test_render_iteration.py, tests/test_render_job.py
  pattern: src/baumeister/render/runner.py (`render_views`, the docstring voice, how a refusal is
  worded), src/baumeister/render/sidecar.py (the `as_dict` shape and the `of` constructor),
  src/baumeister/assets/fetch.py (the `report` callback defaulted to silence),
  tests/conftest.py (the fixture voice and the skip-or-fail rule the new fixture does not need)
  forbid: src/baumeister/render/runner.py (phase 2 owns it); src/baumeister/render/job.py;
  src/baumeister/views/**; src/baumeister/run.py; src/baumeister/pipeline.py;
  src/baumeister/cli.py; renderer/**; docs/**; .github/**; scripts/**; no new dependency; no bump
  of `VIEWS_SCHEMA` or `JOB_SCHEMA`; no retry of a `job` or `assets` failure; no more than
  `RETRIES` retries; no import of `baumeister.run` from the render package; no printing to stdout
  or stderr from the package (the `report` callback is the only voice)
  stop: Phase 3 Automated criteria
  depends on: M1

## Phase 4: `build` writes `iter_01`

The visible half. `build_run` grows a render stage, the CLI prints what it made, the script that
did this by hand becomes a caller, and the owed P1 help test is paid. After this phase the step's
done-condition holds: `fixtures/hut.py` produces a complete iteration.

### Changes

#### The pipeline

**File**: `src/baumeister/pipeline.py`
**Change**: one stage after the delivery, inside the existing cleanup, and a result that carries
what the CLI has to print.

```python
@dataclass(frozen=True)
class BuildResult:
    """What one build left on disk: the run, its first iteration, and what was drawn."""

    run: RunDirectory
    iteration: IterationDirectory
    views: ViewsSidecar

    @property
    def renders(self) -> tuple[Path, ...]:
        """Every picture, in the order the default set names them."""

    @property
    def views_path(self) -> Path:
        """`iter_01/views.json`. The one place the run layout and the sidecar's file name meet."""


def build_run(
    blueprint: Path,
    *,
    runs_root: Path,
    seed: int | None = None,
    prompt: str | None = None,
    style: str | None = None,
    delivery: Delivery | None = None,
    report: Callable[[str], None] | None = None,
) -> BuildResult:
```

The order: the manifest is built with its one iteration row already in it (DP1), `write_run`
writes the run, then inside one `try`, the delivery writes `final.schem`, `write_iteration`
creates `iter_01/renders/` and copies the blueprint, and `render_iteration` draws into
`iter_01/renders/` and writes `iter_01/views.json`. The existing
`except BaseException: shutil.rmtree(run.path, ignore_errors=True); raise` now covers all three,
which is D15's "as a failed delivery does", literally. `source` for the job is
`f"{blueprint}, seed {seed}"`, the form `scripts/render_views.py:55` already uses.

The module docstring gains the new stage, and keeps its promise: nothing touches disk until the
finalizer has succeeded, and a run directory on disk is always complete.

#### The command

**File**: `src/baumeister/cli.py`
**Change**: pass a stderr reporter, print the run path and then every render path.

```python
        result = build_run(..., report=lambda message: typer.echo(message, err=True))
        typer.echo(str(result.run.path))
        for render in result.renders:
            typer.echo(str(render))
```

The `build` help line says what the command now does: run a blueprint, finalize it, write a run
directory with `final.schem`, and render the default set into `iter_01/`.

#### The script becomes a caller

**File**: `scripts/render_views.py`
**Change**: delete its local `view_names` and its hand-rolled sidecar assembly; call
`default_views` and `render_iteration`. It keeps its own output (every path, then the timing and
the job file on stderr) because CI uploads what it writes, and it keeps rendering a blueprint
without writing a run directory, which is what makes it useful beside `build`.

#### The owed help test

**File**: `tests/test_cli_build.py`
**Change**: `test_the_help_lists_every_option` invokes with `env={"NO_COLOR": "1", "TERM": "dumb",
"COLUMNS": "200"}` and strips ANSI escapes from the output before asserting, so it reads the help
text rather than the formatting and passes in a coloured or narrow terminal. The `built` helper
stops asserting one line of stdout and instead reads the first line as the run path and the rest
as the renders.

### Success criteria

Automated:

- [x] `uv run pytest tests/test_pipeline.py tests/test_cli_build.py` passes with no Node and no
      asset cache, through the `fake_renderer` fixture
- [x] A test asserts a finished run holds exactly `manifest.json`, `prompt.txt`, `events.jsonl`,
      `final.schem` and `iter_01/`, and that `iter_01/` holds `blueprint.py`, `renders/` and
      `views.json`
- [x] A test asserts `iter_01/blueprint.py` is byte-identical to the blueprint that was built
- [x] A test asserts the manifest's iteration list is one row, `index 1`, `directory "iter_01"`,
      and that `read_manifest` reads it back
- [x] A test asserts a renderer failure with no retry left removes the whole run directory,
      `final.schem` included, and raises
- [x] A test asserts stdout is the run path followed by one line per render, in default-set order,
      every one of them a file that exists, and that the retry notice went to stderr and not
      stdout
- [x] `TERM=xterm-256color COLUMNS=60 uv run pytest tests/test_cli_build.py` passes, which is the
      owed P1 line
- [x] `uv run pytest -m "not paste and not assets and not render"` passes
- [x] `uv run ruff check . && uv run ruff format --check . && uv run pyright` are clean
- [x] `uv run pytest tests/test_build_lane.py` (marked `render`) passes on a machine with Node and
      the asset cache: a real `build_run` of `fixtures/hut.py` at seed 1 leaves the seven named
      pictures, each a PNG inside the pixel and byte budget, a `views.json` with `unrendered`
      empty, `render.retries` empty and `render.wall_ms` recorded

Manual:

- [ ] `uv run baumeister build fixtures/hut.py --seed 1 --runs /tmp/p2s5` prints the run path and
      seven render paths; opening `iso_045.png` and `cut_y04.png` shows the hut and the hut with
      its roof removed
- [ ] `uv run python scripts/render_views.py fixtures/hut.py /tmp/p2s5-script --seed 1` still
      writes the same seven pictures and a `views.json`, so CI's artifact step keeps working

### Missions

- M4 · `build` writes the iteration
  class: specified · deterministic
  taste: med · difficulty: med
  writes: src/baumeister/pipeline.py, src/baumeister/cli.py, scripts/render_views.py,
  tests/test_pipeline.py, tests/test_cli_build.py, tests/test_build_lane.py
  pattern: src/baumeister/pipeline.py itself (the one `try`, the cleanup, the docstring voice),
  src/baumeister/cli.py (`cli_errors`, the `assets fetch` command's use of `report`),
  tests/test_pipeline.py (the `no_harness` and `runs` fixtures, the failing-delivery test that
  proves the cleanup), tests/test_render_lane.py (how a lane test takes the `renderer` fixture)
  forbid: src/baumeister/render/**; src/baumeister/views/**; src/baumeister/run.py; renderer/**;
  .github/**; docs/**; fixtures/**; pyproject.toml; no new dependency; no new CLI verb and no new
  option on `build`; no second call to the renderer per build beyond the one retry; no pre-flight
  check of the asset cache or of Node; nothing on stdout but the run path and the render paths
  stop: Phase 4 Automated criteria
  depends on: M1, M2, M3

## Phase 5: The documentation, the version and the ledger

The last two owed lines, and the page that has been missing since step 2. Nothing in `src/`
changes, so the fast lane is the guard against a typo in a code fence and nothing else.

### Changes

#### The standing page

**File**: `docs/12-rendering.md` (new)
**Change**: how a picture gets made, end to end, for someone who has read `03-architecture.md` and
nothing else. It covers: the two halves (textured out of Node, flat out of Python) and which
question each answers; `src/baumeister/render/` as the only package that starts a subprocess, and
the job file as the seam (D11); the view grammar and the default set with the hut's seven names as
the worked example; what `build` writes, the iteration layout and the `views.json` fields, with
the run tree; the magenta placeholder and `unrendered` (D9); what it needs installed (Node from
`renderer/.nvmrc`, `npm ci` in `renderer/`, `xvfb` on Linux, the asset cache) and how it is found
(`BAUMEISTER_RENDERER`, then the repository layout); the `render` marker, what it skips on and
`BAUMEISTER_REQUIRE_RENDERER`; the failure rule, including the one retry and where the retry is
recorded; and the measured timings, so the next reader does not rediscover them. It points at
`renderer/README.md` for the Node package's own inside view rather than repeating it.

**File**: `docs/README.md`
**Change**: one row in the standing-design table for `12-rendering.md`.

#### Where the run directory is already described

**File**: `docs/03-architecture.md`
**Change**: the run tree (`:46-58`) shows what `build` writes today, with `iter_01/` named rather
than `iter_NN/`, `job.json` beside the renders, `lint.json` still marked as the P3 addition it is.
The Renderer section gains two sentences naming `src/baumeister/render/`, the job seam and
`docs/12-rendering.md`. The Testing section names the render lane beside the paste lane.

**File**: `docs/glossary.md`
**Change**: the **Iteration** entry says `build` writes `iter_01/` with the blueprint copy, the
renders, the job file and `views.json`; nothing else moves.

**File**: `AGENTS.md`
**Change**: one sentence in Conventions: `baumeister build` renders, so it needs Node,
`renderer/node_modules` and the asset cache, and points at `docs/12-rendering.md`.

#### The version and the ledger

**File**: `renderer/package.json`
**Change**: `version` to `0.2.0` (DP10). Nothing else in the file moves, dependencies included.

**File**: `renderer/README.md`
**Change**: only if it states a version; the retry is the engine's behaviour and is documented on
the engine's page.

**File**: `docs/work/p2.md`
**Change**: delete the owed lines this step paid (the two `owed (step 5)` lines, the
`owed (step 5, from the step 4 review)` line and the `owed (from P1)` line), as the ledger's own
rule says. Add one dated line recording the measured render wall time of a `build` of
`fixtures/hut.py` against D15's ten seconds. Leave the status table to whoever lands the step,
and leave the `owed (step 8)` line alone.

### Success criteria

Automated:

- [x] `uv run pytest -m "not paste and not assets and not render"` passes
- [x] `uv run ruff check . && uv run ruff format --check . && uv run pyright` are clean
- [x] `node -p "require('./renderer/package.json').version"` prints `0.2.0`
- [x] `grep -c "owed (step 5" docs/work/p2.md` is 0 and `grep -c "owed (from P1)" docs/work/p2.md`
      is 0
- [x] `grep -q "12-rendering" docs/README.md`
- [x] No em dash and no emoji in any file this phase writes

Manual:

- [ ] `docs/12-rendering.md` read cold by someone who has not followed P2: it says what to install,
      what `build` writes, what a view name means and what happens when the renderer falls over

### Missions

- M5 · The rendering page, the version and the ledger
  class: specified · eyes
  taste: med · difficulty: low
  writes: docs/12-rendering.md, docs/README.md, docs/03-architecture.md, docs/glossary.md,
  AGENTS.md, docs/work/p2.md, renderer/package.json, renderer/README.md
  pattern: docs/03-architecture.md (the standing-design voice, the tree diagrams, the section
  shape), renderer/README.md (how the Node half is already documented, so the new page
  complements rather than repeats), docs/glossary.md (one line per noun)
  forbid: src/**; tests/**; scripts/**; renderer/src/**; renderer/test/**; .github/**;
  fixtures/**; pyproject.toml; any dependency or `engines` change in renderer/package.json; any
  change to the status table in docs/work/p2.md; any em dash; any emoji; any committed PNG or
  vanilla asset; no new ADR and no edit to docs/08-decisions.md
  stop: Phase 5 Automated criteria
  depends on: M4

## Validation Commands

In order, fastest first.

- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run pyright`
- `uv run pytest -m "not paste and not assets and not render"` (the fast suite: no container, no
  network, no Node. It was 1169 tests in 2.9 seconds before this step and must stay in that
  range)
- `uv run pytest -m "not paste and not assets"` (the same suite plus the render lane, which is
  what this repo's baseline names; on a machine with Node and the asset cache it runs the real
  renderer, and without them the lane skips with a message naming what is missing)
- `uv run pytest tests/test_views_defaults.py tests/test_run.py tests/test_render_runner.py
  tests/test_render_iteration.py tests/test_pipeline.py tests/test_cli_build.py` (the new and
  changed fast-lane tests, named explicitly)
- `TERM=xterm-256color COLUMNS=60 uv run pytest tests/test_cli_build.py` (the owed P1 line: the
  help test must pass in a coloured, narrow terminal, not only under CI's `NO_COLOR`)
- `BAUMEISTER_REQUIRE_ASSETS=1 BAUMEISTER_REQUIRE_RENDERER=1 uv run pytest -m render` (the render
  lane, required rather than skipped: Node from `renderer/.nvmrc`, `npm ci --prefix renderer`,
  `xvfb`, and the asset cache. About a minute. This is where `tests/test_build_lane.py` proves the
  step's done-condition against the real renderer)
- `uv run baumeister build fixtures/hut.py --seed 1 --runs /tmp/p2s5-validate` (the command
  itself: it must print the run path and seven render paths, and
  `/tmp/p2s5-validate/*/iter_01/views.json` must exist with `unrendered` empty)
- `node -p "require('./renderer/package.json').version"` (prints `0.2.0`)

The paste lane is **not** run: nothing here touches the registry, the finalizer, the schematic
writer or delivery. `final.schem` is written by the same unchanged `SchematicDelivery` call it was
before; only what happens after it changed.

The assets lane is not run either: the asset cache and the version pin are untouched. The render
lane above already requires a populated cache, which is the only way this step depends on it.

No production build or bundling step is configured for this repo, so there is no final-gate check
beyond the lanes above.

## Testing

The seams from Approach are where the tests sit.

- **`views/defaults.py`**: `tests/test_views_defaults.py`, pure, exact names for both fixtures,
  plus the round-trip invariant against `parse_view`. Prior art:
  `tests/test_views_levels.py`, which asserts measured level signals for the same fixtures.
- **`run.py`**: `tests/test_run.py` grows the iteration layout cases beside the manifest ones it
  already has. Prior art is in the same file: the manifest round trip and the strict reader.
- **`render/runner.py`**: `tests/test_render_runner.py`, new and unmarked, holding the stdout
  parsers moved out of the render lane and the process-group test. Prior art:
  `tests/test_render_lane.py:462-552`, the replay doubles that need no Node.
- **`render/iteration.py`**: `tests/test_render_iteration.py`, driven by `tests/fake_renderer.py`
  through the `fake_renderer` fixture. This is where the retry rule is proved, in all four of its
  cases: no crash, one crash then success, two crashes, and a wrong-input failure that is never
  retried. The contract the fake speaks is the one in `src/baumeister/render/job.py` and
  `renderer/src/job.ts`; when they change, it changes.
- **`pipeline.py` and `cli.py`**: `tests/test_pipeline.py` and `tests/test_cli_build.py`, also
  through the fake, so the run layout, the manifest row, the printed paths and the cleanup are all
  fast-lane facts. Prior art: `tests/test_pipeline.py:124`, the failing-delivery test that already
  proves the directory is removed.
- **The real thing**: `tests/test_build_lane.py`, marked `render`, one test. It is the step's
  done-condition and the only place in the step where Node runs.

No goldens anywhere. D13 settled that for pictures, and the new tests assert facts about files and
JSON, not bytes of an image.

## Migration notes

Runs written before this step have an empty iteration list and no `iter_01/`. Nothing reads a run
directory yet other than the tests, so nothing has to migrate; `read_manifest` reads an empty
iteration list and a one-row list equally well and the schema number does not move. D10's point is
exactly this: the layout is fixed now so that no run written from here on is migrated later.

`views.json` files written by `scripts/render_views.py` before this step have no `wall_ms` and no
`retries`. They are developer artifacts under `renderer/out/`, are gitignored, and nothing reads
them back.

`build_run`'s return type changes from `RunDirectory` to `BuildResult`. The only callers are
`cli.py` and the tests.

## Manual test steps

1. `uv run baumeister build fixtures/hut.py --seed 1 --runs /tmp/p2s5`. Expect eight lines on
   stdout: the run path, then `iso_045.png`, `iso_135.png`, `iso_225.png`, `iso_315.png`,
   `top.png`, `cut_y04.png`, `sec_z05_s.png` under `iter_01/renders/`. Expect nothing on stderr.
2. `ls /tmp/p2s5/*/` and `ls /tmp/p2s5/*/iter_01/`. Expect `manifest.json`, `prompt.txt`,
   `events.jsonl`, `final.schem`, `iter_01/` at the root, and `blueprint.py`, `renders/`,
   `views.json` inside the iteration. Expect `job.json` inside `renders/`.
3. Open `iso_045.png` and `cut_y04.png`. The first is the hut; the second is the hut with its roof
   taken off and the inside visible. Nothing is magenta.
4. `python -c "import json;print(json.load(open('<run>/iter_01/views.json'))['render'])"`. Read
   `wall_ms` against D15's ten seconds and record it in the P2 ledger. Expect roughly three
   seconds: the ledger's measured 470 ms of drawing plus about two and a half seconds of starting
   `npm`, `xvfb-run` and `node`.
5. `diff <(cat fixtures/hut.py) <run>/iter_01/blueprint.py`. Expect no output.
6. `uv run baumeister build fixtures/gate_p1.py --seed 1 --runs /tmp/p2s5`. Expect seven lines: a
   build with no detected storey has no cutaway, and the command still works.
7. Point `BAUMEISTER_CACHE_DIR` at an empty directory and build again. Expect exit 1, one line on
   stderr naming the missing blockstates and `uv run baumeister assets fetch`, and no run
   directory left behind under `/tmp/p2s5`.
8. Read `docs/12-rendering.md` cold. It should answer, without another page: what do I install,
   what does `build` draw, what is `cut_y04`, and what happens when the renderer falls over.

## Status notes

- 2026-09-18: written and approved in one unattended pass. The procedure's review round was
  auto-approved per the Factory phase contract; every call the user would have been asked for is
  recorded under **Decisions made during planning**, and every amendment the operator's launch
  note made to the decisions doc is under **Deviations from the decisions doc**.
- 2026-09-18: implemented in one unattended pass, five phases, five commits on
  `feat/p2-s05-build-integration`. Every Automated criterion and every Validation Command was run
  on this machine and passed, including the render lane with Node and a populated asset cache
  under `BAUMEISTER_REQUIRE_ASSETS=1 BAUMEISTER_REQUIRE_RENDERER=1`. The eight Manual test steps
  were also executed and all passed; they stay unchecked here because a human confirms them.
  Measured: one `build` of `fixtures/hut.py` at seed 1 writes its seven pictures in 811 ms of wall
  clock (Node measures 469 ms of that: atlas 7 ms, drawing 462 ms), well inside D15's ten seconds.
  Two small drifts from the plan, both adapted in place and listed in the handoff:
  `fixtures/gate_p1.py`'s default set is `sec_z09_s` rather than the hut's `sec_z05_s`, so the
  test asserts the measured six names rather than "the hut's list without `cut_y04`"; and
  `tests/test_gate_p1.py` drives the real CLI from a module-scoped fixture, so it needed the fake
  renderer wired in to stay in the fast lane.

