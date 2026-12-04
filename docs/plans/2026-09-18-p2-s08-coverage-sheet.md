---
type: plan
title: Coverage sheet
date: 2026-09-18
status: approved
work-order: docs/work/p2.md, step 8
phase: P2
upstream:
  - docs/work/p2.md, step 8
  - docs/decisions/2026-09-18-p2-renderer.md (D9, D12, D13)
  - docs/work/p2.md Ledger (the owed step-8 line on diagram_png's palette; the fixed background
    and the pure magenta placeholder; the measured render times)
  - docs/plans/2026-09-18-p2-s03-slicing.md (the flat projections and their palette)
  - docs/plans/2026-09-18-p2-s05-build-integration.md (the iteration and views.json this reads)
  - docs/08-decisions.md (ADR-013, ADR-014, ADR-015)
tags: [plan, fixtures, renderer, fidelity, views, coverage]
---

# Plan: Coverage sheet

Nobody knows yet which of the blocks the palette tiers name can actually be drawn. deepslate is
reported to draw no block entities, and the extended decor tier names chests, beds, banners and
signs, so the fidelity bar D9 sets (a block with no drawable model comes out a solid magenta cube
and is listed in `views.json` under `unrendered`) has never been exercised on anything but a hut
made of cobblestone. This step builds the evidence: `fixtures/coverage.py` reads the tier files at
build time and lays every name they list out in a spaced grid, one block per cell on its own
pedestal, so a single `baumeister build` produces one picture per camera in which every block in
the vocabulary appears exactly once and every undrawable one is a magenta cube. The sheet is
rendered once, and the `unrendered` list that comes back is recorded verbatim in the work order.
What to do about the blocks on that list, whether to hand-write stand-in models for them, is the
owner's ruling to make from the sheet; this step produces the evidence, not the ruling.

**Sources**:

- `docs/decisions/2026-09-18-p2-renderer.md`: **binding**. D9 (the magenta placeholder, the
  `unrendered` list with name and count, the coverage sheet fixture itself, stand-in models
  decided by what the sheet shows), D12 (`views.json` carries `unrendered` once per iteration),
  D13 (renders are tested by properties, never by golden images; the coverage sheet is the human
  fidelity check).
- **The operator's launch note**, which amends the decisions doc where they differ and is recorded
  under Deviations: the tiers are read at build time rather than copied into the fixture, so the
  sheet grows when the tiers do; the sheet must stay inside the harness image budget and that is
  to be checked against a real render rather than assumed; no stand-in model is to be invented in
  this step; the owed ledger line on `diagram_png`'s palette is paid here, one way or the other,
  and the ledger says which way and why; the write set is `fixtures/coverage.py`, its test and the
  `views/` palette fix, with no new CLI verb and nothing touched under `renderer/`, `ci.yml`,
  `paste.yml` or the step 9 gate fixtures.
- `docs/work/p2.md` Ledger: the owed step-8 line (`diagram_png` gives every material its own PLTE
  slot, so a flat projection with more than 256 distinct materials raises a bare `ValueError`
  instead of a `ViewError`; the tiers name 238 blocks, which clears the limit by 18, and P3 widens
  the decor tier); the fixed `#dde4ea` background and the pure `#FF00FF` placeholder; the measured
  render timings, which say a 500-block sheet is nowhere near D15's ten seconds.
- `docs/10-harness.md`: at most 2000 px on a side and under 500 KB per image. The renderer's own
  budget is tighter (`IMAGE_SIDE` is 1024 px, `render/job.py:43`) and is the one that binds.
- `docs/glossary.md`: **Tier**, **Default set**, **View**, **Unrendered**, **Placeholder**,
  **Render lane**. This plan uses those nouns and adds none.

## Current state

Everything below was read or measured on this checkout today.

### The tiers name 238 blocks and nothing renders them

`src/baumeister/data/palettes/tiers.toml` lists 12 core groups and 8 decor groups, 238 distinct
names, every one validated against the pinned drop's registry when
`baumeister.palette.load_tiers` reads it (`src/baumeister/palette.py:70`). `default_tiers()` is
cached and returns groups in file order, which is the only ordering the sheet needs. Nothing in
`fixtures/` touches the tiers: `fixtures/hut.py` uses seven materials and `fixtures/gate_p1.py`
eight.

