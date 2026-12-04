---
type: plan
title: Sidecar honesty
date: 2026-09-19
status: approved
work-order: docs/work/p2.md, Ledger D17 (a ruling between steps 8 and 9, not a numbered step)
phase: P2
upstream:
  - docs/work/p2.md, the step 8 Results and the 2026-09-19 D17 Ledger line
  - docs/decisions/2026-09-18-p2-renderer.md (D9, D11, D12, D13, D15)
  - the operator's launch note for p2-sidecar-honesty
  - docs/plans/2026-09-18-p2-s04-view-contract.md (the job, the result, the sidecar)
  - docs/plans/2026-09-18-p2-s06-render-command.md (the merge)
  - docs/plans/2026-09-18-p2-s08-coverage-sheet.md (the evidence D17 was ruled on)
tags: [plan, renderer, sidecar, views, run-directory]
---

# Plan: Sidecar honesty

`views.json` is the file a reader trusts when they have not opened the pictures. Today it lies
twice. It says a coverage-sheet render was clean while sixteen furnishing names came out wearing
the magenta and black missing-texture checker, because those blocks have a model and the renderer
counts anything with a model as drawn. And after `baumeister render <run> --views a,b` it reports
four render times that cannot all be true of the same thing, because one of them accumulates
across calls while the other three are replaced.

After this plan the sidecar carries a second list, `untextured`, naming every block that drew the
right shape with the wrong skin and the sprite that failed to resolve; and every number in the
`render` block describes one renderer call, with `views_ms` never larger than `total_ms`. No
stand-in model is written for anything: the four furnishing families keep looking wrong, and the
file finally says so.

**Sources**:

- `docs/decisions/2026-09-18-p2-renderer.md`: **binding**, and it wins on any disagreement with
  another document. D9 (the loud placeholder and `unrendered`), D11 (Python writes a job, one Node
  process answers with a result, the package splits into loader, views and headless entry), D12
  (the `views.json` schema), D13 (property tests behind the `render` marker, no golden PNGs), D15
  (`views.json` is the record of render time).
- **The operator's launch note** for this run: it amends D9 and is recorded under Deviations. It
  rules that the new list gets its own key rather than being folded into `unrendered`, that no
  hand-written stand-in model is produced now, that the step 8 Results gain the new list, and that
  the render timings get one coherent rule stated in the ledger and a test that holds it.
- `docs/work/p2.md`: the **D17** Ledger line of 2026-09-19 is the ruling this plan executes, and
  the step 8 Results are the evidence it exists for. The second Ledger line of the same date (the
  gate fixtures furnish only with blocks that render correctly) is why this plan does not touch
  `fixtures/`.
- `docs/12-rendering.md`: the reader-facing account of the renderer. It carries both lies today,
  in `## views.json`, `## Re-rendering` and `## What cannot be drawn`.
- `docs/glossary.md`: **Unrendered** is a noun there. This plan adds **Untextured** beside it.

## Current state

Everything below was read or run on this checkout today, on drop 26.2 with renderer 0.2.0 and
deepslate 0.27.1.

### The renderer's idea of "drawn" is "the model has elements"

`renderer/src/resources.ts:75` walks each state's model chain and calls a block undrawable only
when no model in the chain carries `elements`. Anything with elements is counted drawn and never
reaches `unrendered` (`resources.ts:174`). That is the whole test.

The atlas is built at `resources.ts:177`. Slot 0 is reserved and filled with the missing-texture
checker (`drawMissingTexture`, `resources.ts:238`); real sprites start at slot 1. deepslate's
`TextureAtlas.getTextureUV` returns `[0, 0, part, part]` for any id that is not in the id map
(`renderer/node_modules/deepslate/lib/render/TextureAtlas.js`), and that rectangle is slot 0. So a
sprite the atlas does not hold draws as the checker, silently, on correct geometry.

### The sprites that fail are block-entity textures deepslate asks for itself

This is the part the D17 Ledger line did not know, and it changes where the detection goes.

Walking the block models by hand finds nothing missing: `minecraft:block/oak_sign`,
`minecraft:block/red_bed_foot_east` and the bell's `block/stone` and `block/dark_oak_planks` all
exist in the cache and all land in the atlas. The checker comes from a second mesh. deepslate's
`ChunkBuilder` merges `SpecialRenderers.getBlockMesh(state, nbt, atlas, cull)` on top of the
blockstate's own mesh for every block (`deepslate/lib/render/ChunkBuilder.js:64`), and those
built-in block-entity renderers reach for `minecraft:entity/...` sprites:

```
minecraft:red_bed                 -> minecraft:entity/bed/red
minecraft:oak_sign                -> minecraft:entity/signs/oak
minecraft:oak_hanging_sign        -> minecraft:entity/signs/hanging/oak
minecraft:bell                    -> minecraft:entity/bell/bell_body
```

