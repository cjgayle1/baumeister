# Evaluation

Taste is the whole wager, so the project needs a way to tell whether a
change made builds better. Three instruments, used together at every gate
from P3 on.

## The benchmark set

About ten fixed prompts, kept in `benchmarks/prompts.yaml`, chosen to span
the v1 scope (rustic medieval, cottage scale, interiors required):

- a stone cottage with a mossy roof
- a two-story timber-framed house with an attic
- a small chapel with a bell tower
- a blacksmith's workshop with a chimney
- a farmhouse with an attached barn
- a watchtower with an interior spiral stair
- a tavern with a ground-floor common room and rooms above
- a well house and a small storage shed
- a mill by a stream, water excluded
- a gatehouse with a walkway

Prompts are frozen. New prompts get added as new entries, never edited,
so results stay comparable across phases.

## Build lint

Automated, deterministic, run on every build and reported per prompt. Nine
checks over the rooms derived from the finalized grid, plus one number about
who wrote the build rather than about what it is. Checks:

- **Floating blocks**: placed cells in a six-connected component that never
  reaches the build's lowest course, so they read as detached from the
  building. Not a chain of support tests: a chain flags every roof eave and
  every porch slab.
- **Floor gaps**: cells in a storey's floor, inside a room, with nothing
  under them and no stair or ladder climbing to them. The same cells
  `query plan` marks; lint is where the marks are judged.
- **Unsupported doors**: doors with nothing to stand on either side, along
  the door's own facing axis.
- **Unreachable levels**: a storey above the lowest whose floor holds no
  stairwell, a stairwell being a floor opening with a stair or a ladder
  climbing the courses between the two storeys. A bare opening is not a
  connector: if it were, a hole in a floor would prove the storey above it
  reachable and this check and the floor-gap check would contradict each
  other on the same cell.
- **Unlit rooms**: rooms with no light-emitting block in them. The tier
  file's light group is the whole definition, not a light-level
  computation (P3 D17).
- **Sealed rooms**: enclosed spaces with no door.
- **Off-palette blocks**: blocks outside the allowed tiers. The chosen
  half of "chosen palette or allowed tiers" is not answerable after a
  build finishes, because nothing retains which material set drew a cell,
  so this check is the tiers half.
- **Roof coverage**: interior cells open to the sky. A floor above is
  itself a placed course, so a room under another room is covered.
- **Flat walls**: exterior runs at one depth longer than `FLAT_WALL_RUN`,
  per side and per storey course.
- **Proportion outliers**: measures far outside the corpus tables, once
  P6 exists.

Beside them, the **raw-placement share**: the fraction of placed cells the
author wrote through `set_block` or `fill` rather than through a primitive
or a technique (P3 D3). A share of cells and never of calls, so one raw
fill over a chimney does not read as one blemish, measured against a
ceiling of five percent. Every cell is attributed to the **first** event
that placed something there, never the last, because `replace` and
`scatter` are themselves primitives: under a last-event reading a blueprint
could raw-fill a wall, replace it with the block it already holds, and
launder the fill into looking API-native.

Beside the raw share, the **carve share** (P5 D6): cells the blueprint
emptied back to air after an earlier event filled them, through a raw
verb, `box` or any other writer that is not an opening cutter. It exists
because `box` is a registered primitive, so the raw share attributes a
one-cell `box(..., "air")` through a plinth and never sees it. Carves
count as distinct cells and are kept even when they are refilled, measured
over the same placed cells as the raw share, with no ceiling. The six
cutters it exempts, `doorway`, `stairwell`, `hearth`, `chimney`, `dormer`
and `wall_relief`, are named and justified in `lint/carve.py` and held
there by a test against the catalog.

Two of the numbers lint judges by are hand-set first thresholds and are
marked as such in the code. `FLAT_WALL_RUN` (`lint/thresholds.py`) is the
longest exterior run at one depth that is not yet flat. `ROOM_MIN_CELLS`
(`rooms/derive.py`) is the smallest enclosed air that is a room rather than
a nook. Both are guesses that read right on the builds we have; P6's corpus
tables are what settles them.