### The placeholder path exists and has never met a block entity

`renderer/src/resources.ts:75` decides drawability per block name: it reads
`blockstates/<name>.json`, takes the first model variant the completed state matches, walks the
model's parent chain, and calls the block undrawable when no model in that chain carries
`elements`. An undrawable block gets a full-cube definition painted with a solid `#FF00FF` sprite
and its name goes into `unrendered`, which `render/sidecar.py:179` turns into `views.json`'s
`unrendered` list with a count taken from the build's own material histogram. Every render so far
has come back with `unrendered` empty.

### The render budget is enforced by Node, and the sheet has to fit it

`ImageBudget.of` (`src/baumeister/render/job.py:73`) picks one scale for every view of one build:
`1024 // max(size)`, floored at 8 and capped at 48 pixels a block. `renderer/src/view.ts:42`
turns that into an image side, clamped to 1024, and `renderer/src/headless.ts:114` halves the
image until the encoded PNG is under 500 KB. So a sheet that is too big is not refused, it is
quietly downscaled, and the failure mode is an unreadable picture rather than an error.

### Measured: the arrangement this plan specifies fits, and the list is short

A throwaway prototype of the layout below (pitch 3, 16 columns, pedestals, backing blocks for the
wall-mounted names, both halves of every door) was built and rendered through
`scripts/render_views.py` on this machine, at drop 26.2, to answer the launch note's demand that
the arrangement be checked against a real render:

- Bounds 46 x 3 x 43, 497 blocks, 238 distinct materials.
- Default set: `iso_045`, `iso_135`, `iso_225`, `iso_315`, `top`, `sec_x23_e`. No `cut_` view,
  because a flat sheet has no storey for `detect_levels` to find.
- Every image 1024 px or less on a side; largest 382 KB against the 500 KB budget; **no view was
  downscaled**. `top` is 140 KB. Atlas 94 ms, drawing 878 ms, 1338 ms of wall clock.
- `unrendered` came back with **14 names**: the twelve banners (six colours, standing and
  wall-mounted) plus `minecraft:chest` and `minecraft:decorated_pot`.
- Beds, signs and hanging signs **did** draw. At 26.2 the drop ships real block models for them
  (`models/block/white_bed_foot.json`, `models/block/oak_sign_rot_0.json`), and every texture
  those models name is under `textures/block`, which the cache already extracts. The "deepslate
  draws no block entities" report in the decisions doc is therefore too broad for this drop, and
  the sheet is how we found out.
- Read by eye, `top.png` is the readable sheet (roughly 22 px a block, every cell distinct) and
  the four isometric views carry the 3D shape at roughly 16 px a block, which is a vanilla
  texture's own resolution.

Two facts the prototype turned up that the fixture has to respect:

- **A lone door half is fatal.** `finalize` raises `DoorHalfMissing` for a `half=lower` door with
  no upper half above it (`src/baumeister/finalize/doors.py:27`). The four doors in the tiers each
  need both halves placed.
- **Several names do not stand on the floor by default.** `registry.complete` gives the four
  buttons and `grindstone` `face=wall`; the three wall torches, six wall signs, three wall hanging
  signs and six wall banners `facing=north`, which in vanilla means mounted on the block to the
  south; and `vine` and `glow_lichen` come back with every face `false`, which is a state that
  draws nothing and would be a false positive on the `unrendered` list.

### The flat-projection palette is one material short of a bare crash

`diagram_png` (`src/baumeister/views/diagram.py:104`) writes `[BACKGROUND, *one entry per
material]` into the PLTE chunk, and `indexed_png` raises a bare `ValueError` past 256 entries
(`src/baumeister/views/png.py:86`). The colours themselves are already bounded: `assign` has 54
palette slots and shares `OVERFLOW` among everything past them, so a 238-material build writes 239
PLTE entries of which 185 are the same dark grey repeated. It fits today by 17 entries. P3 widens
the decor tier, and the crash it would raise is a `ValueError` out of a private encoder rather than
the `ViewError` the views package raises for everything else.

No flat view is in the default set (`src/baumeister/views/defaults.py:32` returns isometrics, the
top view, cutaways and one section), so `build` never reaches `diagram_png`. The `render` command
landing in step 6 does, by name.

