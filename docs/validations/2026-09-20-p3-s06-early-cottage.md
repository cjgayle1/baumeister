---
type: validation
title: P3 step 6, the early cottage and the technique selection
date: 2026-09-20
status: recorded
phase: P3
upstream:
  - docs/work/p3.md
  - docs/decisions/2026-09-20-p3-building-api.md
tags: [validation, gate, techniques, building-api]
---

# P3 step 6: the early cottage, scored, and what it chose

The first building written in the P3 vocabulary by an author that had never seen the
repository. Its rubric scores are the evidence for which techniques steps 10, 11 and 12
implement (D4), and its notes are the evidence for what the vocabulary lacks.

## The protocol, and where it deviates

A sealed Opus session in a temporary directory outside the checkout, holding baumeister
installed from the built wheel, a copy of the Node renderer, `reference.md` (the generated
API reference, verbatim) and `rubric.md` (the eight rubric lines and the prompt, a stone
cottage with a mossy roof). No source, no repository, no skill, no style file. It could
build, read its own renders and ask `query`, and it iterated for a 40-turn budget.

Two deviations, both recorded rather than smoothed over.

- **The turn budget ran out before the author wrote its notes.** The building was frozen at
  that moment (md5 `1282bb61530945c561fe1cba1996ba6b`) and the session was then given six
  further turns with write access only, to produce `NOTES.md` and nothing else. The frozen
  file's checksum was unchanged afterwards. The debrief is therefore outside the budget the
  building was built under, which is the right side of the line: the budget bounds iteration
  on the artifact being judged, and the notes are testimony about it.
- **The judge is the driving session, not the owner**, under the 2026-09-20 ruling in the work
  order's ledger that gives the owner the gate at step 13 and the intermediate scoring to the
  driver. The scores below are that judgement and are labelled as such.

One contamination worth naming: the sealed session still loaded the machine's user-level
`~/.claude/CLAUDE.md`, which carries working style and no Baumeister vocabulary. Judged
harmless, recorded anyway.

## The result

**Raw placements: zero.** Every one of the 3052 write events carries a primitive label
(`box` 1437, `floor` 676, `walls` 264, `gable_roof` 215, `scatter` 123, `beam` 112, `place`
102, `pillar` 44, `interior_wall` 28, `window` 23, `stair_run` 15, `light` 9, `door` 4).
Nothing in the building needed `b.set_block` or `b.fill`. The D3 share is 0.0 percent
against a five percent ceiling. That is the single most important number here: the
vocabulary reached everything the author wanted to place. What it did not do is reach it in
one call, which is what the rest of this document is about.

The build is 23 x 18 x 19, 2344 blocks, 3 rooms over 2 levels, 47 materials.
`fixtures/cottage_early.py` reproduces it exactly at seed 1.

## The scores

Scored by the driving session from the render set and `query` alone, one to five, against
`docs/09-evaluation.md`. The gate bar is four or above on every line; this is not the gate.

| Rubric line | Score | Why |
|---|---|---|
| Massing and silhouette | 4 | A clear gable mass, a stack breaking the ridge, a lean-to, a battered plinth. One volume, though: the author dropped a cross wing because two overlapping `walls` calls write a wall through the interior and nothing opens a face |
| Depth and texture | 3 | Corner posts, sills, lintels, shutters and a drip course are real depth, but the rubble panels between the posts are flat planes. No inset, no outset, no pilaster |
| Palette | 4 | The building's own twelve blocks are disciplined and the stone family is graded. The ground dressing is not: coarse dirt at one in ten reads as measles from above |
| Roof | 3 | Right family, real overhang, corners clean. The moss reads as dots rather than as moss, and 45 degrees is the only pitch the vocabulary has, which cost the lean-to and any dormer |
| Openings | 4 | Lintel, sill and shutters on every window, a hooded door with a lamp. Placed by hand, because `window_grid` cannot reserve a bay for a door |
| Interior | 3 | Three rooms, a hearth, a bed, a ladder and a flight, lit throughout. A 60-cell loft holding one bed is not a room that makes sense yet |
| Fidelity to prompt | 4 | A stone cottage, unmistakably. The mossy roof is present and under-delivered |
| Would a builder claim it | 3 | Competent and coherent, and a builder would want the roof weathering and the interior finished before putting their name on it |

