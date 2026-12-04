---
type: decisions
title: P3 building API and technique library v0
date: 2026-09-20
status: decided
phase: P3
upstream:
  - docs/07-roadmap.md
  - docs/04-building-api.md
  - docs/09-evaluation.md
  - docs/decisions/2026-09-16-p1-core.md
  - docs/decisions/2026-09-18-p2-renderer.md
  - docs/work/p2.md
tags: [decisions, building-api, techniques, lint, interiors]
---

# Decisions: P3 building API and technique library v0

P3 gives the blueprint author a vocabulary: primitives that take material
sets, openings and roofs that set their own states, interior primitives,
rooms derived from the grid, lint, and the first named techniques. It ends
with a cottage written in that vocabulary scoring four or above on every
rubric line in `docs/09-evaluation.md`, inside and out. This document holds
the calls a human made before the phase was planned; it binds every P3
Factory run. Grilled 2026-09-20, appended each round.

## D1: P2 closes by record before P3 implementation starts

**Context**: P2's gate is recorded not passed under the original D4. Under
the 2026-09-20 amendment the three sealed rounds clear the defect half of
the bar. The clean twin's stair is one riser short, found independently by
two hunters, so the clean-twin clause fails on a true positive.
**Options**: fix the riser and run one more sealed pass on the clean twin ·
close P2 by record with the riser noted, no re-hunt · leave P2 open and let
the P3 cottage supersede the gate house.
**Decision**: P2 is closed out by record before P3 implementation begins,
and there will likely be no re-hunt. The riser is a fixture bug, not a
renderer or instrument gap, and the rounds already established that the
render set and `query` surface every planted defect kind. P3 plans assume
P2 closed.

## D2: A sealed agent writes the gate cottage from the API reference alone

**Context**: The roadmap says "hand-written." The API is built for an agent,
and P2's amended D4 already ruled a sealed agent a fair stand-in for the
eventual customer with the owner as judge.
**Options**: the owner writes it · a sealed agent writes it from the
generated API reference and the rubric, with no skill, no style file and no
repository access · an agent writes it inside the repository with full
context.
**Decision**: A sealed agent writes the gate cottage given only the
generated API reference, the technique catalog and the rubric. No skill, no
style file, no repository. The owner judges against the rubric. This is a
dry run of P4 without the procedure, so what it measures is the vocabulary.

## D3: The gate cottage is API-native, and raw placements are counted

**Context**: If the author can fall back to `set_block` for anything hard, a
capable author hides a weak API, which is the hiding this gate exists to
prevent. Zero raw calls is unrealistic for a chimney cap or a one-off
furnishing.
**Options**: raw verbs forbidden in the gate cottage · raw verbs allowed,
counted by lint, with a ceiling in the gate condition · raw verbs unbounded,
rubric only.
**Decision**: Raw verbs are allowed and counted. Lint reports the share of
placed cells that came from the raw escape hatch rather than from a
primitive or technique, and the gate condition carries a ceiling (the
planner proposes the number; five percent is the starting figure). Every
raw call the author needed is read at the gate as the signal for which
primitive or technique is missing.

## D4: The cottage comes early and chooses the techniques

**Context**: The outline reads as build everything, then write the cottage.
P1 and P2 both went thinnest path first. Thirty-six techniques were
extracted from the community guides; fifteen or so are in scope.
**Options**: primitives and material sets first, then a first cottage in
primitives alone, then rooms and lint, then techniques chosen by what that
cottage lacks against the rubric, then the gate cottage · the outline's
order, techniques before any cottage exists · split the phase so lint ships
after the gate.
**Decision**: The first order. A cottage in primitives alone is written as
soon as primitives and material sets exist; its rubric scores are the
evidence for which techniques the phase implements. Lint stays inside P3:
the P4 skill runs it in every loop, and its checks are cheap once rooms
exist.

### D4 amendment, 2026-09-20: the fifteen techniques the early cottage chose

