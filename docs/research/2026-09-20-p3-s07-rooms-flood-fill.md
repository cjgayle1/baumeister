---
type: research
title: Rooms and levels — flood-filling enclosed air from the finalized grid
date: 2026-09-20
status: complete
phase: P3
work-order: docs/work/p3.md, step 7
upstream:
  - docs/work/p3.md
  - docs/decisions/2026-09-20-p3-building-api.md
tags: [research, rooms, levels, views, query, flood-fill, finalize]
---

# Research: rooms and levels — flood-filling enclosed air from the finalized grid

Step 7 asks for rooms derived from the finalized grid by flood-filling enclosed air, each
carrying its floor, ceiling height, doors and light-emitting blocks, with levels becoming the
floors of rooms so `query plan --level N`, `query stats` and the default cutaways all read the
same storeys, and `views/levels.py` reduced to a fallback for a build with no rooms. Nothing in
the codebase computes a room or a flood fill over volume today; the one precedent is a 2D,
per-course, four-connected BFS already living in `views/floors.py`. The gate house fixture does
contain exactly five walled compartments and two storeys, matching the work order's stated
outcome, but a plain whole-building 3D flood fill would not find five regions: the stairwell
carries an unbroken air shaft from the ground-floor hall straight into the upper-floor study,
merging what should be two rooms into one. That is the central algorithmic fact this research
turned up, and it is the same hazard D5 names by name.

**Commit**: `0531fea` on `main`

## Question

As given: rooms derived from the finalized grid by flood-filling enclosed air, each with its
floor, ceiling height, doors and light-emitting blocks found where they sit; levels become the
floors of rooms so `query plan --level N`, `query stats` and the default cutaways come from the
same storeys; `views/levels.py` reduced to the fallback for a build with no rooms. Sharper form
researched: what does the codebase already have to build this from (grid, finalize, existing
flood-fill precedent, door/light data), what exactly consumes the current level heuristic and
must be repointed, and does the P2 gate house's actual geometry produce "five rooms, two levels"
under a naive flood fill, or does something about its shape force a design choice on the planner?

## Summary

- **F1**: Nothing in `src/baumeister/` computes a room, an enclosed volume, or any 3D
  connected-components today. The one flood-fill precedent in the whole codebase is
  `_reachable_from_the_edge` in `views/floors.py:80-102`, a `collections.deque` BFS, four-connected,
  over one horizontal course's air cells — the literal template to generalize, not to reuse as-is.
- **F2**: The gate house fixture (`fixtures/gate_p2_house.py`) is structurally five walled
  compartments (pantry, hall, kitchen, study, loft) over two storeys, matching the work order's
  "five rooms and two levels" by inspection — **but** a plain whole-building 3D flood fill of
  enclosed air does not find five regions. Tracing the stairwell column at `x=7, z=2`
  (`fixtures/gate_p2_house.py:202-211`, floor opening at `fixtures/gate_p2_house.py:117-118`) shows
  an unbroken air path from the ground-floor hall's open volume (y=3), through the carved floor
  opening (y=4), into the upper-floor study's open volume (y=5+). A naive flood fill merges hall
  and study into one region, yielding four regions, not five. D5 names this exact hazard by name:
  "a stairwell and an open mezzanine are floor openings, and only derived reachability tells them
  from a hole" (`docs/decisions/2026-09-20-p3-building-api.md:100-101`). Getting to five rooms
  requires flood-filling bounded by level (floor-to-ceiling per storey), not one pass over the
  whole build's air.