Four of eight lines at the bar. The four that miss are Depth, Roof, Interior and the gut
check, and the gut check is downstream of the other three.

## What the misses chose

Fifteen techniques in three batches, each named by a rubric line that missed and by a
composition the author wrote out longhand. The author's own three asks, in its words a
framed opening, a pitch that is not 45 with dormers, and a chimney, are all here.

**Batch one, depth and openings** (Depth 3, Openings 4 with every window hand-dressed):

1. `framed_opening` — glazing, lintel, sill, jamb and optional shutters in one call, over
   any face, doing the direction arithmetic the author wrote a 25-line helper for.
2. `window_row` — openings along a face with a reserved bay, so a wall with a door in it
   can still use a rhythm rather than hand-placed pairs.
3. `wall_relief` — inset and outset banding along a run, the answer to a flat panel and to
   the flat-wall lint check.
4. `quoins` — alternating corner blocks, the stone alternative to the timber posts that
   pulled this cottage toward half-timbered.
5. `plinth` — a battered base course with a drip, which the author built by hand out of two
   boxes and a ring.

**Batch two, roof and weathering** (Roof 3, Fidelity 4, Massing 4):

6. `weather` — clustered probabilistic substitution that may change shape, so moss grows in
   patches over a stair skin. Replaces a hand-rolled loop over `roof.cells()` that is the
   most prompt-relevant surface in the building.
7. `dormer` — cuts the roof plane, walls the cheeks, roofs it and lays the valley.
8. `lean_to` — an attached outshot that resolves its own junction with the wall and eave,
   composing the shallow fall the roof primitives refuse below pitch 1.
9. `roof_trim` — barge board, fascia and ridge detailing.
10. `chimney` — battered base, firebox, flue, drip course and pot, after the roof so it
    punches through. Eight calls today for an object every vernacular building has.

**Batch three, interior** (Interior 3, and the gut check):

11. `stairwell` — cuts its own floor opening, places the flight, rails the edge.
12. `hearth` — firebox, bressummer, mantel and fire, the inside face of the chimney.
13. `furnish` — a parameterized furniture cluster (bed nook, table and seating, counter)
    drawn from the set's roles, which is D15's "furnishing techniques if the early cottage
    asks for them", and it asked.
14. `light_rhythm` — lanterns and sconces spaced through a room on valid supports.
15. `apron` — subsoil, turf and a worn path in one call, with a footprint the author can
    keep tight. The cottage's 874 dirt blocks nobody can see cost it render resolution.

## What the vocabulary got wrong, found by being used

Three defects the author hit that no test had:

- **`Materials` was narrower than the reference.** A weighted list is legal for a role
  inside `MaterialSet.of` and the reference documents it as how a wall mottles, but the
  `Materials` alias every primitive takes was `str | BlockState | MaterialSet`, so a
  weighted list passed straight to `floor` ran correctly and failed our own type gate.
  Fixed in this step: `Materials = Weighted | MaterialSet`.
- **`place`'s support rule is stricter than the game.** A lantern on a fence post and a
  lantern hung under a fence are both refused, and both are legal in vanilla and are the
  most common garden lamp there is. It cost the author two build cycles and both lamps.
  Owed, with the paste lane as its judge.
- **Ten conventions the reference does not state**, recovered by the author through four
  probe builds: that a stair's `facing` is the direction the surface ascends toward, the
  gable's eave and ridge arithmetic, that a loft at eave level always needs a knee wall,
  that `box` accepts `"air"`, that `walls` on a one-course region is a ring while `frame`
  on the same region fills it solid, that `scatter` refuses shape changes, that render
  resolution falls as the bounding box grows so a generous garden costs detail in every
  view, and that `query` answers in build space including in the `cut_` and `sec_` view
  names. Owed as a reference honesty pass before the gate, because the gate measures this
  file and an author should not have to buy these with build cycles.