The early cottage (step 6) scored 4, 3, 4, 3, 4, 3, 4, 3 with zero raw placements. Depth,
Roof and Interior missed the bar, and the gut check follows them. The three batches
implement, in order:

**Batch one, depth and openings**: `framed_opening`, `window_row`, `wall_relief`, `quoins`,
`plinth`.

**Batch two, roof and weathering**: `weather`, `dormer`, `lean_to`, `roof_trim`, `chimney`.

**Batch three, interior**: `stairwell`, `hearth`, `furnish`, `light_rhythm`, `apron`.

Each is named by a rubric line that missed and by a composition the sealed author wrote out
longhand. `furnish` is D15's "furnishing techniques, if the early cottage shows the rubric
wants them" resolving to yes. The evidence, including the author's own notes, is
`docs/validations/2026-09-20-p3-s06-early-cottage.md`.

## D5: Rooms are derived from the finalized grid, never declared

**Context**: Lint, interior cameras and the replacement for P2's level
heuristic all need to know what a room is. ADR-003 makes the grid the
truth; `query` reads `final.schem` and nothing else.
**Options**: derived, enclosed air flood-filled from the finalized grid with
doors and lights found where they sit · declared, an interior primitive
registers room metadata that lint and the renderer consume · both, with
lint reporting where intent and fact disagree.
**Decision**: Derived, for P3. A derived room cannot be lied to by a
blueprint that calls a room primitive and then knocks a wall out. Declared
rooms as intent are a later shape for the studio, not a gate need. The P2
ledger's warning stands: a stairwell and an open mezzanine are floor
openings, and only derived reachability tells them from a hole.

## D6: A technique is a registered function over a region; the catalog is generated

**Context**: ADR-008 says code plus data, `03-architecture.md` lists the
technique catalog under data, ADR-016 says implemented as code. Three docs,
no single answer.
**Options**: a plain function over a region with the catalog generated from
its docstring and signature · a hand-maintained data entry beside a function
· classes with apply and describe methods.
**Decision**: A technique is a plain function such as
`corner_pillars(region, material)`, marked by a small registration decorator
so the reference generator, lint's raw-placement count (D3) and later the
studio can enumerate what exists. The catalog the agent reads is generated
from the code and cannot drift from it. Code is the truth; the data
directory holds palettes and tables, not technique descriptions.

## D7: Material sets are a value with fixed roles, and a bare block is one

**Context**: `04-building-api.md` names primary, secondary and trim roles,
each optionally weighted.
**Options**: a `MaterialSet` value with named roles, a bare block string
accepted anywhere a set is · free-form dicts · sets only ever loaded from
style palette data.
**Decision**: A `MaterialSet` value with a fixed small role vocabulary
(primary, secondary, trim, accent). A bare block string is accepted
wherever a set is and means one role, one block, so `walls(region,
"cobblestone")` works on day one and a weighted three-role set is the same
call with more texture. Weighted picks draw from the build's seeded
generator, so a seed still reproduces a grid. Style palettes loaded from
data produce the same value.

## D8: Regions are the shared value every primitive takes and returns

**Context**: Nothing returns anything today; blueprints are hand-computed
coordinates. The growth path in `04-building-api.md`, promoting an author's
helper into the library, needs helpers and primitives to share a type.
**Options**: a `Region` value, an axis-aligned box in the blueprint's own
coordinates, taken and returned by every primitive · raw corner tuples,
nothing returned · a scene graph of nodes with parents.
**Decision**: `Region`. `gable_roof(walls_region, ...)` and
`inset_windows(region, depth=1)` chain on it, and a helper written inside a
blueprint speaks the same value. Blueprints keep writing in world
coordinates with the origin anywhere; build space stays a derived frame, as
in P2.

## D9: Lint is a command and a build step