The asset cache extracts `blockstates`, `models/block`, `textures/block` and `textures/colormap`
only (`src/baumeister/assets/cache.py:19-22`), exactly as D9 says it should in P2. So every
`entity/...` sprite misses the atlas and draws as the checker. Measured by wrapping `getTextureUV`
around a real render of a six-block probe under `xvfb-run`; the probe image shows a checkered bed,
a checkered hanging sign and a bell whose post and bar are right and whose body is the checker,
which is exactly what the owner reported from the sheet.

The same probe run against the real coverage-sheet job (`runs/.../iter_01/renders/job.json`,
243 distinct states) names **sixteen** blocks and takes **25 ms**:

```
minecraft:bell, minecraft:blue_bed, minecraft:red_bed, minecraft:white_bed,
minecraft:{oak,spruce,dark_oak}_{sign,wall_sign,hanging_sign,wall_hanging_sign}
```

Against 938 ms in Node for that sheet, the detection is free.

### The detection can be done at load time, exactly

`SpecialRenderers.getBlockMesh` and `BlockDefinition.getMesh` are both public and both take a
`TextureAtlasProvider`. Calling the same two functions the `ChunkBuilder` calls, per distinct
state, against a provider that records every id the atlas does not hold, reproduces the miss set
with no guessing and no second implementation of deepslate's special-renderer table. Proved on the
coverage job: the load-time probe and the draw-time wrap name the same sixteen blocks.

### The four names already on `unrendered` also probe dirty, and must not be listed twice

`minecraft:chest`, `minecraft:decorated_pot` and the banner names have no model, so they get the
placeholder cube, and deepslate's special renderer still builds a checkered chest inside that
cube. The cube is a full opaque 16x16x16 and the chest mesh is inset, so nothing of it is visible.
Reporting them as untextured would name something no one can see.

### The `render` block after a re-render is incoherent

`ViewsSidecar.of` (`src/baumeister/render/sidecar.py:192`) sets `views_ms` to the sum over the
views this call drew, which is right for `build`. `merged` (`sidecar.py:302`) sets it to the sum
over **every** view in the file, while taking `atlas_ms`, `total_ms` and `wall_ms` from this call
alone (`sidecar.py:301`). So after re-rendering two of seven views the file reads
`atlas_ms 8, views_ms 613, total_ms 213, wall_ms 564`: a part larger than its whole. The reader
has no way to tell which fields describe what.

`docs/12-rendering.md:201` states the broken rule as if it were a feature
("`views_ms == sum(views[*].ms)` stays true"), and `tests/test_render_sidecar.py:235`
(`test_the_view_time_stays_the_sum_of_the_times_in_the_file`) pins it.

### What is already right and must stay right

- The job direction of the wire does not change at all. Python still writes the same job file.
- `tests/fake_renderer.py` stands where `npm run render` stands, so everything above the
  subprocess is provable with no Node and no asset cache. With the fake, a build of the hut's
  seven views then a redraw of one gives `views_ms 21` against `total_ms 4` today: the invariant
  test is a red test in the fast lane before it is a green one.
- `uv run pytest -m "not paste and not assets"` is 1396 tests in 21 s on this machine and green,
  and it **includes** the 17 render-lane tests, because the `render` marker is not `assets`.

## End state

- The renderer's result carries `untextured`: one entry per block name whose mesh asks the atlas
  for a sprite the atlas does not hold, with the sprite ids that failed, sorted, excluding any
  name already on `unrendered`.
- `views.json` carries `untextured` beside `unrendered`, each entry a name, a count in the build's
  own grid, and the sprite ids. A reader of the sidecar alone learns that four furnishing families
  are wrong and why.
- Re-rendering merges `untextured` by the same rule `unrendered` already uses: what this call
  named, plus what a view that was not redrawn still shows.
- Every field of `views.json`'s `render` block describes the most recent renderer call.
  `render.drawn` names the views that call drew. `views_ms <= total_ms` holds, and a test in the
  fast lane proves it across a build followed by a re-render.
- `docs/12-rendering.md`, `docs/glossary.md` and `renderer/README.md` describe both keys and the
  timing rule. `docs/work/p2.md` records the sixteen untextured names in the step 8 Results and
  the timing rule as a dated **D18** Ledger line.
- No stand-in model exists for any block. No asset is extracted that was not extracted before.

## Not doing

- **Hand-written stand-in models** for beds, signs, hanging signs or bells. D17 ruled they wait
  for P3, when the decor tier settles.