- **F3**: Four production call sites read the current level heuristic and all four must be
  repointed or given a room-aware source: `views/defaults.py:17,47` (`default_views()`'s
  `cut_yNN` generation), `query/answers.py:31,87,109` (`plan_answer`'s level indexing,
  `stats_answer`'s per-level rows), and `render/sidecar.py` (`ViewsSidecar.of()` embeds the whole
  `LevelReport` into `views.json`, in a package outside `views/` and `query/`). The task's stated
  write set names `src/baumeister/views/levels.py` and `src/baumeister/query/` but not
  `views/defaults.py` (same package, different file) or `render/sidecar.py` (a different package
  entirely) — both are real consumers and the work order's own promise ("the default cutaways come
  from the same storeys") cannot be kept without touching at least `views/defaults.py`.
- **F4**: `Grid` has no bounding-box iteration or neighbourhood query; it is a sparse
  `dict[Cell, BlockState]` plus an append-only event log (`grid.py:69-90`). Air is absence: a cell
  not in the dict, or a cell explicitly written as `minecraft:air`, are the same thing
  (`grid.py:8-11, 83-90`). A room-derivation flood fill must build its own visited-set BFS/DFS over
  candidate coordinates, exactly as `floors.py`'s BFS already does for one course.
- **F5**: "Finalized" is not a flag on `Grid` — it is a distinct `Grid` value returned by
  `finalize()` (`finalize/finalizer.py:51-75`), built by replaying the input grid's events and then
  recomputing "owned" properties (fence/wall/pane/bar connection sides, wall `up`, stair `shape`,
  door `hinge` — P1 D7, `docs/decisions/2026-09-16-p1-core.md:108-117`) via `Grid.set_finalized`
  (`grid.py:115-128`), which only rewrites already-placed cells and logs nothing. `query` already
  reads exactly this value back from `final.schem` (`query/source.py:32-51`), so room derivation
  sits at the same seam `query` and `render/sidecar.py` already read from — no new plumbing needed
  to reach a finalized grid, only to compute something new over it.
- **F6**: No `door` primitive exists yet (P3 step 3, "Openings and roofs," is still `todo`). The
  only existing door-cell shape comes from pre-API fixtures and the finalizer: a door is always two
  vertical cells, `half=lower`/`half=upper`, same block name, with `hinge` recomputed by
  `finalize/doors.py:16-28` and `facing`/`half`/`open`/`powered` left as authored (P1 D7). A room's
  "doors found where they sit" must therefore key off structural classification —
  `Kind.DOOR` in the finalize shape-facts table (`finalize/facts.py:45-55`, checked via
  `Neighbourhood.kinds_of`) or `ShapeFamily.DOOR` in the registry (`registry/families.py:31-40,
  75-76`, `"hinge" in properties and "half" in properties`) — not off any primitive's label, since
  none exists this wave.