**Context**: `03-architecture.md` reserves `lint.json` in `iter_NN/`; the
P4 procedure runs lint after every build.
**Options**: command reading `final.schem` like `query`, and `build` runs it
too, writing `lint.json` and printing a one-line summary · command only ·
build only.
**Decision**: Both. `baumeister lint` reads a finished run like `query`;
`build` runs the same checks, writes `lint.json` beside `views.json` and
prints a one-line summary, which saves the agent a turn. Build never fails
on a lint finding: a failed build is a broken blueprint, not a bad one.

## D10: Style palettes ship as TOML

**Context**: `05-data-strategy.md` says one YAML file per style; P1 D8 says
shipped runtime data is TOML under `src/baumeister/data/`.
**Decision**: TOML, under the package, per P1 D8. The YAML mention in
`05-data-strategy.md` is corrected in the same commit that lands this
document.

## D11: A first API reference generator ships in P3

**Context**: D2 hands the sealed author the generated API reference; the
roadmap puts the generator in P4.
**Options**: a first generator in P3, docstrings and signatures of every
registered primitive and technique rendered to one markdown file under a
token budget · the author reads the source · a hand-written reference for
the gate.
**Decision**: The first generator ships in P3. The gate then tests the same
artifact P4 ships, and the author never sees implementation tricks an end
user would not. P4 keeps the skill file, the style file and the procedure.

## D12: The gate is lint clean, under the raw ceiling, rubric four or above

**Context**: `09-evaluation.md` says rubric four or above on every line.
Lint and the raw-placement count (D3) now exist inside the phase. P2's
amended D4 carried forward that one reading pass by one reader is not
reliably enough.
**Options**: lint clean plus the raw ceiling plus the rubric, one judge ·
rubric only · two judges.
**Decision**: Lint clean, raw placements under the D3 ceiling, rubric four
or above on every line, judged by the owner alone from the render set,
`query` and `lint` output. The sealed author (D2) gets a turn budget and
iterates the way P4 will, so the one-reader finding is the author's to
handle inside its session; for the judge it is recorded as out of scope
here and carried to P4's critique procedure.

## D13: Primitives are tested by properties, the paste lane, and a technique sheet

**Context**: P2 D13 chose properties and determinism over goldens.
`04-building-api.md` says a technique is validated by a render before and
after.
**Options**: property tests on the grid, the paste lane where the finalizer
is touched, and a technique sheet fixture rendered once for the eye ·
golden grids per primitive · render assertions per technique.
**Decision**: The first. Property tests state what a primitive guarantees
(a wall of thickness two leaves the interior air; every course of a 45
degree gable has stairs facing down-slope; a door primitive yields a
two-cell door the finalizer completes). Anything that touches the
finalizer runs the paste lane. `fixtures/techniques.py` applies every
registered technique to a plain box and is rendered once, before and after,
so the owner sees each one; it is the phase's inspectable artifact and the
source of the catalog's example images later.

## D14: The asset cache widens to entity textures; no stand-in models

**Context**: Sixteen furnishing blocks draw with the missing-texture
checker because their sprites are under `textures/entity`; fourteen have no
block model at all (chests, banners, decorated pots). The P2 ledger named
the cache widening as the obvious P3 candidate.
**Options**: widen the cache and annotate the unrendered names in the tier
data · also write stand-in models for chests and banners · leave it for P4.
**Decision**: Widen the cache to `textures/entity` as one small step, which
fixes beds and signs outright. No stand-in models. The fourteen unrendered
names are annotated in `tiers.toml` so the generated reference tells the
author they will not draw, and they stay out of the default furnishing
vocabulary until someone writes a model. The assets lane counts move and
are updated in the same step.

## D15: Interior primitives are structural, plus one supported single-block placement