## End state

- `fixtures/coverage.py` exists: a blueprint with `API_VERSION = 0` and `build(b)` that reads
  `default_tiers()` and places one of every core and decor name, each on its own pedestal, spaced
  so no cell touches another, in tier and file order, row major.
- Adding a name to `tiers.toml` puts it on the sheet with no edit to the fixture, and a test
  proves that by comparing the sheet's subject set against the tier files rather than against a
  list.
- `uv run baumeister build fixtures/coverage.py` produces six pictures, none of them downscaled,
  each within the harness budget, in which every undrawable block is a magenta cube.
- `views.json`'s `unrendered` list from that render is recorded verbatim, with its count, in the
  Results section of `docs/work/p2.md`.
- `diagram_png` gives one PLTE entry per distinct colour rather than per material, so the flat
  projections cannot outgrow the chunk however wide the tiers get, and the impossible case raises
  a `ViewError` with a sentence in it rather than a bare `ValueError`.
- The owed step-8 ledger line is deleted and replaced by a dated line saying which route was taken
  and why, plus what the sheet showed.

## Not doing

- **No stand-in models.** The launch note is explicit: whether to hand-write models for the blocks
  on the `unrendered` list is the owner's ruling from the sheet. Writing one here would destroy
  the evidence it is supposed to be ruled on.
- **No entity textures and no colormap tint.** D9 defers entity textures to after P2, and grass
  and leaf tint is a renderer change. The sheet will show leaves and grass untinted; that is a
  finding to record, not a thing to fix in a fixture.
- **No new CLI verb, and nothing under `renderer/`.** The sheet is a blueprint, and `build`
  already renders it. Touching the Node package here would mix a fidelity measurement with a
  fidelity change.
- **No `ci.yml`, `paste.yml` or step 9 fixture edits.** Out of the launch note's write set.
- **No committed PNG.** `runs/` is gitignored and no rendered image is committed (ADR-013 and the
  P2 review dimensions). The evidence that lands is text.
- **No override table for the flat palette's 54 colours.** A 238-material flat projection is
  unreadable whatever the dedup does, and the fix here is about the crash, not about legibility of
  a picture nobody should be drawing of this fixture.

## Approach

The sheet is a blueprint and nothing else. Every seam it needs already exists: `BuildContext`'s raw
verbs, `default_tiers()` for the vocabulary, `default_registry()` for the completed state of a bare
name, `build` for the render, `views.json` for the answer. Nothing new is wired and no module gains
a dependency. That is the whole reason this step is cheap and the reason it belongs in `fixtures/`
rather than in `src/`: the sheet is developer-side, it never ships in the wheel, and nothing under
`src/baumeister/` imports it (ADR-021, the rule `fixtures/__init__.py` already states).

The layout is one decision repeated 238 times. Tile the ground in 3 x 3 cells, one subject at the
centre of each, a pedestal directly under it, and the tiles laid out row major in tier order at 16
columns. Pitch 3 rather than 2 is what buys the wall-mounted blocks a backing block one cell north
of the subject while still leaving one air cell between every tile and its neighbour, which is the
property that matters: a fence that touches a fence is a different shape and the sheet stops being
one block per cell. Pitch 3 at 16 columns also measured as the arrangement that fits the budget
with room to spare, which is the launch note's other requirement.

Three families of block need more than a bare name, and each is a rule rather than a list, so the
sheet keeps growing by itself:

- A block whose completed state has `face=wall` is written `face=floor`, so it stands on its
  pedestal instead of hanging off nothing.
- A block that mounts on the side of another (the name carries `wall_`, per the same constants
  `palette.py` uses to pair wall-mounted blocks with their standing counterparts) gets a backing
  block one cell north and is written `facing=south`, so it faces the block it hangs on and the
  camera sees its front.
- A block whose faces are all `false` by default (`vine`, `glow_lichen`) is written `north=true`
  and gets the same backing block. This one is not cosmetic: a bare `vine` draws nothing for a
  state reason, and it would land on the `unrendered` list as a false positive and corrupt the
  evidence.

Doors get both halves, because the finalizer refuses anything else.

The pedestal and the backing block are `smooth_stone`, which is itself a core tier name, so the
sheet's distinct-material count stays exactly the number of names in the tiers and the picture
answers the question "how many materials does the vocabulary have" honestly.