## The author's notes, verbatim

Build: `cottage.py`, last run `runs/20260920-143909-cottage`, seed 1.
A stone cottage, 13 x 9 on plan, rubble walls on a battered plinth, gable roof with the
ridge east-west, gable-end chimney, plank loft over the east bay reached by a spruce
flight, lean-to woodstore against the north wall, kitchen garden to the south.

**Raw placements: zero.** Every one of the 3052 write events in `events.jsonl` carries a
primitive label (`box` 1437, `floor` 676, `walls` 264, `gable_roof` 215, `scatter` 123,
`beam` 112, `place` 102, `pillar` 44, `interior_wall` 28, `window` 23, `stair_run` 15,
`light` 9, `door` 4). `grep -c '"label":null'` returns 0. Nothing in this building needed
`b.set_block` or `b.fill`. That is the headline: the vocabulary reached everything I
built. What follows is about how far it made me go to get there.

The loop ran out before I applied the last round of fixes. The frozen file is one
iteration behind my notes: see "What I would have changed on the next build" at the end.

---

## 1. What I wanted and could not build

**A dormer.** The biggest loss to the silhouette. There is no dormer primitive, and
nothing to cut a hole in a finished roof plane and re-close it. Doing it by hand means
carving the gable skin with `box("air")`, standing a tiny `walls` box in the hole,
roofing it with a second `gable_roof` whose overhang would collide with the main slope,
and then hand-laying the valley where the two planes meet. Every cell of that valley is a
stair whose facing I would have to reason out myself. I did not attempt it. The cottage's
loft is therefore lit only from the east gable, and the long roof planes are unbroken.

**Any roof pitch other than 45 degrees.** `shed_roof` says it plainly: "a shallower fall
needs a second parameter and a second geometry and is not in this vocabulary yet." That
one sentence removed the lean-to as a primitive could build it. A 3-deep outshot at pitch
1 rises 5 courses with overhang, which puts its high edge above the main eave. The only
way to attach a lean-to to a wall is to make it shallower than the vocabulary allows. So
the woodstore roof is three `beam` calls of pre-oriented stairs:

```python
for z, y in ((-3, 5), (-2, 6), (-1, 7)):
    beam(b, Region.corners((8, y, z), (12, y, z)), [...stairs[facing=south]...])
```

That is a shed roof written out longhand, with the facing I had to derive myself (below).
It is the clearest "a primitive was missing" moment in the file.

**A half-timbered gable.** `gable_roof(ends=)` takes one `Materials` for the whole
triangle. There is no way to say "frame it in the trim role, infill it in plaster", which
is what a medieval gable actually is. Doing it by hand means knowing the triangle's cell
geometry and writing a `box` per timber. I took the all-stone gable instead. Fidelity to
"stone cottage" is fine either way, but the choice was made for me.

**An L-plan with a cross wing.** Two overlapping `walls` calls write a full wall through
the interior where the shells overlap, and there is no parameter to open a face or merge
two shells. I would have had to `box("air")` the shared section and patch the roof
junction by hand. I dropped the cross wing and got my massing variety from the chimney
and the lean-to instead. This is the design decision the vocabulary most visibly steered.

**An arch.** Over the firebox, over the door. Nothing composes one, so the hearth got a
flat timber bressummer (`beam` of dark oak) and the door a flat lintel.

---

## 2. Compositions that should have been one call

Each of these is a thing I wrote out because no call named it. They all worked. They are
all longer than the idea they express.

**A framed window.** I wrote a 25-line `opening()` helper and called it five times. One
window is: `window` for the glazing, a `beam` of `dark_oak_log` for the lintel one course
up and one cell wider each side, a `beam` of `cobblestone_slab[type=top]` for the sill one
course down and one cell outward, and two to four `place` calls for open trapdoor
shutters. The helper has to take both an `outward` direction and an `along` direction and
do `abs()` arithmetic on `direction.step` to work on all four walls. That arithmetic is
exactly what a primitive would hide. `window` is documented as "thin on purpose... so that
`window_grid` has something to compose" and that is true, but what a builder composes is
not a grid of bare holes, it is a dressed opening.