Each check yields a count, a unit of its own and the locations of what it
found, in build space and in the blueprint's own coordinates. `lint.json`
carries `clean`, the number of checks that found nothing, as a convenience
number; nothing is scored off it.
Lint is ground truth the agent also uses during the loop, so a build that
finishes should already be clean, and what the gate reads is the per-check
counts, the locations, the raw share and the carve share. A finding never
fails a build: a failed build is a broken blueprint, not a bad one (P3 D9).

## The rubric

Adapted from the GDMC competition's judging criteria. Scored one to five,
per build, from the render set, `query` output and lint:

- **Massing and silhouette**: reads as intentional from a distance.
- **Depth and texture**: no flat walls, gradients and trim where builders
  put them.
- **Palette**: disciplined, biome-appropriate, deliberate ratios.
- **Roof**: correct family for the style, overhang, clean corners.
- **Openings**: windows and doors placed with rhythm and framed.
- **Interior**: floors, circulation, light, rooms that make sense.
- **Fidelity to prompt**: the thing asked for is the thing built.
- **Would a builder claim it**: the gut check.

The owner is the judge of record at a phase gate. Between gates a model
judge scores against the same anchors, calibrated against the owner's scores
on a small set, and every report states how far the two agree (P5 D1).

### The scale

The scale exists so that builds of the same prompt can be compared across
runs, arms and phases, and so that a gate bar ("four or above", "three or
above") means the same thing every time it is read. It is fixed against what
builders do, not against what the current phase can do: a four in P6 is the
same building it was at the P3 gate, and a later phase beats an earlier one
by building better, never by reading the numbers again. The owner and the
model judge read this same text.

- **1**: The line is missing or broken outright: no roof, no interior, no
  way in, not the thing asked for. A 1 is named here once and no line below
  repeats it.
- **2**: The line was attempted and went wrong. A builder would be
  embarrassed by it and would redo it, not adjust it.
- **3**: Sound and plain. A builder would not be embarrassed by it and
  would not point at it either.
- **4**: Deliberate. A builder would show it: the choices are visible and
  they are a builder's choices.
- **5**: A build a skilled builder would put their name on. No build on
  record has reached it on any line.

A score is a whole number. A build sits at the highest anchor whose every
clause it shows; an anchor that says "all of 4" asks for the 4 as well. A
judge torn between two scores gives the lower, so a half resolves down: a
"3.5" or a "3 or 4" is a 3. A gate bar is only worth reading if a hedged
four does not clear it, and the rule is what lets two judges land on the
same number.

A judge reads the render set (the four corner views `iso_045`, `iso_135`,
`iso_225` and `iso_315`, `top`, a `cut_yNN` cutaway for each storey, and the
section), the straight-on views `iso_000`, `iso_090` and `iso_180` where a
build has them, `query plan` for every level with its `*` marks for open
floor, `query stats` (dimensions, levels and rooms, the materials histogram,
the `oriented` section) and lint's findings. Where text and a picture
disagree, the text is right: a render flatters a floating mass and hides a
hole. A judge never reads the blueprint, the author's notes, the style file,
or which arm or phase built it, and scores nothing that can only be known
from them. A lint finding is evidence of a fault that can be seen; a clean
lint earns no score on any line, because lint is scored as its own
instrument. The raw share and the carve share say who wrote a build, not
what it is, and are not evidence here.

### Anchors

Each line names where it is judged, then what a 2, a 3, a 4 and a 5 look
like there. The anchors hold for every prompt in the benchmark set; the
examples in brackets are examples.

#### Massing and silhouette

Look at: the four corner views and `top` for the volumes and the outline, and
the dimensions in `query stats` for the proportions.

- **2**: Volumes that fight or do not add up: a roof far too big or too
  small for the body, parts stuck on that line up with nothing, masses
  lint reports as floating, or proportions that make the subject hard to
  name from its outline.
- **3**: A box with a roof on it. The outline is right for the subject and
  no more than that: one volume, an unbroken roofline, much the same from
  every corner.
- **4**: Deliberate volumes. Something projects from the main body (a
  porch, an outshot, a stair turret, a buttressed stack), something breaks
  the roofline (a chimney, a dormer, a bell tower), and each has a visible
  reason to be where it is.
- **5**: A composition. One main volume with lesser ones ranked under it,
  a different building from each corner without being random, heights and
  spans in proportion, and an outline that names the subject in silhouette
  alone.

#### Depth and texture

Look at: the corner views for what stands proud of each face or sits back
from it, the straight-on views where the build has them for the surface, and
lint's flat-walls findings, which name the face and course of a long run at
one depth.

- **2**: Bare planes or noise. Faces of one block with nothing proud and
  nothing recessed, or a random mix scattered over the whole face that
  reads as static, not as stonework or timber.
- **3**: Flat runs of one material. There is some relief (a frame at the
  door, a step at the foot), but most of a face is one plane, or the trim
  is drawn in another block and lies flush with the wall.
- **4**: A surface on every face. Things stand proud or sit back (a
  plinth, corner posts or quoins, sills, lintels, a band between storeys),
  the trim is where a builder would put it, and the wall's own mix is one
  main block with a few relatives.
- **5**: Layered. Three depths or more on the main faces (recessed
  glazing, the wall plane, a proud frame or plinth or eave), texture that
  follows a cause (darker and damper at the foot, weathered below the
  eaves), and no face treated as the back.

#### Palette

Look at: the materials histogram in `query stats` for which blocks and in
what shares, setting the ground aside; the corner views for whether wall,
roof and trim read apart; lint's off-palette findings. Whether the roof is
in a different material from the wall is judged here, not under Roof.

- **2**: Blocks that do not belong to the subject or to each other (a
  bright or modern block on a medieval building), one block for
  everything, or so many in near-equal shares that none reads as the wall.
- **3**: Plausible and arbitrary or muddy. The blocks suit the subject,
  but too few read as distinct: wall, roof and trim share one family or
  one tone so the parts merge, or the shares look unchosen.
- **4**: A family that looks chosen. Wall, roof and frame or trim each
  have their own material and read apart from a distance, each part is
  one main block with relatives at clearly smaller shares, and ageing
  (moss, cracks) sits where damp and weather would put it.
- **5**: Nothing a builder would swap. All of 4, and contrast is used to
  lead the eye (a dark frame on a pale wall, or the reverse), the wall
  changes from foot to eave for a reason, and accents are few enough to
  count.

#### Roof

Look at: `top` for the plan of the roof, its ridge and verges; the corner
views for pitch, overhang and edges; the section for what lies behind the
slope and whether sky shows through; lint's roof-coverage findings. This
line is the roof's form; its material against the wall's is Palette.

- **2**: Wrong for the building or unfinished: a flat lid or a pyramid
  where the subject wants a pitched roof, a pitch so steep or so shallow
  it reads as a tent or a lid, or slopes that fail to meet and leave
  holes.
- **3**: The right shape with careless edges. No overhang or a token one,
  bare verges, a ridge that is only where two slopes happen to meet, and
  raw steps where the roof turns a corner or meets a chimney or dormer.
- **4**: The correct family for the style (for rustic medieval a pitched
  gable, hip or catslide), a real overhang at the eaves, finished verges,
  a ridge treated as a line of its own, and corners that resolve.
  Chimneys and dormers sit in the slope without visible holes.
- **5**: The roof is a feature. All of 4, and the slope has life (a break
  of pitch, a sag, courses that vary), every junction is tight from above
  and in the section, and the roofline is as considered as the walls
  under it.

#### Openings

Look at: the straight-on views where the build has them, otherwise the corner
views, for spacing, alignment and frames; `query plan` for where each door
and window sits in its wall and what stands either side of a door; the
`oriented` section of `query stats` for which way doors face; lint's
unsupported-door findings.

- **2**: Misplaced or miscounted. A window jammed against a corner or cut
  across by a floor, a door that opens onto nothing or faces the wrong
  way, a face with no openings where the room behind needs one, or a wall
  that is mostly glass.
- **3**: Holes in a wall. Sensibly sized and placed, but punched: glass
  and doors lie in the wall plane with no sill, lintel or jambs, and the
  spacing follows no pattern.
- **4**: Rhythm and frames. Windows repeat at a regular spacing, line up
  between storeys and keep a margin at the corners, each is framed and
  not punched (a lintel, a sill, jambs or shutters), and the door is
  marked as the way in, with something to step on.
- **5**: The openings carry the face. All of 4, and sizes answer the
  rooms behind them (a larger window on a hall, a slit on a stair), the
  frames have depth, the entrance is where the eye goes first, and
  nothing is crowded or stacked without a reason.

#### Interior

Look at: each `cut_yNN` and the section for the rooms and storey heights;
`query plan` for every level for layout, furniture and the `*` marks;
`query stats` for rooms, doors and lights per room; lint's findings on floor
gaps, unreachable levels, unlit rooms and sealed rooms.

- **2**: A shell. Floor missing in places, a storey that cannot be
  reached, rooms in the dark, or blocks dropped inside in no arrangement.
- **3**: A lit empty box. Floors and light are there and every storey can
  be reached, but the rooms hold little, or the furniture lines the walls
  without making a place of any of them.
- **4**: Rooms a person could use. Floors, a way between levels, light
  where it is wanted, and each room readable for a purpose from what
  stands in it (a hearth and a table, a bed, a forge, an altar), with
  clear floor to walk through.
- **5**: Lived in. All of 4, and every room on every level is furnished
  for its use with no half left empty, the inside answers the outside
  (the hearth under the chimney, windows where the rooms want them), and
  the subject of the prompt is as plain inside as out.

#### Fidelity to prompt

Look at: the prompt first, then every view; `query stats` for dimensions and
storeys; `query plan` for the things the prompt names that are inside (a
spiral stair, a common room). Style and the quality of the interior have
their own lines and are not counted again here.

- **2**: A different thing. The main noun reads as something else (a
  house where a chapel was asked for), or something the prompt excluded
  is present (water at the mill).
- **3**: Recognisably in the neighbourhood. The main subject is right,
  but a named part is missing, token or does not read as itself (a bell
  tower no bigger than a chimney, moss as one patch), or the scale is
  that of a different kind of building.
- **4**: The thing asked for. Every noun the prompt names is present and
  reads as itself at a glance, nothing it excludes is there, and the
  scale is the one its words imply.
- **5**: The prompt could be written back from the renders. All of 4, and
  the prompt's own words shape the building and do not merely decorate
  it: the named parts are what the eye finds first, built the way that
  subject is built.

#### Would a builder claim it

Look at: the whole set once more, last, as one building. This line is scored
on its own. It is not an average of the other seven and may sit below all of
them or above; where it disagrees with them, it stands.

- **2**: A builder would start again. The faults are the first thing
  seen.
- **3**: Competent and unremarkable. Nothing to be embarrassed by, but
  small faults and inconsistencies add up (a face treated differently
  from its neighbour for no reason, a detail repeated mechanically, parts
  that almost line up), and there is no one thing the eye is drawn to.
- **4**: A builder would show it. The same hand is visible on every face,
  there is a focal moment, and the flaws take looking for.
- **5**: A builder would put their name on it. It has a character of its
  own carried through massing, palette and detail, every view repays a
  second look, and nothing would be fixed first.

### Worked examples

Two builds of one prompt, "a stone cottage with a mossy roof", rustic
medieval, with an interior. The scores and the quoted words are the owner's.
The readings that place each build on the anchors were drafted for the
owner and ratified by him on 2026-10-03.

**The P3 gate cottage** (2026-09-20, scored by the owner 2026-09-22).
19 wide, 19 high, 17 long, 1800 blocks, two storeys, lint clean. Its render
set has the four corner views, `top`, two cutaways and the section, and no
straight-on views.

- **Massing and silhouette, 4** ("probably a 4, maybe a 3.5"). A gabled
  body with a stone stack on the east gable standing over the ridge, a
  dormer on each slope and a timber porch: volumes that
  project and break the roofline, each with a reason. Not a 5: the north
  and south sides repeat each other, so two corners show the same
  building. The record is 4. The hedge was toward 3.5, which the half
  rule would make a 3; every clause of the 4 is shown, so the record
  stands, and the owner confirmed the 4 on 2026-10-03.
- **Depth and texture, 3** (scored as a range; "decent texture and
  depth"). Shutters, the porch, the stepped foot of the stack and a
  plinth course stand proud, and the wall is cobblestone with relatives.
  The stone-brick corners lie flush with the wall, and the gable ends are
  close to one plane. A range resolves down, so by the half rule this is
  a 3, which the owner confirmed on 2026-10-03.
- **Palette, 3** ("it's okay, but it definitely doesn't have enough
  blocks. It doesn't scream the exact proper kind of blocks"). The
  histogram is one grey family (cobblestone 218, mossy cobblestone 131,
  andesite 88, stone 77, stone bricks 77) and one mid-brown timber, and
  the roof is the wall's own stones cut as stairs and slabs. From any
  corner the roof and the wall merge. Plausible blocks, too few that read
  as distinct: the 3.
- **Roof, 4**. A gable at a cottage pitch with an overhang at the eaves,
  timber barge boards on both verges, a ridge course, and dormers and a
  stack seated in the slope. Not a 5: the slope is one even plane with
  moss in cube-shaped clumps, and the section shows sky at three cells
  under the upper slope.
- **Openings, 4**. Windows at a regular spacing on the long sides, each
  with shutters, and a door under a porch with a path to it.
- **Interior, 4**. A ground room of 77 cells with a hearth, a cauldron,
  barrels, a crafting table and six lights; a stair to a loft of 91 cells
  with a bed and ten lights, a rail around the stairwell. Every room is
  usable and readable. Not a 5: most of the loft floor is empty.
- **Fidelity to prompt, 4**. Stone, a cottage, moss on the roof, an
  interior: each present and read at a glance. Not a 5: the moss
  decorates the roof in clumps and does not shape it.
- **Would a builder claim it, 3** ("there are a lot of small issues and
  inconsistencies. It just doesn't feel like it has that spunk that a
  great build would have"). Six lines at or near 4 and this line at 3,
  which is what scoring it on its own means. The rubble steps at the foot
  of the stack, the cube moss and a front and back that mirror each
  other add up, and no one thing draws the eye.

**The P4 re-run, delivered build 7** (2026-09-23). The same prompt,
verbatim. 19 wide, 18 high, 15 long, 1465 blocks, two storeys, lint clean.
The owner has not scored it line by line; they were asked for at P5 step 9
and not given, so they stay owed, and this example gives it no numbers. His reaction, 2026-09-24:

> Yea I think this is definitely a little better. Still missing a lot of the
> kind of detail I would want to see in the final version but for the basic
> techniques and data we are using now, this is pretty good.

What can be seen to have moved against the P3 cottage, and where it has not:

- **Palette** moved most. A dark oak frame, ridge and barge boards now
  stand against the grey stone, a deepslate plinth darkens the foot, and
  pale andesite sills band the faces, so the parts read apart where the
  P3 cottage merged. The roof skin is still the wall's stones.
- **Depth and texture** moved. The plinth with its drip course, sills
  that stand proud and timber posts and lintels at each opening put
  relief on every face, where the P3 cottage's corners lay flush.
- **Roof**. The dark ridge cap and verges draw the roof's outline. The
  moss sits in square patches at the eaves, and the section shows sky
  at two cells under the slopes.
- **Massing and silhouette**. A stack on the west gable and dormers break
  the roofline as before. A tall timber porch on the south and its twin
  on the north make the front and the back the same building, seen in
  `iso_000`, `iso_180` and `top`.
- **Openings**. Every window is framed and shuttered. On the long sides a
  ground window, a loft window and a dormer stack three high in each bay.
- **Interior**. Smaller and barer than the P3 cottage: rooms of 66 and 65
  cells with two lights each against six and ten, and a loft whose east
  half is empty in the level 2 plan.

"A little better" is the owner's placing of it against the P3 cottage, and
"still missing a lot of the kind of detail" is his placing of it against a
finished build. Which lines carry that movement in numbers is his to say.

## Pairwise comparison

For phase-to-phase gates, builds from the two phases on the same prompt
are shown side by side, blind, and the judge picks one. A phase passes a
"beats" gate when it wins a clear majority of prompts.

## The batch runner

`benchmarks/run.py` runs the set on one arm (a named configuration under
`benchmarks/arms/`: the ref, the protocol, the harness, the model and the
session prompt) through headless `claude -p`, one sealed directory per
prompt, with no limit on turns; one timeout bounds every session. Each session
is sealed to the sealed directory's project settings, with no MCP servers and
no auto-memory, in a sealed root outside the home directory, and `--probe`
proves the seal live for an arm. The runner never calls a model directly. It
measures wall clock and counts builds rather than trusting the harness's turn
count, and writes manifest schema 2 (the arm by name and hash, the seal, the
commit and the wheel) into `benchmarks/results/<date>-<label>/`, with schema 1
sets still readable, so any two sets can be compared. `benchmarks/README.md`
says how to run it; P5 D4 and D5 (`docs/decisions/2026-09-26-p5-evaluation.md`)
say why.

`run.py judge` is the model judge of P5 D9. It scores every delivered build of
a stored set against the anchors above, from `## The rubric` up to the worked
examples, in a fresh `claude -p` session under the same seal with no tool but
its structured answer, and records eight whole-number scores with a reason
each, the judge's model, the anchors' hash and the cost beside the set. Its
pairwise mode judges two sets' builds of each prompt in both orders and
records a split as a tie, and its repeat mode re-scores a subset for the
test-retest number. `benchmarks/README.md`, "The judge", says how.

`benchmarks/compare.py` writes the comparison report of P5 D8 from any stored
sets: lint per check per set, the judge's rubric per line with the owner's
scores beside it, how far the judge agrees with the owner, the pairwise tally,
and the noise floor beside every difference. It reads only files the results
tree commits, so the report regenerates byte for byte from a clone. The same
command writes the owner's two pages, a scoring page and a blind pairwise
page, and serves them for one sitting; the owner's answers land as files in
the results tree, beside the judge's. `benchmarks/README.md`, "Comparing sets"
and "The owner's pages", says how.

## What each gate means in these terms

| Gate | Instrument |
| --- | --- |
| P3 hand-written cottage | Rubric, all criteria at four or above |
| P4 agent cottage in both harnesses | Lint clean, rubric at three or above, benchmark run recorded |
| P6 data beats P4 | Pairwise majority plus lint not worse |
| Studio, Live mode | Functional gates, no rubric |
| City | Each structure passes the P6 bar, plus settlement coherence judged by the GDMC criteria |

## External references

MineCEraft (August 2026) offers 723 verifiable construction instructions;
a subset that fits cottage scale is a candidate second benchmark once P5
exists. mc-bench's pairwise arena is the reference for the comparison
format.