**Context**: Furnishing vocabularies are taste. D3 counts raw placements,
so furnishing through raw verbs would raise the count for the wrong reason.
**Options**: structural primitives plus `place(block, at, facing)` for a
single decor block that checks its support and counts as API-native ·
furnishing primitives such as bed, table, kitchen · structural only,
furnishing through raw verbs.
**Decision**: The first. `floor`, `interior_wall`, `stair_run`, `ladder`,
`door`, `light` with valid supports, and `place`. Furnishing a kitchen is
many `place` calls and never raw. Furnishing techniques, if the early
cottage (D4) shows the rubric wants them, are techniques.

## D16: Primitives and techniques are free functions taking `b` first

**Context**: `b` has four verbs today. The growth path in
`04-building-api.md` promotes an author's helper into the library.
**Options**: free functions imported from `baumeister.api`, `walls(b,
region, "cobblestone")` · methods on the context, `b.walls(...)` · both.
**Decision**: Free functions. A helper an author writes inside a blueprint
has exactly the same shape as a shipped primitive, so promotion is a file
move and a decorator. `b` keeps the raw verbs and `rng` and gains only what
a function needs to write through it.

## D17: Nine lint checks over derived rooms; rooms replace the level heuristic

**Context**: `09-evaluation.md` lists ten checks; proportion outliers waits
for P6 tables. P2 D8 promised that P3 rooms replace `detect_levels`.
**Options**: the nine, with unlit meaning no light-emitting block in a
derived room and flat walls using a fixed run length · a subset matching
the P2 planted defects · the nine plus real light propagation.
**Decision**: The nine: floating blocks, floor gaps, unsupported doors,
unreachable levels, unlit rooms, sealed rooms, off-palette blocks, roof
coverage, flat walls. Unlit is the absence of a light-emitting block in the
room, not a light-level computation. Flat walls use one fixed run length as
the first threshold, hand-set and marked as such. Levels are the floors of
derived rooms, so `query plan --level N`, the default cutaways and lint all
see the same storeys; `views/levels.py` is retired or reduced to a fallback
for a build with no rooms.

## D18: All four roof families in v0

**Context**: `04-building-api.md` lists gable, hip, flat, shed. The
benchmark set has a chapel, a barn, a mill and a gatehouse.
**Options**: all four · gable and shed only · all four plus gambrel and dome.
**Decision**: All four. Corner and overhang correctness is hardest in the
roof primitive and is best proved now under the paste lane, and hip and
shed appear in the benchmark set immediately after P4.

## D19: Model routing

**Context**: P2 was Opus planning and implementing, GLM reviewing, Fable on
the one taste step.
**Options**: the same, Fable on the taste steps, Opus as the sealed cottage
author · Fable everywhere · Opus everywhere.
**Decision**: GLM reviews every run. Opus plans and implements the
primitive, room, lint, reference and asset steps. Fable plans and
implements the technique-selection ruling's fixtures and the technique
batches, because what a technique looks like on the sheet is taste. The
sealed cottage author in steps 6 and 13 is an Opus session, the likeliest
P4 customer. Codex is used for nothing.

## D20: The work order shape

**Decision**: Thirteen steps, the early cottage in the middle per D4:
values, massing, openings and roofs, interior and post-hoc, reference
generator, early cottage, rooms, lint, entity textures, three technique
batches, gate. Written out with done-conditions and dependencies in
`docs/work/p3.md`. Names inside a step are the planner's to adjust.

## Tried and rejected

- Re-hunting the clean twin after the riser fix: the rounds already
  established what the gate was for; a fourth session buys a line on paper.
- The owner hand-writing the gate cottage: tests a human's patience with
  the vocabulary rather than the eventual author's.
- Forbidding raw verbs in the gate cottage: zero is unrealistic and would
  push the author into contortions that hide the same gap differently.
- Splitting lint into its own phase after the gate: the P4 skill needs it
  in every loop.
- Declared rooms: a blueprint can claim a room it did not build.
- A hand-maintained technique catalog beside the code: two sources of truth
  that drift.
- Technique classes: more ceremony than a blueprint author thinks in.
- Free-form material dicts: a technique could not ask a set for its trim
  and rely on an answer.