- **Widening the asset cache to `textures/entity`.** It would fix all sixteen names outright and
  it is tempting, but D9 says entity textures are not extracted in P2, the operator's scope
  excludes `src/baumeister/assets/`, and it would change the expected counts the assets lane
  asserts. Recorded here because the evidence above makes it the obvious P3 candidate and the
  `untextured` sprite ids are exactly the input that ruling needs.
- **A per-view untextured count.** `ViewResult.placeholders` already has no reader in the sidecar;
  a second unread number is not worth a field.
- **Folding the two lists into one.** The operator ruled them apart: one block drew nothing, the
  other drew the right shape with the wrong skin, and the P3 stand-in ruling has to tell them
  apart.
- **Touching `cli.py`, `query`, `views/`, `fixtures/`, `ci.yml` or `paste.yml`.** Out of scope by
  the launch note. Nothing here needs them.
- **Starting step 9.** The gate is the owner's blind hunt and is not this run's work.

## Approach

Two seams, both already there, and nothing new is cut.

The **resource loader** (`renderer/src/resources.ts`) is the module that turns the asset cache
into deepslate `Resources`. It already owns the question "can this block be drawn", and
`LoadedResources` already carries the answer as `unrendered`. "Is this block drawn with its own
textures" is the same question one step further in, asked of the same objects, so it lives in the
same module and comes back in the same value. `headless.ts` keeps being the entry that reports
what the loader found; the view module is untouched. That is D11's split held exactly.

The **wire** (`renderer/src/job.ts` and `src/baumeister/render/job.py`) mirrors name for name, and
only the result direction grows. The job schema number does not move: the job Python writes is
byte-for-byte the job it wrote before, and a stale Node package already fails with a message
naming the schema and the file it is out of step with.

The **sidecar** (`src/baumeister/render/sidecar.py`) turns a result plus the build's grid into
`views.json` and folds a partial redraw into one that exists. `untextured` follows `unrendered`
through both directions: the same count-in-the-build rule on the way out, the same
what-a-surviving-view-still-shows rule on the way back in. `_still_undrawable` is generalised to
serve both lists rather than copied.

The timing change is one line of behaviour and a paragraph of reasoning. The `render` block
becomes, by rule, the record of one renderer call. That is what D15 asks of it (the gate reads it
to check a ten-second target against one render), it is what three of the four fields already do,
and it is the only rule under which the fields have a fixed relationship to each other:
`atlas_ms + views_ms <= total_ms <= wall_ms`, sub-millisecond rounding aside. The cumulative
alternative was rejected in Decisions below.

Tests sit where the seams are: the Node package's own `node --test` lane for the loader, the fast
lane through `tests/fake_renderer.py` for everything above the subprocess, and the `render` lane
for the one claim that needs real pixels and the real asset cache.

## Deviations from the decisions doc

- **D9** said a block with no drawable model is the whole fidelity gap, and that the split is
  whether a block is a block entity. Measured false at drop 26.2 in both directions, first by the
  step 8 coverage sheet and again by the probes recorded under Current state. This plan follows
  the operator's launch note and the D17 Ledger line instead: the renderer reports a second state,
  under its own key, and the split is whether the textures a block's meshes ask for are in the
  atlas. D9's placeholder, its `unrendered` list and its "no stand-in models in P2" all stand
  unchanged.
- **D9** also says "Entity textures are not extracted in P2". Followed as written. It is the
  reason all sixteen names are untextured, and this plan reports rather than fixes, per the launch
  note.
- **D12's** `views.json` schema listed `unrendered` and not `untextured`. The schema number stays
  1 and the key is added, which is the rule `run.py` states for the manifest and which
  `render.wall_ms` and `render.retries` were already added under. `render.drawn` is added the same
  way. Recorded as a D12 amendment.
- Nothing else in D1 to D16 is departed from.

## Decisions made during planning

This ran as a non-interactive Factory phase, so the calls below were made against the inputs
rather than asked. Each is small enough to strike in review without reshaping the plan.

- **P1 The new key is named `untextured`.** It is the word the launch note and commit `bec33e5`
  already use, and it is the one word that says "drew, but wrong skin".
- **P2 Each entry carries the failing sprite ids, not just a name and a count.** `unrendered` is
  `{name, count}` and symmetry would argue for the same. The sprite ids win because they are what
  makes the key actionable: `minecraft:entity/bed/red` tells a reader the cache does not extract
  entity textures, which is the input the P3 stand-in ruling needs, and without it the list says
  only "something is wrong somewhere". Strike the `textures` field and the plan still stands.
- **P3 A name already on `unrendered` is never also on `untextured`.** Its checkered special mesh
  is hidden inside the opaque placeholder cube, so listing it would name something no reader can
  see and would blur the distinction the operator asked to keep.