**Windows in rhythm around a door.** `window_grid` centres openings across a face with an
even gap. A 13-wide wall with a door at x=6 cannot use it: there is no `skip`, no
`reserve`, no way to hand it a bay to leave alone. So both long walls are hand-placed
pairs. The grid primitive exists and I could not use it once.

**A chimney.** Eight calls for one object: `box` for the battered base, `box` for the
shaft, `scatter` to moss the lower half, `box("air")` for the flue, `box("air")` for the
firebox, `box` for the firebox back, `floor` for the hearthstone, `beam` for the
bressummer, `light` for the fire, then `walls` twice for the drip course and the pot. A
`chimney(region, materials, *, firebox_facing, height)` would be one of the highest-value
additions in the whole list, because every vernacular building has one.

**Moss on a stone roof.** `scatter` refuses it (section 4). So `weather_the_roof` walks
`roof.cells()`, tests `"stairs" in str(b.get_block(*cell))`, rolls `b.rng` with a chance
biased toward the shaded slope and the lower courses, and `place`s a `moss_block`. Forty
one of the 102 `place` calls in the build are moss. This is the single most
prompt-relevant surface in the building ("a mossy roof") and it is a hand-rolled loop.

**A stairwell.** `stair_run` is explicit that it "cuts no floor opening and carves no
headroom; a stairwell is a hole in a floor and the floor's business." Honest, and it means
the loft deck is two `floor` calls with a deliberate gap, plus a five-iteration loop of
`place("spruce_fence")` for the railing, plus the knowledge that the top tread must sit in
the upper floor course. Three facts to keep in your head to get one stair right.

**A lamp on a post, and a lamp on a bracket.** `pillar` of log, `place` of log for the
arm, `light` of `lantern[hanging=true]` under it. Three calls, twice, because of the
support rule in section 3.

**Ground.** `box` of dirt, `floor` of a weighted sod mix, `scatter` of moss, `floor` of a
path mix, then `box("air")` to clear the grass the meadow put over the path. There is no
terrain primitive and I do not think there should be a big one, but a `pad`/`apron` that
lays subsoil, turf and a worn path in one call would remove five calls from every
blueprint anyone writes.

What did **not** need composing, and deserves credit: `region.corners_at()` fed straight
into a loop of `pillar` gives four timber corner posts in three lines and moves with the
shell. `SHELL.face(...)`, `inset`, `outset` and `moved` all did what they said. The
material-set roles are genuinely good: `pillar(b, post, RUBBLE, role=Role.TRIM)` reads
exactly right, and `FLIGHT = MaterialSet.of("spruce_stairs", secondary="spruce_planks")`
means `stair_run` fills its own stringer with no extra argument.

---

## 3. What I had to discover by experiment

Four probe builds before the first cottage build. Everything here is undocumented in
`reference.md` as far as I could find.

**The stair facing convention.** The single most load-bearing fact for building anything
sloped, and it is nowhere in the reference. I recovered it by building a bare
`gable_roof` and reading it back with `b.get_block`: the north eave carries
`facing=south`, the south eave `facing=north`. So **a stair's `facing` is the direction
the surface ascends toward.** Every hand-built slope in the cottage (the lean-to roof, the
door hood) depends on that sentence, and I had to run a build to learn it. `stair_run`'s
"`facing` is the direction of travel going up" is the same rule stated for one primitive
only; it should be in "Coordinates and block states" as a general convention, because it
governs every stair a blueprint writes by hand.

**Support is a property of the pair, not of the block.** `support_of` reports what a block
needs, and the reference calls it "the same question asked ahead of time". It is not the
same question. `support_of("lantern")` is `{FLOOR}`, but a `spruce_fence` is not a floor:

```
nothing holds minecraft:lantern up at (8, 4, 10): it needs a block under it to stand on,
and the cell below at (8, 3, 10) holds minecraft:spruce_fence
```