- Raw corner tuples for primitives: nothing composes and nothing can be
  promoted.
- A scene graph: more than the cottage needs and a second model of the
  build beside the grid.
- Lint as a build-only or command-only step: the agent either pays a turn
  or cannot re-ask.
- The sealed author reading the source: shows tricks an end user never
  sees, so the gate would test the wrong artifact.
- A second judge at the gate: welcome, not required, per `09-evaluation.md`.
- Golden grids per primitive: brittle for the same reason golden PNGs were.
- Stand-in models for chests and banners: taste work with no gate need;
  the reference says they do not draw instead.
- Furnishing primitives (bed, table, kitchen): taste, so techniques, and
  only the ones the early cottage asks for.
- Primitives as methods on `b`: one god object, and promoting a helper
  becomes a change to the context.
- Real light propagation for the unlit check: a rabbit hole with no gate
  need; a lantern in every room is what the rubric wants.
- Gable and shed only: the benchmark set asks for hip and shed right after
  P4, and the roof is where corners are hardest.
- Fable on every P3 step: the primitives are mechanical and Opus builds
  them well.

## What the gate named, and where each piece goes (2026-09-20)

The step 13 gate produced its list of vocabulary gaps, which is what D3 and D12 exist for.
Ruled by the owner on 2026-09-20, the line drawn between a trap and a ceiling: a trap lets an
author do something reasonable and punishes it in a way it cannot diagnose, and it makes P4's
benchmark measure our landmines instead of our skill; a ceiling caps quality and says so
honestly, and P4's bar is three or above.

**Fixed inside P3** (`p3-fix-traps`): the undocumented `flat_walls` semantics, `chimney`'s open
flue shipping a `roof_coverage` finding, `lean_to`'s unannounced plate sealing a room,
`framed_opening`'s unavoidable sill, no primitive that cuts a plain hole, and a roof that will
not report the ridge and skin heights the build already knows.

**Fixed inside P3, as its own run** (`p3-fix-reserve`): `reserve` on every technique that runs
along a face, taking several bays rather than one. A design change across five techniques, not
a parameter add, which is why it is not bundled with the six above.

**Deferred past P4**: roofs that can meet. Valleys, abutment, a cross wing. The gate author's
own top ask and the largest piece of work on the list. It caps quality rather than breaking the
loop, and its right design is far clearer after a skill-driven agent has built ten prompts than
after one author built one cottage, which is what P5's benchmark and P6's data are for. Named
in `docs/validations/2026-09-20-p3-s13-gate.md` and carried, not lost.

**Carried to P5**: the raw share cannot see a carve, because `box` is a registered primitive and
a one-cell `box(..., "air")` through a plinth is attributed. An input to the scored lint.

## Out of scope

- The skill file, the style file and the procedure: P4.
- Block-entity stand-in models.
- Declared rooms and any room metadata in the manifest or sidecar.
- The one-reader reliability finding from P2: an input to P4's critique
  procedure.
- Proportion tables and technique detectors on the corpus: P6; primitive
  defaults in P3 are hand-set and marked as such.
- The interior camera: deferred. Reopened in the ledger only if the early
  cottage's Interior score says the cutaways and sections are not enough.
- Gambrel, mansard, saltbox, Dutch gable and dome roofs.

## Open questions for the planner

- The exact `Region` API: construction from corners or from origin and
  size, faces and edges as sub-regions, inset and outset.
- The raw-placement ceiling number for D3 and D12; five percent is the
  starting figure.
- The registration decorator's shape and what the reference generator
  reads from it: signature, docstring, example.
- Which technique names land in which of the three batches; the early
  cottage's rubric scores decide the list and the ledger records it.
- The flat-wall run length and the room-detection minimum volume.
- How `place` decides a block's valid support per family, and whether it
  reuses the finalizer's neighbourhood view.
- The token budget for the generated reference.
- What `lint.json` carries per check: counts and the first N locations in
  build space is the starting shape.