- **F7**: No per-block light-emission data exists anywhere: not in `registry/data/registry/26.2.json`
  (properties/default/family only), not in the finalize shape-facts table's bit vector
  (`finalize/facts.py:28-39`, sturdy/full_block/covers_* only — no light bit). The only usable
  source is the hand-authored `[core] light` and `[decor] light` groups in
  `data/palettes/tiers.toml:32,35-39` (lantern, torch, wall_torch, soul/copper variants, candles,
  sea lantern, jack o'lantern, campfire), loaded via `palette.py`'s `PaletteTiers`. D17 confirms this
  is the intended mechanism: "Unlit is the absence of a light-emitting block in the room, not a
  light-level computation" (`docs/decisions/2026-09-20-p3-building-api.md:258-260`) — but nothing
  today exposes "is this a light-emitting block" as one queryable set; a caller would need to read
  `groups[tier]["light"]` across both `core` and `decor` tiers specifically.
  `PaletteTiers.tier(name)` classifies core/decor/off, not light-vs-not.
- **F8**: The P3 step-1 API surface (`Region`, `MaterialSet`, the registration decorator,
  `BuildContext`) is fully landed and stable. `Region` deliberately carries no `split` or `centre`
  (recorded in the P3 ledger as "added by the step that wants it," `docs/work/p3.md:232-237`) —
  worth flagging since a room's footprint is a natural `Region`-shaped value, but nothing in the
  landed API gives a flood-fill result a ready-made way to become one without new `Region`
  construction (e.g. `Region.corners`/`Region.sized` from the room's measured bounds, which is
  already the same pattern `Region.of(bounds)` uses for a whole grid).
- **F9**: `tests/test_gate_p2.py` asserts `detect_levels`/`default_views`/`default_section` output
  against the gate house directly (no golden text files exist for `gate_p2` at all — only `hut`
  and `gate_p1` have `tests/goldens/*.txt`). The assertions at `test_gate_p2.py:127-136` (floor/cut
  y-values), `:139-140` (eight-view default set including `cut_y04`, `cut_y09`), and `:176-182`
  (`storeys(clean) == storeys(defects)`, built on `detect_levels`) are exactly what step 7 must
  keep passing (with a new source) or deliberately rewrite. `tests/goldens/hut_query_stats.txt` and
  `tests/goldens/gate_p1_query_stats.txt` embed the literal `levels`/`signal`/`level N` text
  `query stats` prints today — these are real candidates for "the P2 goldens that change."
- **F10**: `fixtures/gate_p1.py` (flat, zero levels detected today per
  `tests/test_views_levels.py:74-79`) is the existing fixture for "a build with no enclosed air
  still gets a default set" — no new fixture is needed to prove that done-condition.
- **F11**: No `hypothesis`-style property library is used anywhere (verified: no dependency, no
  import). "Property tests" in this codebase means pytest `parametrize`/loop over a
  `dict[str, Callable[[], Grid]]` table of fixture-building functions, asserting an invariant
  across every entry (`tests/test_finalize.py:11-73` is the clearest example) — the pattern a
  `rooms/` test suite should follow.

## Findings

### No existing room or 3D flood-fill concept

A repo-wide search for "room" turns up only false positives (`headroom`, `mushroom` block names,
"room to spare" in prose). The nearest existing concepts are level detection
(`views/levels.py:67-93`, a per-column vertical signal, no horizontal partitioning at all) and
floor openings (`views/floors.py:50-102`, a real flood fill but confined to one horizontal course).

`floor_openings` (`views/floors.py:50-73`) computes, for one course, which cells have nothing under
them by: collecting every empty `(column, row)` at `y - 1`, flood-filling four-connected outward
from the scan frame's edge (`_reachable_from_the_edge`, `views/floors.py:80-102`), and reporting
`empty - reachable_from_edge` (true enclosed openings, not the sky around a roof overhang or the
ground beyond a porch). Its own docstring calls this "the reader's, and P3's" problem to solve for
the stairwell-vs-hole distinction (`views/floors.py:19-26`) — i.e. this module already knows it is
not the room concept and defers to what step 7 builds.

### The gate house's geometry forces a level-bounded flood fill, not a whole-building one

`fixtures/gate_p2_house.py` lays out (world coordinates, roof overhang aside):

- Ground floor (y=0 floor, walls y=1–3, `GROUND, GROUND_TOP = 0, 3`): **pantry** (x=1–3, z=1–3,
  walled at `PANTRY_WALL_X=4` and a z=4 partition that stops at x=3 so it does not also wall the
  hall, `gate_p2_house.py:195-196`, one door at `(4,1,2)` facing west unless `SEALED_UNLIT_ROOM` is
  planted, `:198`), **hall** (the remaining ground-floor volume west of the kitchen wall, holding
  the front door and stair), **kitchen** (x=10–13, walled at `KITCHEN_WALL_X=9` with a door at z=5,
  `:193-194`).
- Upper floor (y=4 floor, walls y=5–7, `UPPER, UPPER_TOP = 4, 7`): the same `KITCHEN_WALL_X=9`
  partition splits **study** (west) from **loft** (east), `:192-194`.

That is five walled-and-doored compartments and two storeys — matching the work order's stated
outcome by inspection (`fixtures/gate_p2_house.py:1-6` docstring names exactly these five: "a
pantry, a hall and a kitchen" downstairs, "a study and a loft" upstairs).

The stair (`_stair`, `gate_p2_house.py:202-211`) climbs `x=7` from `z=1` (y=1) to `z=4` (y=4), one
tread per riser with a solid fill block under each ascending tread at the *same* z as that tread.
The upper floor is carved open (air) at exactly `(7,4,2)` and `(7,4,3)` (`_floors`,
`gate_p2_house.py:117-118`) to let a climber's head through. Tracing the column `x=7, z=2` cell by
cell: y=0 solid (floor), y=1 solid (stair fill from the z=3 tread's under-fill), y=2 solid (the
z=2 tread itself), **y=3 is never written — air**, **y=4 is the explicit floor opening — air**,
y=5+ is the study's open volume. That is an unbroken four-connected-equivalent air path from the
hall's open ground-floor volume straight into the study's open upper-floor volume, with nothing
but the stair's own solid blocks (which do not sit in this particular column) in the way.

A plain whole-building 3D flood fill of all enclosed air, seeded from outside and inverted
(analogous to `_reachable_from_the_edge` but over the whole volume rather than one course), would
therefore merge hall and study into **one** connected region, producing **four** rooms, not five.
This is not a fixture bug: D5 states the exact case by name — "a stairwell and an open mezzanine
are floor openings, and only derived reachability tells them from a hole"
(`docs/decisions/2026-09-20-p3-building-api.md:100-101`) — and P2's own ledger already measured
this same stairwell opening as build-space floor-opening marks at `(8,3)`/`(8,4)`
(`docs/work/p2.md:475-488`). Getting to "five rooms, two levels" as the done-condition demands
means the flood fill has to be bounded by level (one storey's floor-to-ceiling volume at a time,
consistent with "levels are the floors of rooms"), with the stairwell's floor opening read as a
*connector* between two rooms on two different levels rather than as a seam that merges them into
one room spanning both. This is the one substantive algorithmic decision this research surfaces
for the planner; see Open questions.

The porch (`_porch`, `gate_p2_house.py:214-229`) is not enclosed on any side past one block high
and stays open to its own roof — it would not flood-fill as a room, and is not one of the five.

### Every current consumer of the level heuristic

- `views/defaults.py:17,47` — `default_views(grid)` calls `detect_levels(grid).levels` to emit one
  `cut_yNN` name per level (from `level.cut_y`), alongside four fixed isometrics, `top`, and one
  section from `default_section(grid)`. This is the "default cutaways" the work order names
  directly.
- `query/answers.py:31,87,109` — `plan_answer` (`:71-94`) does 1-based indexing into
  `detect_levels(grid).levels` for `--level N`; `stats_answer` (`:97-128`) reports a `levels` row,
  a `signal` row, and one `_level_facts` row per level (floor/plan/cut y, standing count, open
  count — the last computed via `floor_openings` at that level's `plan_y`, deliberately the same
  function `query plan`'s drawing marks come from, so the two counts cannot drift — `answers.py:
  194-200`).
- `render/sidecar.py` — `ViewsSidecar.of()` embeds the entire `LevelReport` (threshold, signal,
  every level's floor/plan/cut/standing) into `views.json`'s `levels` block, via
  `levels=detect_levels(grid)` in its constructor call and serialized in `as_dict()`. This is a
  fourth call site, in the `render/` package, outside both `views/` and `query/` — the two packages
  the task's write set names.
- `views/__init__.py:17-26` re-exports `detect_levels`, `Level`, `LevelReport`, `Section`,
  `default_section`, and the tuning constants as the package's declared surface.

No other production module imports `views.levels`.

### The finalized-grid seam room derivation sits on

`Grid.set_finalized` (`grid.py:115-128`) only rewrites already-placed cells and appends no event;
"finalized" is a property of *which* `Grid` object you hold, not a flag on `Grid` itself.
`finalize()` (`finalize/finalizer.py:51-75`) produces that new grid: it completes every placed cell
against the registry, then runs a priority-queue fixed-point pass recomputing connection states for
fence/wall/pane/stairs/door families (P1 D7: always recomputes connection sides, wall `up`, stair
`shape`, door `hinge`; always respects `facing`/`half`/slab `type`/`open`/`powered` as the blueprint
wrote them — `registry/families.py:43-51`, `owned_properties()`). The input grid is never mutated.

The pipeline order is blueprint → `finalize()` → `Build.of(finalized)` → delivery
(`pipeline.py`, `build_run`), and `final.schem` is written from the *finalized* grid only.
`query/source.py:read_run()` rebuilds a fresh `Grid` from `final.schem` and never touches
`events.jsonl` or any `iter_NN/` content — this is the exact value `detect_levels`,
`floor_openings`, and (per D5) room derivation all already operate on or should operate on: the
finalized grid, reached the same way `query` already reaches it.

### Doors and light-emitting blocks: what data exists to find them "where they sit"

No `door` primitive exists yet (P3 step 3 is `todo`). The only existing door-cell shape comes from
`finalize/doors.py:16-28` (two vertical cells, matched by name, `half=lower`/`half=upper`, `hinge`
recomputed) and pre-API fixtures that hand-write the same two-block pattern
(`fixtures/gate_p2_house.py:172-174`, `fixtures/hut.py:16,29-30`, `fixtures/gate_p1.py:20-84`).
Classification is structural, not primitive-based: `Kind.DOOR` in the finalize shape-facts table
(`finalize/facts.py:45-55`, consulted via `Neighbourhood.kinds_of`) or `ShapeFamily.DOOR` in the
registry (`registry/families.py:75-76`, `"hinge" in properties and "half" in properties`). Either
is usable today without waiting on step 3's `door` primitive to land.

Light-emitting blocks have no numeric or tagged data anywhere in the registry or finalize-facts
tables (grepped both JSON tables and every `.py` under `registry/`/`finalize/` for
`light|luminance|luminanc`, no hits beyond prose). The only usable source is
`data/palettes/tiers.toml`'s hand-authored `[core] light` (`lantern`, `torch`, `wall_torch`) and
`[decor] light` (`soul_lantern`, `copper_lantern`, `soul_torch`, `soul_wall_torch`, `copper_torch`,
`copper_wall_torch`, four candle colors, `sea_lantern`, `jack_o_lantern`, `campfire`,
`soul_campfire`) groups, loaded via `palette.py`'s `PaletteTiers`. D17 confirms a name-membership
check, not a light-level computation, is the intended design
(`docs/decisions/2026-09-20-p3-building-api.md:258-260`, and "Tried and rejected":
"real light propagation for the unlit check: a rabbit hole with no gate need"). Nothing today
exposes "the set of light-emitting block names" as one queryable value — a caller would need to
read `groups["core"]["light"] | groups["decor"]["light"]` specifically, since `PaletteTiers.tier()`
only classifies core/decor/off, not by group name.

### What the P3 step-1 API hands step 7

`Region` (`api/region.py:106-247`), `MaterialSet` (`api/materials.py`), the registration decorator
(`api/registration.py`), and `BuildContext` (`blueprint.py:73-136`) are all landed and stable.
Room derivation is read-only over a finalized `Grid` — it does not write through `b`, so it has no
direct dependency on the registration decorator or `BuildContext`. `Region.of(bounds)`
(`api/region.py:145-148`) is the existing pattern for lifting a measured `Bounds` into an authored
value; a `Room`'s footprint could follow the same shape (`Region.corners`/`Region.sized` from the
flood fill's measured extent) if the planner wants a room's footprint expressed as a `Region`
rather than a bespoke shape. `Region` deliberately carries no `split` or `centre` yet — recorded in
the ledger as intentionally left for "the step that wants it" (`docs/work/p3.md:232-237`) — so if
room derivation wants either, it is this step's to add, not to assume already exists. The task's
constraint that nothing under `src/baumeister/api/` is in this step's write set means any such
addition to `Region` would need a ruling (see Open questions) or must be avoided by building the
room's footprint value inside the new `rooms/` package instead.

### Existing tests and goldens that room derivation touches

`tests/test_gate_p2.py` asserts level output against the gate house directly, with no golden text
files (none exist for `gate_p2` under `tests/goldens/` — only `hut` and `gate_p1` do):

- `test_the_house_is_cottage_scale_with_two_storeys` (`:127-136`): `[level.floor_y ...] ==
  [GROUND, UPPER]` (0, 4), `[level.cut_y ...] == [UPPER, ROOF_CUT]` (4, 9).
- `test_the_default_set_is_eight_views` (`:139-140`): the eight-tuple including `cut_y04`,
  `cut_y09`.
- `test_the_twins_share_one_box_and_one_default_set` (`:176-182`): `storeys(clean) ==
  storeys(defects)`, via a local helper built directly on `detect_levels`.

`tests/test_views_levels.py` and `tests/test_views_defaults.py` test `detect_levels`/
`default_views`/`default_section` directly against `hut`, `gate_p1`, and hand-built grids
(two-storey, roofless courtyard, furniture-on-floor) — these do not touch the gate house but assert
the same functions' behavior and must keep passing (possibly via the fallback path) or be
deliberately narrowed to fallback-only coverage per D17.

`tests/goldens/hut_query_stats.txt` and `tests/goldens/gate_p1_query_stats.txt` embed the literal
`levels`/`signal`/`level N` text `query stats` prints today (e.g. `"levels      1 detected,
threshold 4"`, `"  level 1   floor y 0, plan y 1, cut y 4, 32 standing, 0 open"`). If `query stats`
changes to report room-derived data, this literal text changes and is a direct candidate for "the
P2 goldens that change" the work order names.

`fixtures/gate_p1.py` (flat, zero levels today, confirmed by
`tests/test_views_levels.py:74-79`) is the existing fixture for "a build with no enclosed air still
gets a default set" — no new fixture is needed for that done-condition.

### Testing convention: no hypothesis, table-driven pytest over fixture grids

No `hypothesis` dependency exists (`pyproject.toml`, `src/`, `tests/` all grepped clean). What P1
D13/P2 D13 call "properties" is plain pytest `parametrize`/loop over a
`dict[str, Callable[[], Grid]]` table of fixture-building functions
(`fixtures/structures.py:340`'s `FIXTURES` table, consumed by `tests/test_finalize.py:11-73`'s
idempotence/cell-preservation/owned-property invariants) — a table of grids, an invariant asserted
across every entry, not per-case golden expected values (except where the golden *is* the point,
as in the `query`/`views` text goldens). A `rooms/` test suite should follow the same shape: a
table of grid builders (or reuse of `hut`, `gate_p1`, `gate_p2_house` and its defect twin) plus
invariants (e.g. "every room's floor is a placed, non-air cell one course below its lowest air
cell," "a room's door count equals the count of `Kind.DOOR` cells on its boundary").

## Modules and seams

- **`src/baumeister/rooms/`** (new, in the write set) — the flood fill itself and `Room`/
  `RoomReport`-shaped frozen dataclasses. No existing package to extend; this is a new seam,
  following the `finalize/`/`views/`/`query/` convention of an `__init__.py` import surface plus an
  `errors.py` for package-local exceptions.
- **`src/baumeister/views/levels.py`** (in the write set) — `detect_levels`/`default_section` and
  their `Level`/`LevelReport`/`Section` dataclasses. D17 says this "becomes the fallback for a
  build with no rooms" — the module survives, but its callers change what they try first.
- **`src/baumeister/views/defaults.py`** (same package as `levels.py`, not separately named in the
  write set) — `default_views()`'s `cut_yNN` generation is the literal "default cutaways" the work
  order promises come from rooms; it cannot be left alone if the promise is to hold.
- **`src/baumeister/query/`** (in the write set) — `answers.py`'s `plan_answer`/`stats_answer` are
  the two commands named directly ("`query plan --level N`, `query stats`... come from the same
  storeys").
- **`src/baumeister/render/sidecar.py`** (outside the stated write set, in a different package) —
  `ViewsSidecar.of()` embeds the full `LevelReport` into `views.json` today. This is a real fourth
  consumer with no stated owner in this step's scope; see Open questions.
- **`src/baumeister/views/floors.py`** — not itself in the write set, but its BFS
  (`_reachable_from_the_edge`) is the closest existing flood-fill precedent and the pattern to
  generalize to three dimensions or to chain per-level.
- **`src/baumeister/finalize/facts.py`, `src/baumeister/registry/families.py`** — where door
  classification (`Kind.DOOR`, `ShapeFamily.DOOR`) already lives, usable without waiting on a
  `door` primitive.
- **`src/baumeister/data/palettes/tiers.toml`, `src/baumeister/palette.py`** — the only existing
  light-emitting-block name source (`[core] light`, `[decor] light` groups).
- **`src/baumeister/grid.py`** — `Grid`, `Bounds`, `Cell`; the sparse map and inclusive-bounds value
  room derivation reads from and measures against.
- **`src/baumeister/api/region.py`** — `Region`, out of scope for this step's write set per the
  task, but the existing pattern (`Region.of(bounds)`) for turning a measured extent into an
  authored value, if a room's footprint is expressed this way.

## Conventions to follow

- Frozen dataclass value types with plain fields, each followed by an inline docstring explaining
  what it means and in what frame — the convention `Level`/`LevelReport`/`Section`
  (`views/levels.py:34-64`) and `Floor` (`views/floors.py:37-47`) already use.
- A package's public surface is declared once in `__init__.py` ("nothing outside the package
  reaches into its modules"), with its own `errors.py` for package-local exceptions — the pattern
  every existing subpackage (`finalize/`, `views/`, `query/`, `api/`, `registry/`) follows.
- BFS via `collections.deque`, seeded from a known frontier, growing outward — `views/floors.py:
  80-102`'s `_reachable_from_the_edge` is the literal template; a 3D or per-level generalization
  keeps the same shape (a `set`/`dict` of visited coordinates, a queue, four- or six-connected
  neighbour expansion).
- Module docstrings state the *doctrine*, not just the mechanism, and cite the decision ID that
  settled it (see `views/floors.py:1-27`, `views/levels.py:1-13` for the pattern: why the literal
  signal needs one more clause than a naive reading would give it).
- CLI commands stay thin: `query_plan`/`query_stats` (`cli.py:191-212`) call straight into
  `query/answers.py`'s pure functions and format the result; no new Typer command is implied by
  this step unless the planner decides rooms need their own query surface (not named in the work
  order).
- Test convention: a table of fixture-building `Callable[[], Grid]` functions, `parametrize`d,
  asserting an invariant across every entry (`tests/test_finalize.py:11-73`) — not hypothesis-style
  generated properties, which this codebase does not use anywhere.

## History (from docs/)

- `docs/decisions/2026-09-18-p2-renderer.md` (P2 D8): defined the level heuristic being replaced —
  "a y where the count of solid cells with two air cells above them is a local maximum above a
  threshold" — still an accurate description of `detect_levels` as implemented today.
- `docs/work/p2.md` (2026-09-18 ledger): "D8's level rule is wrong as written and step 3 corrected
  it" — the "something higher is also placed" clause `views/levels.py`'s `_ceilings` helper
  implements, verified against a synthetic two-storey house. Still true; this is the corrected
  version step 7 inherits.
- `docs/work/p2.md` (gate-stair defect narrative, ~lines 302-425, 475-519): the concrete case
  motivating D5's "never declared" ruling — `detect_levels` missed a defective stair riser because
  it sits on no level's own course, so a heuristic reading the grid literally can miss what a
  person means. Directly explains why rooms must be *derived*, not declared, and why floor-opening
  reachability (not a flat signal) is what step 7 must get right.
- `docs/decisions/2026-09-16-p1-core.md` (P1 D7): the finalizer owns connection states (fence,
  wall, pane, bar sides, wall `up`, stair `shape`, door `hinge`) and always recomputes them; binds
  what "doors found where they sit" can rely on — the finalized state, never the raw blueprint
  state, since `hinge` in particular does not exist pre-finalize in any reliable form.
- `docs/decisions/2026-09-20-p3-building-api.md` (D5, D17): the two decisions directly binding this
  step — D5 rules derivation over declaration and names the stairwell/mezzanine hazard explicitly;
  D17 fixes the nine lint checks (for step 8, not this step), defines "unlit" as absence of a
  light-emitting block name rather than a light-level computation, and confirms `views/levels.py`
  "is retired or reduced to a fallback for a build with no rooms."
- `docs/work/p3.md` ledger (2026-09-20, "Left to the planner"): the room minimum volume and the
  flat-wall run length are explicitly unsettled and left to this step's planner — not a gap in this
  research, a deliberately deferred call.
- `docs/09-evaluation.md` (Build lint section): the ten lint checks (nine used per D17, "proportion
  outliers" deferred to P6) that step 8 will judge against rooms this step supplies data for —
  relevant context for what shape `Room`/`RoomReport` should be able to answer later, even though
  judging is out of scope here.

## Open questions

For the planner (mechanics):

- **Flood-fill boundary.** Does room derivation flood-fill per level (bounded by each storey's
  floor and ceiling) so a stairwell's floor opening reads as a connector between two rooms rather
  than a seam that merges them, or does it flood-fill the whole volume and then split on some other
  rule? The gate house's stairwell (F2 above) makes this not a hypothetical: a whole-volume flood
  fill produces four regions, not the five the done-condition names.
- **`views/defaults.py` and `render/sidecar.py`.** Both are real consumers of `detect_levels`
  outside the stated write set (`rooms/`, `views/levels.py`, `query/`). Does the write set
  implicitly cover `views/defaults.py` as part of the same package `levels.py` lives in, and is
  `render/sidecar.py`'s `views.json` `levels` block left reading the raw heuristic on purpose (an
  inconsistency between what `views.json` reports and what `query`/the default set show), or does
  it need a ruling to move in step too?
- **Room footprint shape.** Does a `Room` carry a `Region` (via `Region.of`-style construction from
  its measured bounds, matching the existing pattern), or a bespoke shape local to `rooms/`? `api/`
  is out of this step's write set, so if `Region` needs a new method (e.g. something like `split`
  or a footprint-from-arbitrary-cells constructor) that is itself a scope question.
- **Light-emitting-block set.** Read `tiers.toml`'s `core.light`/`decor.light` groups directly (a
  taste/palette file, not structural registry data) as the light-emitting name set, or introduce a
  new explicit concept? D17 already settles that it's a name check, not light-level math; this
  question is only about which existing name list feeds it.
- **Door detection without a primitive.** Confirm keying off `Kind.DOOR`/`ShapeFamily.DOOR`
  structural classification (available now) rather than waiting on P3 step 3's `door` primitive
  (still `todo`) — the research found no reason this needs to wait, but it is a sequencing call the
  plan should state explicitly given the work order's stated step ordering allows 7 to run beside
  2/3/4.

For the grill (taste): none surfaced. Room minimum volume and the "no enclosed air" default set's
exact composition are mechanics the planner settles, not taste calls.