Same for hanging from a fence. In vanilla both of those work, and the fence-post lamp is
the most common garden lamp in Minecraft. It cost me two build cycles and turned both
lamps into dark oak log posts. Also refused: `moss_carpet` on `dirt_path`. The refusal
messages are excellent, genuinely the best part of the error surface, and they name the
offending neighbour every time. But the rule they enforce is stricter than the game's and
is not written down.

**`scatter` and `replace` refuse shape changes, and "shape" is finer than it looks.**
`cobblestone_stairs` to `moss_block` is refused, which is reasonable. `dirt_path` to
`gravel` is also refused, with "minecraft:dirt_path is a full block that does not fill its
cell". That one is invisible from the block list. It means a worn path cannot be scattered
into existence, only mixed at `floor` time with a weighted list. Both refusals are correct
behaviour and both are only discoverable by hitting them.

**The trim role writes an unoriented stair at the ridge.** From probe 3, an odd-span
`gable_roof("oak_stairs")` with no declared trim put a bare `minecraft:oak_stairs` with no
`facing` property at the ridge line. The trim role falls back to primary, primary is a
stair family, and the ridge is not part of the facing loop. `Role`'s docstring advertises
trim as "a ridge or a gable end", which is exactly what made me pass a stair set and get
an unoriented block. The fix is to declare trim as full blocks, which I did
(`moss_block` / `mossy_cobblestone`), and which also happens to be the right look. A roof
material set whose trim is undeclared should probably refuse, or the docstring should say
"declare trim as a full block or a slab".

**`walls` on a one-course region is a ring.** Not stated, follows from the definition, and
it is the only way I found to draw a perimeter course. I used it twice on the chimney (the
drip course and the pot). Worth an example in the docstring, because the obvious candidate
is wrong: **`frame` on a flat region fills it solid**, since every cell of a one-high
region is within `thickness` of both y-faces and therefore "within thickness of two or
more faces". I expected `frame` to give me the ring and it would have given me a slab.

**Gable roof geometry, measured.** Eave lands at wall top + 1. `overhang` applies on all
four sides including the ridge axis, so you get a verge overhang at the gable ends for
free. The returned region includes the overhang. Ridge height is eave + (span - 1) / 2
where span is the footprint plus twice the overhang. All of that is implied by the prose
and none of it is stated as numbers; I measured it with `get_block` before I could place a
loft, a chimney height or a lean-to that clears the eave.

**A consequence of that geometry worth naming: a loft floor laid at eave level always has
exactly one air cell at the wall line.** The roof steps in one cell per course, so at the
wall the underside is two courses above the eave. Any usable upper storey needs a knee
wall, which means the floor must sit *below* the eave. That is why the cottage's loft deck
is at y=6 with the wall running to y=7. I worked this out on paper after three false
starts, and it is the kind of thing a `loft` or `upper_floor` primitive would just know.

**`box` accepts `"air"`.** Confirmed by probe. It is how you carve, and it is not
mentioned anywhere, though `replace`'s "Air is never matched and never written" hints that
air is a legitimate state elsewhere.

**Blueprints can `print`.** Not documented; it is how I ran every probe.

**Render resolution scales with the bounding box, so terrain competes with the building
for pixels.** Probe 2 (a 12 x 12 pad) rendered at 864 x 864. Probe 3 (9 x 7 building) at
727. The cottage, with its 23 x 19 ground pad, rendered at 512 x 512, and the judge sees
shutters, sills and moss at less than half the pixels per block the probes got. Nothing in
the reference warns that a generous apron costs you detail in every view. It is the single
most consequential thing I learned and I learned it too late to act on.

**The default view set is chosen from the storey detection**, and `query`'s coordinates
are in the build's own frame, not the blueprint's. The stats table reported "level 1 floor
y 3" for a deck I wrote at y=1 (the build's minimum y is -2 because of the subsoil). The
reference does say plan coordinates "count from the build's own north-west floor corner",
but it does not say the same is true of the `cut_yNN` and `sec_` view names, so I picked
the wrong cut height twice when reading the renders.