The palette fix is in `views/diagram.py` only, one level above the encoder: the projection's
colours are deduplicated before they become PLTE entries, so the chunk holds one entry per distinct
colour and the encoder's 256 limit stops being a limit on how many names a build may contain. The
alternative the ledger offered, keeping the sheet off the flat path, is a rule nobody can enforce
once `render --views plan_y00` exists in step 6.

## Deviations from the decisions doc

- **D9, "the owner reviews the sheet as part of the gate" and step 8's "stand-in models for block
  entities are ruled on in the Ledger".** This run cannot make that ruling: it is the owner's, it
  is a taste call, and the launch note forbids inventing stand-ins from inside the run. Phase 3
  therefore records the evidence and writes a ledger line that says the ruling is owed to the
  owner with the sheet in front of him, and the manual test steps say how to put it there. Step 8
  is otherwise complete.
- **D9's premise, "deepslate draws no block entities".** Measured false at drop 26.2 for beds,
  signs and hanging signs, which ship real block models. Nothing in the plan depends on the old
  premise; the finding is recorded in the ledger so the decisions doc's "Reported, not verified"
  line stops being repeated as fact.
- **The owed ledger line's either/or.** It offered keeping the sheet off the flat path or
  deduplicating by colour. The plan takes the dedup, because the sheet does not reach the flat
  path today by luck rather than by design (the default set has no flat view), and step 6 adds a
  command that reaches it by name.
- **`docs/10-harness.md`'s 2000 px.** The renderer's own 1024 px ceiling binds first and the sheet
  is sized against that, which satisfies the harness budget with a margin rather than deviating
  from it.

## Decisions made during planning

The launch was non-interactive, so these were settled here rather than with the owner. Each is
reversible in the fixture alone.

- **P1: Pitch 3, 16 columns, one subject per 3 x 3 tile.** Measured: 46 x 3 x 43 bounds, every
  view at or under 1024 px and 382 KB, nothing downscaled. Pitch 2 would draw each block about
  half again bigger, but it leaves no room for a backing block without touching the neighbouring
  tile, and a fence next to a full block connects to it. Readability was traded for the one-block
  per-cell invariant, which is what makes the sheet legible at all.
- **P2: Pedestals, and the pedestal material is `smooth_stone`.** A standing torch, a carpet or a
  flower pot with nothing under it reads as floating and the sheet is supposed to read like a
  shelf of samples. `smooth_stone` is in the core tier, so the pedestal adds no material the tiers
  do not already name and the histogram stays honest.
- **P3: Deduplicate the flat palette by colour rather than keeping the sheet off the flat path.**
  See Deviations. It is byte-for-byte invisible on every build with 54 or fewer materials, which
  is every fixture in the repo.
- **P4: A render-marked test ships with the fixture.** The sheet's whole point is a property of a
  real render (placeholders appear, nothing is downscaled, every undrawable name is a tier name),
  and D13 already has a lane for exactly that. The test asserts the shape of the list, never its
  contents, so a drop bump that changes which blocks have models does not turn into a red test
  that says nothing.
- **P5: The recorded evidence is text, in `docs/work/p2.md`.** No PNG is committed. The owner
  re-renders locally to look at the sheet; the manual steps say how.

## Phase 1: The flat projection's palette is about colours, not names

Pays the owed step-8 ledger line, and comes first because it is independent of everything else in
the step and leaves the flat projections unable to outgrow their own encoder.

### Changes

#### The diagram writer

**File**: `src/baumeister/views/diagram.py`
**Change**: Build the PLTE from distinct colours instead of from materials. Every material still
gets a colour from `assign`; materials that share a colour, which past 54 materials is all of them,
now share one index. Guard the impossible case with the package's own error type rather than the
encoder's bare `ValueError`. The docstring gains a paragraph saying the limit is on distinct
colours, because that is the fact a reader of `png.py`'s `PALETTE_LIMIT` will want.

```python
Slots = tuple[list[Rgb], dict[str, int]]


def _indexed(materials: Sequence[str], colours: Mapping[str, Rgb]) -> Slots:
    """The PLTE and the index of every material in it: one entry per distinct colour.

    BACKGROUND holds index 0 and seeds the table, so air and a material can never share an
    index. No palette colour equals it (a test asserts the clearance), so seeding costs nothing.
    """
```