- **P4 Detection is a load-time probe, not a wrap around the draw path.** Wrapping `getTextureUV`
  during drawing sees the misses but cannot say which block asked, because the mesh builder has no
  block in hand at that point. The probe calls the same two deepslate entry points the
  `ChunkBuilder` calls, per distinct state, and therefore keeps the attribution. Cost measured at
  25 ms for 243 states.
- **P5 The probe uses `Cull.none()`.** A face culled by a neighbour in this particular build would
  not show its checker, but "which textures does this block's model ask for" is a fact about the
  block, not about where it was placed. That matches how `unrendered` is already job-level rather
  than per-view, and it means the list does not change when a bed is moved against a wall.
- **P6 The `render` block describes the most recent call, not the iteration cumulatively.**
  Cumulative was rejected: a view redrawn twice would contribute one `ms` to `views_ms` while
  `total_ms` had accumulated both calls, so the cumulative rule is not even self-consistent, and
  D15 wants the cost of a render rather than the lifetime cost of a directory.
- **P7 `render.drawn` is added.** Not asked for in the launch note. Without it "these four numbers
  describe the most recent call" is true but uncheckable from the file, since the `views` map
  lists names from several calls. It is one strict-read field alongside one this plan adds
  anyway. Strike it if it reads as scope.
- **P8 Both new fields are read strictly, and `VIEWS_SCHEMA` stays 1.** `render.retries` was added
  the same way and the file's own docstring argues for a strict reader over one that guesses. The
  cost is that an iteration rendered before this change cannot be re-rendered, only rebuilt; see
  Migration notes. `runs/` is gitignored and one command regenerates it.
- **P9 `renderer/README.md` and `docs/glossary.md` are in scope though the launch note did not
  name them.** Both document the result contract and the noun `Unrendered` directly; leaving them
  saying there is one list would replace one lie with another.
- **P10 The timing rule is recorded as D18 in the `docs/work/p2.md` Ledger.** D17 set the pattern
  of a numbered ruling living as a dated Ledger line, and the launch note asks for the rule to be
  stated in the ledger.

## Phase 1: The sidecar names the blocks that drew without textures

First because it is the D17 ruling, because it is the larger change, and because it touches the
same file Phase 2 does. It leaves the system working on its own: after this phase `build` and
`render` both write a sidecar with two honest lists and the timings exactly as broken as they
were.

### Changes

#### The resource loader

**File**: `renderer/src/resources.ts`
**Change**: `buildAtlas` returns the set of sprite ids it actually placed, so membership rather
than a UV sentinel decides what the atlas holds. After the atlas is built, a second pass over the
distinct states builds each block's meshes against a recording provider and records every id that
misses. Names already in `undrawable` are skipped. A throw from deepslate for one state is
swallowed, matching `ChunkBuilder`, which catches per block and carries on.

```ts
export type Untextured = { block: string; textures: string[] }

export type LoadedResources = {
  resources: Resources
  unrendered: string[]
  untextured: Untextured[]
  sprites: number
}
```

The recording provider wraps only `getTextureUV`; everything else delegates. The two calls it is
handed are the two `ChunkBuilder` makes, in the same order and with the same arguments:

```ts
definition.getMesh(name, parsed.getProperties(), recorder, recorder, Cull.none())
SpecialRenderers.getBlockMesh(parsed, undefined, recorder, Cull.none())
```

`untextured` comes back sorted by block name, each `textures` array sorted, so two runs of one job
produce one result.

#### The result contract, both sides

**File**: `renderer/src/job.ts`
**Change**: `JobResult` gains `untextured: Untextured[]`, placed after `unrendered`. `SCHEMA`
stays 2: the job direction is unchanged, and `JobResult.of` already refuses a result that is not
this contract with a message naming the schema and this file.

**File**: `src/baumeister/render/job.py`
**Change**: the mirror. A frozen dataclass and a strict reader beside `_strings`.

```python
@dataclass(frozen=True)
class UntexturedBlock:
    """A block that drew its own geometry wearing the atlas's missing-texture checker."""

    name: str
    textures: tuple[str, ...]
    """The sprite ids the block's meshes asked for and the atlas does not hold."""
```

`JobResult` gains `untextured: tuple[UntexturedBlock, ...]`, read by name like every other field.

#### The sidecar

**File**: `src/baumeister/render/sidecar.py`
**Change**: a record type, the `of` classmethod filling it with the same count rule `unrendered`
uses, the `as_dict` shape, the strict reader, and the merge.

```python
@dataclass(frozen=True)
class Untextured:
    """One block that drew with the wrong skin, and how many of it the build holds."""

    name: str
    count: int
    textures: tuple[str, ...]
```

In `as_dict`, immediately after `unrendered`:

```python
"untextured": [
    {"name": row.name, "count": row.count, "textures": list(row.textures)}
    for row in self.untextured
],
```

`_still_undrawable` is generalised so both lists go through one rule. The signature is the
decision; the body is read from what is there:

```python
def _still_named(
    existing: tuple[Named, ...],
    drawn: tuple[Named, ...],
    grid: Grid,
    views: Mapping[str, ViewRecord],
    redrawn: Mapping[str, ViewRecord],
) -> tuple[Named, ...]:
    """A name belongs in the list when this call named it, or when a view that was not redrawn
    still shows it and the existing file listed it. Order is the existing file's for the names
    that survive, then the new names in the order the renderer gave them."""
```

Both lists are keyed by block name and carry the same count-in-the-grid rule, so one helper over a
small protocol serves both. A surviving name keeps the `textures` the existing file recorded; a
name this call named takes this call's.

#### The fake renderer

**File**: `tests/fake_renderer.py`
**Change**: `draw` prints `"untextured": []`. It speaks the contract in `render/job.py` and
`renderer/src/job.ts`; when they change, it changes.

#### The documents

**File**: `docs/12-rendering.md`
**Change**: `## What cannot be drawn` becomes two states rather than one. The existing paragraph
on `unrendered` stays; a new one says that a block whose model exists but whose meshes ask for a
sprite the atlas does not hold draws correct geometry in the magenta and black checker, is named
in `untextured` with the sprite ids that failed, and is never on both lists. It names the measured
cause at 26.2 (deepslate's own block-entity renderers reach for `entity/...` sprites the P2 asset
cache does not extract, per D9) and says plainly that stand-in models wait for P3. The
`## views.json` section lists the key, and the `## Re-rendering` table gains an `untextured` row
matching the `unrendered` one.

**File**: `docs/glossary.md`
**Change**: **Untextured** beside **Unrendered**: the `views.json` list of blocks that drew the
right shape wearing the atlas's missing-texture checker. (P2 D17)

**File**: `renderer/README.md`
**Change**: the result-shape paragraph and the "what cannot be drawn" section name both lists.

**File**: `docs/work/p2.md`
**Change**: the step 8 Results gain the `untextured` list verbatim from a fresh
`uv run baumeister build fixtures/coverage.py --seed 1`, in the same shape as the `unrendered`
block above it, with one sentence saying these are the blocks D17 was ruled on and that they are
not on `unrendered` because their models carry elements. A dated Ledger line records that the
cause is deepslate's built-in block-entity renderers asking for `entity/...` sprites, that the
detection is a load-time probe through the same two deepslate entry points `ChunkBuilder` uses,
and that widening the cache to `textures/entity` is the P3 candidate this list exists to inform.

### Success criteria

Automated:

- [x] `cd renderer && npm run check` is clean
- [x] `cd renderer && npm test` passes, including a new test asserting that a job holding
      `minecraft:red_bed`, `minecraft:oak_sign`, `minecraft:oak_hanging_sign` and `minecraft:bell`
      comes back with all four on `untextured` and none of them on `unrendered`, and a second
      asserting `minecraft:chest` is on `unrendered` and not on `untextured`
- [x] `uv run pytest tests/test_render_job.py tests/test_render_sidecar.py tests/test_render_again.py tests/test_render_iteration.py`
      passes, including a sidecar round-trip that carries a non-empty `untextured` and a merge test
      for each of the three cases the `unrendered` merge tests already cover (a name only the
      redrawn view showed goes away, a name a surviving view still shows stays, a newly named one
      is appended)
- [x] `uv run pytest -m render` passes, including a lane test that renders a grid holding a bed
      and a sign and asserts both are on `untextured` with a non-empty `textures`, and that the
      image holds both magenta and black
- [x] `uv run pytest -m "not paste and not assets"` passes
- [x] `uv run ruff check .`, `uv run ruff format --check .` and `uv run pyright` are clean
- [x] `uv run baumeister build fixtures/coverage.py --seed 1` writes an `iter_01/views.json` whose
      `untextured` holds sixteen names (three beds, twelve sign names, the bell), each with the
      `entity/...` sprite it failed on, and whose `unrendered` still holds the same fourteen names
      the step 8 Results record
- [x] `uv run baumeister build fixtures/hut.py --seed 1` writes a `views.json` with `unrendered`
      and `untextured` both empty, and the render stays well inside D15's ten seconds

Manual:

- [ ] Open `iso_045.png` from the coverage build and confirm the sixteen names on `untextured` are
      the checkered ones and that nothing else in the sheet is checkered

### Missions