---

## 4. Things in the reference that misled me

- **"Pick five to fifteen blocks from one tier before designing anything."** Good advice
  about an architectural palette, stated as though it covers the whole build. A cottage
  with a four-value stone palette, one timber, two plank species, glazing, lights,
  furniture, a garden and terrain reports **47 materials**. Twelve of those are the
  building. The other thirty-five are grass, flowers, barrels and a bed. The guidance and
  the thing the lint counts are not the same number, and a reader cannot tell.
- **`Role`'s "trim is... a ridge or a gable end"** next to `gable_roof(ends=)` being a
  separate parameter. Two different mechanisms described with one word. See section 3.
- **`support_of` described as "the same question asked ahead of time".** It is a weaker
  question. See section 3.
- **`scatter`'s "Geometry is untouched, the same way `replace` leaves it untouched"** reads
  as a description of what scatter does for you, not as a refusal you will hit. `replace`
  states the refusal outright; `scatter` should too, since scatter is where you reach for
  weathering and weathering is where you want to swap a stair for a mossy lump.
- **`flat_roof`'s "A parapet or a fascia is a technique, not a parameter here."** There are
  no techniques. Zero are registered. Several docstrings defer work to a layer that does
  not exist yet, which reads as "someone has this covered" until you go looking.

---

## 5. If I had a second pass: three named, parameterized calls

1. **`framed_opening(region, *, outward, lintel, sill, shutters=None, glazing=...)`**, and
   a `window_row(face, count, *, reserve=...)` that lays several along a face while
   leaving a bay for a door. Openings are the one thing the rubric names that the
   vocabulary only half provides: `window` makes a hole, and the lintel, sill, jamb and
   shutter that make it read as a window are four more calls and a direction-arithmetic
   helper every single time. This is the call I actually wrote, twice, badly.

2. **A pitch that is not 45 degrees, plus `dormer(roof, at, width, *, style)`.**
   `gable_roof(pitch=...)` and `shed_roof(pitch=...)` take whole blocks of rise per block
   of run and refuse anything below 1. Half-pitch is what makes a lean-to attachable and a
   large roof proportionate, and the shed docstring already admits it is missing. Dormers
   are what make a 1.5-storey roof read as inhabited. Between them they are most of the
   distance between my roof and a good one.

3. **`chimney(footprint, materials, *, top, firebox=None, flue=True)`**, with
   `weather(region, material, *, chance, cluster=1, allow_shape=False)` as a close third.
   The chimney is eight calls for an object every vernacular building has, and it has to be
   built after the roof so it punches through, which is a sequencing rule nothing tells
   you. And a scatter that grows patches instead of independent freckles, and that can be
   told explicitly "yes, put a full block in that stair cell", would have turned my
   hand-rolled moss loop into one line and made the roof read as moss rather than
   as polka dots.

Runner-up: **`stairwell(shaft, *, facing, railing)`** that cuts its own floor opening,
places the flight and rails the edge. Three primitives and three invariants, every time.

---

## 6. What I would have changed on the next build

Recorded because the file is frozen one iteration short of them, and because they are all
consequences of things above.

- **Shrink the ground pad** from 23 x 19 to roughly 20 x 17 and drop the subsoil from two
  courses to one. 874 of the 2344 blocks in this build are dirt nobody can see. It would
  push the renders back above 512 px and give every detail more pixels.
- **Cut `coarse_dirt` in the sod mix** from 1 in 10 to about 1 in 20. In the top view it
  reads as measles rather than as worn ground.
- **Cluster the roof moss** rather than rolling per cell, and lift the overall rate. From
  above, a "mossy roof" should read green in the mass; mine reads grey with green dots.
- **A ground-floor window in the east gable** at z=6, one wide, with shutters. That
  elevation is the only blank one, and the stair behind it clears that cell.
- Re-examine the **dark oak corner posts**. At 512 px they are the strongest thing in the
  image and they pull the building toward half-timbered when the prompt says stone. Stone
  brick quoins are the alternative I did not get to test.