`diagram_png` then raises `ViewError` when `len(palette) > PALETTE_LIMIT`, naming the count and
saying the projection has more distinct colours than an indexed PNG can carry. `PALETTE_LIMIT` is
imported from `views/png.py` beside `Rgb` and `indexed_png`.

### Success criteria

Automated:

- [x] `uv run pytest tests/test_views_diagram.py` passes, including the existing
      `test_the_huts_plan_is_a_small_indexed_png_of_its_own_materials`, which asserts the hut's
      PLTE unchanged and is the proof that no real build's picture moved
- [x] A new test builds a `Projection` of 300 distinct material names and asserts the PLTE holds
      at most 56 entries, that the overflow materials all index the same entry, and that the
      image still decodes
- [x] A new test monkeypatches `assign` to hand back 300 distinct colours and asserts
      `diagram_png` raises `ViewError`, not `ValueError`
- [x] `uv run pytest -m "not paste and not assets"` passes
- [x] `uv run ruff check .`, `uv run ruff format --check .` and `uv run pyright` are clean

### Missions

- M1 · The palette is one entry per colour
  class: specified · deterministic
  taste: low · difficulty: low
  writes: src/baumeister/views/diagram.py, tests/test_views_diagram.py
  pattern: src/baumeister/views/diagram.py itself (the docstring voice and the way `assign`
  states its residual cost), tests/test_views_diagram.py (properties of the palette, never its
  values)
  forbid: src/baumeister/views/png.py; src/baumeister/views/projection.py; fixtures/**;
  renderer/**; docs/**; .github/**; no change to any golden under tests/goldens/
  stop: Phase 1 Automated criteria
  depends on: none

## Phase 2: The sheet

The fixture and its fast-lane test. Independent of Phase 1: disjoint write sets, and neither
reads the other.

### Changes

#### The coverage sheet

**File**: `fixtures/coverage.py`
**Change**: New blueprint. Reads the tiers, lays out one subject per tile, and says in its
docstring what the sheet is for, how to read it (tier order, file order, row major, 16 columns,
north-west origin) and why the three mounting rules exist.

```python
API_VERSION = 0

PITCH = 3
"""Cells between one subject and the next. Three, not two: a wall-mounted block needs a backing
block one cell north of it, and at a pitch of two that backing would touch the tile behind."""

COLUMNS = 16
GROUND = "smooth_stone"
"""Pedestals and backing blocks. A core tier name, so the sheet's material count is exactly the
number of names the tiers hold."""


def subjects() -> tuple[str, ...]:
    """Every core and decor name, tier order then file order. Read at build time, so a name added
    to tiers.toml lands on the sheet with no edit here."""
```

The three mounting rules and the door rule, as the Approach states them. The blueprint uses no
`b.rng`: the same seed and any other seed give the same sheet.

**File**: `tests/test_coverage_sheet.py`
**Change**: New test module, fast lane, built through the `fixture_grid` fixture (the pattern
`tests/test_views_levels.py` and `tests/test_gate_p1.py` already use). It asserts:

- Every name in `default_tiers()` appears exactly once as a subject, and the sheet's distinct
  materials are exactly those names. This is the test that proves the tiers are read rather than
  copied.
- No two subjects are orthogonally adjacent, and every finalized fence, wall and pane in the sheet
  has all four sides `false` while every stair is `shape=straight`: nothing connected to anything.
- Every door has its upper half (the sheet would not finalize otherwise, so this is a statement of
  why, in a place a reader will find it).
- The sheet fits the render budget: `ImageBudget.of(bounds.size).pixels_per_block` is at least 16,
  with the measured numbers in a comment.
- `default_views(grid)` is the four isometrics, `top`, and exactly one section, with no cutaway,
  because a flat sheet has no storey.
- The build is deterministic: two builds at different seeds give the same cells.

One render-marked test in the same module (`@pytest.mark.render`, taking the `renderer` fixture
the other render tests take) renders the sheet into `tmp_path` through `render_iteration` and
asserts that no view was downscaled, that every image is inside the harness budget, that
`unrendered` is non-empty, and that every name on it is a tier name. It asserts the shape of the
list, never its contents.

### Success criteria

Automated:

- [x] `uv run pytest tests/test_coverage_sheet.py -m "not render"` passes
- [x] `uv run pytest -m "not paste and not assets"` passes
- [x] `uv run python -c "from fixtures.coverage import subjects; print(len(subjects()))"` prints
      238 on this drop
- [x] `uv run ruff check .`, `uv run ruff format --check .` and `uv run pyright` are clean
      (`fixtures/` is inside pyright's include list and strict mode applies)

Manual (needs Node and the asset cache; it is the next phase's automated criterion):

- [ ] none

### Missions

- M2 · The sheet and its fast-lane test
  class: specified · deterministic
  taste: med · difficulty: med
  writes: fixtures/coverage.py, tests/test_coverage_sheet.py
  pattern: fixtures/gate_p1.py (a fixture whose zones sit an air cell apart, and its docstring
  voice), tests/test_gate_p1.py (presence and property assertions rather than coordinates),
  tests/test_views_levels.py (reaching a fixture blueprint through `fixture_grid`)
  forbid: src/**; renderer/**; .github/**; scripts/**; docs/**; fixtures/gate_p1.py;
  fixtures/hut.py; no new dependency; no hard-coded list of block names
  stop: Phase 2 Automated criteria
  depends on: none

## Phase 3: Render it once and record what it showed

The point of the step. Produces the evidence and writes it down where the work order keeps it.

### Changes

#### The render

Run, from the repo root:

```
uv run baumeister build fixtures/coverage.py --seed 1
```

It prints the run path and six render paths. Read `iter_01/views.json`. If the renderer cannot run
here (no Node, no `xvfb`, an empty asset cache), do not invent a list: leave the Results section
saying the sheet has not been rendered, say so in the verdict, and stop. A fabricated `unrendered`
list is worse than no step 8.

#### The work order's Results

**File**: `docs/work/p2.md`
**Change**: Replace `Not yet run.` under `## Results` with a step 8 subsection holding the
evidence:

- The count and the `unrendered` list verbatim, one name per line, each with its count from
  `views.json`.
- The sheet's shape: bounds, block count, distinct materials, and the six view names.
- The measured budget: each view's pixel size and byte size, and that nothing was downscaled.
- What the sheet showed beyond the list, in plain sentences: which reportedly-undrawable families
  in fact drew, and anything that drew wrongly rather than not at all (untinted leaves and grass
  are expected; record what is actually seen).

#### The ledger

**File**: `docs/work/p2.md`
**Change**: Delete the owed step-8 line. Add dated lines for: the route taken on the palette and
why; the measured layout and budget numbers; the block-entity finding against D9's reported
premise; and the line saying the stand-in ruling is owed to the owner, with the command that puts
the sheet in front of him.

### Success criteria

Automated:

- [x] `uv run baumeister build fixtures/coverage.py --seed 1` exits 0 and prints a run path and
      six render paths
- [x] A one-off reader over `<run>/iter_01/views.json` (the implementer writes it; `jq` is not a
      dependency here) prints the `unrendered` count, every name with its count, and every view's
      `pixels` and `bytes`. Every byte count is under 512000 and every pixel side is at or under
      1024, which is how "no view was downscaled" is checked
- [x] `uv run pytest tests/test_coverage_sheet.py -m render` passes with
      `BAUMEISTER_REQUIRE_RENDERER=1 BAUMEISTER_REQUIRE_ASSETS=1`, so a silent skip cannot pass
      for a green
- [x] `grep -A 40 '^## Results' docs/work/p2.md` shows the count and every name on the list
- [x] `! grep -q 'owed (step 8)' docs/work/p2.md` succeeds: the owed line is gone

Manual (the owner):

- [ ] Open `top.png` and `iso_045.png` from the run and read the sheet: every cell holds one block,
      the magenta cubes are where the list says they are, and nothing reads as two blocks fused
- [ ] Rule on stand-in models for the blocks on the list, and record the ruling in the ledger

### Missions

- M3 · Render once, record the evidence
  class: specified · eyes
  taste: med · difficulty: low
  writes: docs/work/p2.md
  pattern: docs/work/p2.md's own Ledger (one dated line per ruling, the owed-line convention) and
  its Status table; the step 5 ledger lines for how a measurement is written down
  forbid: src/**; fixtures/**; tests/**; renderer/**; .github/**; docs/decisions/**; the Status
  table's step 8 row, which whoever lands the run fills in; no committed PNG; no invented list
  stop: Phase 3 Automated criteria
  depends on: M2

## Validation Commands

In order, fastest first.

- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run pyright`
- `uv run pytest -m "not paste and not assets"` (the fast suite; seconds, and it starts no
  container)
- `uv run pytest tests/test_views_diagram.py tests/test_coverage_sheet.py` (the changed and new
  tests, named explicitly)
- `BAUMEISTER_REQUIRE_RENDERER=1 BAUMEISTER_REQUIRE_ASSETS=1 uv run pytest -m render` (the render
  lane: needs Node, `renderer/node_modules` and the asset cache; about a second of drawing plus
  process start. Required here because the phase adds a fixture whose whole point is what the
  renderer does with it)
- `uv run baumeister build fixtures/coverage.py --seed 1` (the sheet itself; it must print a run
  path and six render paths, and `iter_01/views.json` must carry a non-empty `unrendered`)

Not run, and why: `uv run pytest -m paste` is omitted because nothing here touches the registry,
the finalizer, the schematic writer or delivery; `uv run pytest -m assets` is omitted because the
asset cache and the version pin are untouched. No production build exists in this repo, so there is
no final-gate build step. Never `uv run pytest` unqualified: it pulls in the paste lane.

## Testing

Both test seams already exist and neither is new.

- **Fast lane, `tests/test_coverage_sheet.py` without the marker.** The sheet is a pure function of
  the tier files, so everything about its shape is checkable with no Node and no cache: coverage,
  spacing, non-connection, determinism, and the budget arithmetic through `ImageBudget.of`. Prior
  art: `tests/test_gate_p1.py` asserts presence and finalized properties rather than coordinates,
  which is what keeps a fixture free to be rearranged.
- **Render lane, the same module with `@pytest.mark.render`.** D13's lane, and the same `renderer`
  fixture every other render test takes, which skips without Node or the cache and fails instead
  of skipping when `BAUMEISTER_REQUIRE_RENDERER` is set, as CI sets it. It asserts properties of
  the render, never an image.
- **`tests/test_views_diagram.py`** keeps its existing shape: the palette's measured properties,
  never its 54 values. The two new cases there are about the PLTE's size and the error type, not
  about colours.

No golden moves in this step. The hut's plan PNG is byte-identical after the palette fix, which the
existing diagram test asserts on its own.

## Manual test steps

1. `uv run baumeister build fixtures/coverage.py --seed 1` from the repo root. It prints a run path
   and six render paths.
2. Open `<run>/iter_01/renders/top.png`. Expect a 16-column grid of cells, one block per cell on a
   pale pedestal, in tier and file order: core masonry first, decor materials last. Every cell
   should hold exactly one thing and no cell should touch its neighbour.
3. Open `<run>/iter_01/renders/iso_045.png` and one of the other three isometrics. This is the view
   that shows shape: stairs, slabs, fences, lanterns, flower pots. Look for anything drawn wrongly
   rather than not at all, which the `unrendered` list cannot tell you about.
4. Find the magenta cubes and check them against the `unrendered` list in
   `<run>/iter_01/views.json`. They should agree exactly, and the list should match what Results
   in `docs/work/p2.md` records.
5. Rule on stand-in models: for each name on the list, decide whether a hand-written model is worth
   it in P2 or whether the magenta cube is the honest answer. Record the ruling as a dated ledger
   line in `docs/work/p2.md`. That line is the last thing step 8 is waiting on.

## Status notes

- 2026-09-18: written and approved in one unattended pass. The procedure's review round was
  auto-approved per the Factory phase contract; every call the user would have been asked for is
  recorded under **Decisions made during planning**, and every amendment the operator's launch
  note made to the decisions doc is under **Deviations from the decisions doc**.
- 2026-09-18: the layout, the budget numbers and the 14-name `unrendered` list in **Current state**
  were measured while planning, with a throwaway prototype of the sheet rendered through
  `scripts/render_views.py` at drop 26.2. Nothing of that prototype was kept; the fixture is still
  Phase 2's to write, and the list in Results must come from the real render, not from this plan.