- M1 · the second list, end to end
  class: specified · deterministic
  taste: med · difficulty: med
  writes: `renderer/src/resources.ts`, `renderer/src/job.ts`, `renderer/src/headless.ts`,
  `renderer/test/render.test.ts`, `renderer/README.md`, `src/baumeister/render/job.py`,
  `src/baumeister/render/sidecar.py`, `src/baumeister/render/__init__.py`,
  `tests/fake_renderer.py`, `tests/test_render_job.py`, `tests/test_render_sidecar.py`,
  `tests/test_render_again.py`, `tests/test_render_lane.py`, `tests/test_render_runner.py`,
  `tests/test_coverage_sheet.py`, `docs/12-rendering.md`, `docs/glossary.md`, `docs/work/p2.md`
  pattern: `renderer/src/resources.ts` itself for how `unrendered` is gathered and returned;
  `src/baumeister/render/sidecar.py` (`_unrendered`, `_undrawable`, `_still_undrawable`) for the
  reader and the merge; `tests/test_render_sidecar.py:278-335` for the merge test shape
  forbid: no hand-written stand-in model for any block; no change to `src/baumeister/assets/`, to
  what the cache extracts or to the expected asset counts; no change to the job direction of the
  wire or to `JOB_SCHEMA`; no bump of `VIEWS_SCHEMA`; no edits to `src/baumeister/cli.py`,
  `src/baumeister/query/`, `src/baumeister/views/`, `fixtures/`, `.github/workflows/`; no
  committed PNG and no committed vanilla asset
  stop: Phase 1 Automated criteria
  depends on: none

## Phase 2: The render block describes one call

Second because it edits `merged` in the same file Phase 1 edits, and because the invariant test is
easiest to write once the sidecar's shape has stopped moving. It is small, and it is the half the
gate reads.

### Changes

#### The rule

**File**: `src/baumeister/render/sidecar.py`
**Change**: `views_ms` in `merged` comes from `drawn`, not from a sum over the merged views. The
`render` block becomes, by rule, the record of the most recent renderer call, and `drawn` records
which views that call drew.

```python
@dataclass(frozen=True)
class ViewsSidecar:
    ...
    drawn: tuple[str, ...] = ()
    """The views the call this `render` block describes actually drew, in job order.

    Without it "these numbers are the last call's" is true but uncheckable from the file: `views`
    lists records from several calls and nothing says which of them the timings belong to.
    """
```

In `merged`, `atlas_ms`, `views_ms`, `total_ms`, `wall_ms`, `retries` and `drawn` all come from
`drawn` the argument. Nothing in the `render` block is derived from the merged `views` map any
more. `ViewsSidecar.of` needs no change: it already sums only the views the call drew, and it
fills `drawn` from the same list.

The invariant the shape guarantees, stated in the docstring and asserted in the tests:

```
atlas_ms + views_ms <= total_ms <= wall_ms
```

Node starts its clock before the atlas and stops it after the last view
(`renderer/src/headless.ts:32-60`), and Python's `wall_ms` wraps the whole subprocess including
any retry (`render/iteration.py`), so the ordering holds by construction. It is not enforced at
write time: each term is rounded independently, so a sub-millisecond job can break it by one
millisecond, and refusing to write a sidecar over a rounding artefact would throw away a finished
build. The tests assert it on measurements large enough that rounding cannot reach.

#### The documents

**File**: `docs/12-rendering.md`
**Change**: the `## views.json` example gains `"drawn"`. The `## Re-rendering` table's `views_ms`
row is replaced: every field in `render` is this call's, and `views_ms` is the sum over the views
this call drew, so `views_ms <= total_ms` always. The sentence after the table already says the
right thing ("the `render` block after a partial redraw describes the last call rather than the
whole directory") and is now true; the one that promised `views_ms == sum(views[*].ms)` goes, with
one line saying why: a sum across calls is not a measurement of anything, and it put a part inside
a smaller whole.

**File**: `docs/work/p2.md`
**Change**: a dated **D18** Ledger line: the `render` block of `views.json` is the record of one
renderer call, never of an iteration's history; `views_ms` is the sum over the views that call
drew, `drawn` names them, and `atlas_ms + views_ms <= total_ms <= wall_ms` holds. It records the
measured defect that forced it (`atlas_ms 8, views_ms 613, total_ms 213, wall_ms 564` after a
two-view redraw of a seven-view run), that step 6's review did not catch it, and that the
cumulative alternative was rejected because a view redrawn twice makes it self-inconsistent.

### Success criteria

Automated:

- [x] `uv run pytest tests/test_render_again.py` passes, including a new test that renders a build
      through the fake renderer and then re-renders one view, and asserts on the sidecar on disk:
      `render.views_ms <= render.total_ms`, `render.atlas_ms <= render.total_ms`,
      `render.total_ms <= render.wall_ms`, `render.drawn == [the one name]`, and
      `render.views_ms == views[that name].ms`. It fails on the current `merged` (21 against 4)
      before the fix
- [x] `uv run pytest tests/test_render_sidecar.py` passes with
      `test_the_view_time_stays_the_sum_of_the_times_in_the_file` replaced by one asserting
      `views_ms` is the sum over the views the call drew, and with
      `test_the_per_process_times_are_this_call_s_and_not_a_sum_across_calls` extended to
      `views_ms`
- [x] `uv run pytest -m "not paste and not assets"` passes
- [x] `uv run ruff check .`, `uv run ruff format --check .` and `uv run pyright` are clean
- [x] `uv run baumeister build fixtures/hut.py --seed 1` then
      `uv run baumeister render <that run> --views iso_090,cut_y02` leaves a `views.json` whose
      `render.views_ms` is at most `render.total_ms`, whose `render.drawn` is
      `["iso_090", "cut_y02"]`, and whose seven original view records are untouched

Manual:

- [ ] None. Every claim in this phase is a number in a file.

### Missions

- M2 · one coherent render block
  class: specified · deterministic
  taste: low · difficulty: low
  writes: `src/baumeister/render/sidecar.py`, `tests/test_render_sidecar.py`,
  `tests/test_render_again.py`, `tests/test_render_iteration.py`, `docs/12-rendering.md`,
  `docs/work/p2.md`
  pattern: `src/baumeister/render/sidecar.py` (`merged` and its docstring, which is where the
  rule is stated); `tests/test_render_again.py` for the fake-renderer build-then-redraw shape
  forbid: no change to `renderer/src/`, to `render/job.py`, to `render/runner.py` or to
  `render/iteration.py`; no raise or refusal at write time over a timing that fails the
  inequality; no new measurement taken anywhere (every number stays one the renderer or the
  iteration already reported); no edits to `src/baumeister/cli.py`, `src/baumeister/query/`,
  `src/baumeister/views/`, `fixtures/` or `.github/workflows/`
  stop: Phase 2 Automated criteria
  depends on: M1

## Validation Commands

In order, fastest first.

- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run pyright`
- `uv run pytest -m "not paste and not assets"` (the fast lane, about 21 s on this machine; it
  includes the 17 render-lane tests, because the `render` marker is not `assets`)
- `uv run pytest tests/test_render_job.py tests/test_render_sidecar.py tests/test_render_again.py tests/test_render_iteration.py`
  (the changed contracts, named explicitly)
- `cd renderer && npm run check` (TypeScript, and the only check that reads `renderer/src/`)
- `cd renderer && npm test` (the Node package's own lane under `xvfb-run`; required because this
  work changes `renderer/src/resources.ts`)
- `uv run pytest -m render` (the real renderer against the real asset cache; required because the
  detection is only exact against real vanilla assets)
- `uv run baumeister build fixtures/coverage.py --seed 1` (writes `iter_01/views.json` with
  sixteen `untextured` names and fourteen `unrendered` names; the artifact the step 8 Results are
  copied from)
- `uv run baumeister build fixtures/hut.py --seed 1` then
  `uv run baumeister render <that run> --views iso_090,cut_y02` (writes a `views.json` whose
  `render` block satisfies `atlas_ms + views_ms <= total_ms <= wall_ms`)

`uv run pytest -m paste` is **omitted**: nothing here touches the registry, the finalizer, the
schematic writer or delivery. `uv run pytest -m assets` is **omitted**: nothing here touches the
asset cache or the version pin, and not touching them is a stated constraint of the plan. There is
no production build step in this repo, so no final-gate build check is run.

## Testing

The seams from Approach are where the tests sit, and each one is already a lane.

- **The Node package**, `renderer/test/render.test.ts` under `npm test`. Prior art:
  `'a block with no drawable model is a magenta cube and a line in unrendered'`. The new tests are
  its twin for the second state, and they skip whole when the asset cache is empty, as every test
  in that file already does. This is the only place the deepslate special-renderer behaviour is
  pinned, so if a drop bump gives beds their own block model the test that says "these four are
  untextured" is the one that goes red first. Assert the shape and the mechanism, never a
  hard-coded list of every name in the tier.
- **The wire**, `tests/test_render_job.py`. A result with `untextured` reads back; a result
  missing it, or holding the wrong type, is a `RenderFailed` naming the field. The file's existing
  parametrised refusal table is the shape.
- **The sidecar**, `tests/test_render_sidecar.py`. Round trip with a non-empty `untextured`; the
  byte-stability test that already exists extended to cover it; the three merge cases the
  `unrendered` tests at lines 278 to 335 cover, repeated for the new list against the shared
  helper; the refusal table extended with `untextured` and `render.drawn`.
- **The two verbs**, `tests/test_render_again.py` through `tests/fake_renderer.py`. This is where
  the timing invariant is proved, and it needs neither Node nor the cache. It is a red test before
  the Phase 2 fix, which is the point.
- **The real pixels**, `tests/test_render_lane.py` under the `render` marker. One test: a grid
  with a bed and a sign in it comes back with both on `untextured`, with sprite ids on each, and
  the PNG holds both magenta and black. Prior art:
  `test_a_block_with_no_model_is_magenta_and_counted_in_the_sidecar`.
- **The sheet**, `tests/test_coverage_sheet.py`. Its render-marked test asserts the shape of
  `unrendered` and never its contents, on purpose. Extend it the same way: `untextured` comes back
  non-empty, every name on it is a tier name, and no name is on both lists. Never a count.

Phase 2's tests are written before its one-line fix, so the invariant is red first.

## Migration notes

Both new fields are read strictly, so an `iter_NN/views.json` written before this change cannot be
re-rendered into. `baumeister render` on such a run raises `SidecarInvalid` naming the file and
the missing field, which is the right answer: the file genuinely does not say whether anything in
it was untextured. The fix is `baumeister build` again. `runs/` is gitignored, no run in the repo
is affected, and P2 has not shipped, so nothing outside a developer's own `runs/` exists to
migrate.

No rollback step is needed. Reverting the commits restores the previous sidecar shape, and a run
written by the new code is refused by the old reader for the same reason and with the same class
of message.

## Manual test steps

1. `uv run baumeister build fixtures/coverage.py --seed 1`. Read the printed run path.
2. Open `<run>/iter_01/views.json`. `unrendered` holds fourteen names: the chest, the decorated
   pot and the twelve banner and wall banner names. `untextured` holds sixteen: three beds, twelve
   sign names and the bell. No name is on both. Each `untextured` entry names the
   `minecraft:entity/...` sprite that failed.
3. Open `<run>/iter_01/renders/iso_045.png`. Find the beds, the signs, the hanging signs and the
   bell: correct geometry, magenta and black checker. Find the chests, pots and banners: solid
   magenta cubes. The sheet should hold nothing else checkered.
4. `uv run baumeister build fixtures/hut.py --seed 1`, then
   `uv run baumeister render <that run> --views iso_090,cut_y02`.
5. Open that run's `iter_01/views.json` and read the `render` block. `drawn` is
   `["iso_090", "cut_y02"]`. `views_ms` is at most `total_ms`, which is at most `wall_ms`.
   `views_ms` equals the sum of `views.iso_090.ms` and `views.cut_y02.ms`. The seven records the
   build wrote are still there, unchanged, and `dimensions`, `blocks`, `materials` and `levels`
   are the build's own.

## Status notes

- 2026-09-19 Written and approved inside a non-interactive Factory `plan` phase. Rule 1 of the
  phase contract makes the review pass auto-approved: there was nobody to ask, so the ten calls
  under **Decisions made during planning** were made against the inputs and each one is labelled
  so the owner can strike it in review without reshaping the plan. The single call most worth a
  second look is **P2**, whether an `untextured` entry carries the failing sprite ids or only a
  name and a count.
- 2026-09-19 The mechanism in **Current state** was measured on this checkout, not inferred from
  the D17 Ledger line: a probe render under `xvfb-run` with `getTextureUV` wrapped, and a
  load-time probe against the real coverage-sheet job file. The Ledger line's account ("a block
  whose model exists but whose textures do not resolve") is right about what a reader sees and
  incomplete about why, and the difference decides where the detection goes. The sixteen names,
  their sprite ids and the 25 ms cost in the plan are copied from those runs.
- 2026-09-19 Built in a non-interactive Factory `implement` phase, both phases, in order. One
  claim in the plan was measured false while building it and the code was followed instead. The
  Approach and the Phase 2 docstring stated `atlas_ms + views_ms <= total_ms <= wall_ms` as an
  invariant holding "sub-millisecond rounding aside", on the reasoning that the tests could assert
  it on measurements large enough for rounding not to reach. That reasoning does not hold: Node
  rounds each field's own duration independently, so the error of the sum is bounded by half a
  millisecond a term regardless of how long the render ran. Measured on a real build-then-redraw
  of the hut: `atlas_ms 17, views_ms 188, total_ms 204`, over by one. The rule stated in the
  ledger, the docs and the docstring is therefore `views_ms <= total_ms <= wall_ms`, which is what
  the launch note asked for and what the plan's own Phase 2 test spec already listed; the tighter
  sum is documented as true of the durations and only nearly true of the numbers, and nothing is
  refused at write time either way. Nothing else in the plan changed.
- 2026-09-19 `Untextured` is declared in `renderer/src/job.ts` rather than `renderer/src/resources.ts`
  as the Changes section showed, and `resources.ts` takes it as a type-only import. `job.ts` is the
  file the README and `docs/12-rendering.md` both call the whole contract, and it had no imports;
  putting the result's new row type anywhere else would have made the contract file depend on the
  loader. The shape is the plan's, name for name.
