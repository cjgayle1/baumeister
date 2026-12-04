# Rendering

How a picture of a build gets made, end to end. Read `03-architecture.md`
first; this is the one component it describes in a paragraph and that needs
a page.

## Two halves, two questions

**Textured views** come out of Node. A small package around deepslate
(ADR-014) loads the vanilla blockstates, models and textures out of the
asset cache and draws real blocks with correct geometry. This is what the
agent looks at to judge whether a build reads as a building. The cache holds
five trees for it: `blockstates`, `models/block`, `textures/block`,
`textures/colormap` and `textures/entity`.

**Flat projections** come out of Python. `views/diagram.py` draws one flat
colour per material from a fixed palette, and `views/projection.py` draws
the same thing as ASCII. They need no assets and no Node, they are
unambiguous, and they answer the questions a photograph is bad at: is this
wall one block thick, is that floor continuous, what is at y 3.

The two never merge. A textured picture is lossy about geometry and exact
about material; a flat one is the reverse, and the ASCII plan is exact about
orientation too, because its letters key on which way a block points. `build`
renders the textured half; `query` is the text channel.

`baumeister query plan` prints exactly what `views/projection.py` draws: a
coordinate ruler carrying the real build-space coordinate of every column,
the character grid, and a legend with a count per shown state. A shown state
is the block name plus the properties that say which way it points (`facing`,
`axis`, `face`, and `half` or `type` when the value is the top-or-bottom
kind), written the way `query block` writes it, so a legend row can be pasted
back into a blueprint. One letter per shown state is what makes a stair facing
the wrong way findable in words: it is a different letter in a nameable cell
rather than the same letter as the stairs beside it. The legend's header line
names the properties the letters distinguish, and a drawing whose blocks carry
none of them keeps the bare `legend` line and reads exactly as it always has.
Past 62 shown states, the size of the alphabet the cells are drawn from, the
whole drawing collapses back to one letter per material and the header says so
with both numbers.

`--level N` asks for the Nth detected storey counting 1 from the lowest, and
`--view plan_yNN` asks for a raw course by the same name the renderer's flat
plan is filed under, so the drawing in the terminal and the PNG on disk are
one drawing of one course and not two. The flat PNG stays coloured one per
material: colour carries no legend beside it, and two facings of one block
would be two similar colours nobody can name.

Every plan also says what is under it. A plan draws the course where the
walls, the doors and the furniture are, and the floor a person stands on is
the course below that one, so before this a hole in a storey's floor was in no
text the engine wrote. Now a cell the plan draws with nothing under it is `*`
instead of `.`, at its own place on the coordinate ruler, and one legend line
names the course below and counts what is open there. It reads
`floor at y 04: 2 cells open`, or `floor at y 04: none open` when the floor is
whole, or `floor: nothing below this course, which is the build's lowest` when
the plan is the bottom of the build. One of those three is on every plan and
none of them is on an elevation, because a reader has to be able to tell a
floor that was checked and found whole from one that was never looked at.

Open means three things at once: the cell is empty on the plan's own course,
the cell below it is empty, and that lower cell cannot be reached from the
edge of the drawing through the empty cells of its own course, four-connected.
The third clause is what keeps the sky outside a roof overhang and the ground
beyond a porch from reading as holes in a floor. A placed cell always keeps
its letter, because a block with nothing under it is not a cell anyone falls
through; that is what the elevations, the sections and the cutaways show. On
stderr, beside the line naming which level was drawn, `query plan` prints
`floor course plan_yNN`, which is the `--view` argument that draws the floor
course itself.

The mark is presentation and not lint (D5). It says which cells have nothing
under them and judges none of them, so a stairwell is an opening and reads
exactly like a hole: both are cells you would fall through. A reader tells the
two apart from the picture, where a stairwell is railed on the plan course and
has a stair under it on the level below and a hole is bare. `baumeister lint`
is where a machine decides that a floor gap is a fault, and that is P3.

`query stats` is a superset of what `views.json` records at iteration level
rather than its twin. Its `dimensions`, `blocks`, `levels`, `materials` and
`top 10` sections print the sidecar's own numbers, counted by block name with
the properties dropped (D12), with one addition: each `level N` row ends with
how many cells of that level's floor are open, counted by the same rule that
marks a plan, so the number on the row is the number of marks in that level's
plan by construction. The row is the flag and the plan is the locator. Under
each `level` row the table prints one `room` row per derived room with its
cell count, ceiling, doors and lights, and the `levels` heading says where
the storeys came from; the `signal` row appears only when the fallback
heuristic answered. It
then ends with `oriented`, the one section `views.json` does not carry: for
every block name that points more than one
way, one row per shown state with its cell count, the majority first and the
odd one out last. A build where every directional block points one way prints
the heading with zeroes and no rows, so the channel is visible even when it
has nothing to say. The section exists because the material histogram cannot
express a wrongly facing block at all, and because a plan is one course, so a
flight of stairs that climbs puts its odd step on no course a level plan
draws.

`query block x y z` reads one cell and prints its complete state, every
property and not only the shown ones. All three read `final.schem` and start
no process (D16).

## The seam

`src/baumeister/render/` is the only package in the engine that starts a
subprocess. Everything it needs to know about a build has already been
worked out by `src/baumeister/views/`, which parses names, clips grids and
does the arithmetic, and which never imports the renderer. So `query` can
ask what `cut_y04` means without paying for Node (D11).

Python and Node meet at one JSON file and nowhere else:

```
build_run
  └─ render_iteration(grid, iter_01/renders/)
       ├─ default_views(grid)          which pictures a first look is
       ├─ write_job(...)               iter_01/renders/job.json
       ├─ run_job(job.json)            one npm process, one atlas, N draws
       └─ write_views_json(...)        iter_01/views.json
```

`job.json` carries the assets root, the drop, the output directory, one
image budget for the whole job, and one entry per view: a camera as two
angles, the whole build's size, and the view's already-clipped grid as a
palette plus `[x, y, z, index]` rows. The contract is
`src/baumeister/render/job.py` in Python and `renderer/src/job.ts` in
TypeScript, name for name. A change to one is a change to the other, and
the schema number is checked at both ends.

The job file is left beside the pictures on purpose. It is the exact input
that produced them, so `npm run render -- <that file>` draws them again by
hand. It is the only artifact in a run that `views.json` does not list.

One process draws the whole view list, because the texture atlas is built
once and amortised over it. Seven views of one build cost one atlas and
seven draws, not seven of each. The result's `atlas.builds` says so out
loud.

## View names

A view name is lowercase, exact, and written in build space, which means
zero at the build's own minimum corner rather than wherever it happens to
sit in the world. The grammar (D8):

| Name | What it is |
|---|---|
| `iso_NNN` | Isometric, azimuth NNN degrees, elevation 30 |
| `top` | Straight down |
| `cut_yNN` | Dollhouse cutaway: everything at or above y NN removed, seen from `iso_045` |
| `sec_<axis>NN_<side>` | Section: the named half removed, the cut face seen straight on |
| `plan_yNN` | Flat floor plan read at y NN (Python draws it) |
| `elev_<side>` | Flat elevation from one side (Python draws it) |

Azimuth 0 is the camera due south looking north, and azimuth increases
toward the east. That is measured against the renderer, not chosen here:
`renderer/fixtures/compass.job.json` pins it in the language that draws it.

Zero padding is a minimum, not a width, so `cut_y04` and `cut_y100` are
both legal and `cut_y4` is not. Two spellings of one view would put two
files in one directory for one picture, so `parse_view` refuses any name
that does not spell back as itself.

## The default set

`build` renders a fixed set without being asked (D3, D8): the four
isometric views, `top`, one dollhouse cutaway per detected storey, and one
section through the middle of the longer horizontal axis.
`views/defaults.py` derives it, and it is a pure function of the grid.

A storey is found by a heuristic, not by a room model: a y where the count
of placed cells with two air cells above them and something placed higher
in the same column is a local maximum above a threshold. The cutaway for a
storey is taken at its ceiling, which is where the roof comes off. P3's
rooms replace the heuristic.

`fixtures/hut.py` at seed 1 is nine by five by ten, 222 blocks, one storey,
and its default set is:

```
iso_045  iso_135  iso_225  iso_315  top  cut_y04  sec_z05_s
```

`fixtures/gate_p1.py` is flat, detects no storey, and gets the same list
without the cutaway. Any other view is asked for by name through
`baumeister render`.

## What `build` writes

```
runs/<timestamp>-<slug>/
  manifest.json       prompt, style, seed, api version, DataVersion,
                      harness, parent run, iteration list
  prompt.txt
  events.jsonl
  final.schem
  iter_01/
    blueprint.py      the source that produced this iteration, byte for byte
    renders/
      iso_045.png ... sec_z05_s.png
      job.json        the exact input that drew them
    views.json        what each picture is, and what the build is made of
```

`final.schem` stays at the run root: it is the build, not one look at it.
The manifest's iteration list gets one row, `{"index": 1, "directory":
"iter_01"}`. Appending a second iteration waits for P4; the layout is fixed
now so no run written from here on has to be migrated (D10).

## `views.json`

One file per iteration, schema 1 (D12). Iteration level, once: `drop`,
`renderer` and `deepslate` versions, `dimensions`, `blocks`, the full
`materials` histogram, `top_materials`, the `levels` report, `unrendered`,
`untextured`, and `render`. Per view, keyed by name: `file` (relative to
the sidecar, so a run directory survives being moved), `camera`, `clip`,
`pixels`, `bytes`, `ms` and `cells`, which is how many blocks that view's
clipped grid holds.

`unrendered` and `untextured` are the two ways a block can be wrong in a
picture, and they are separate keys because they are separate repairs. Each
is one row a block name, counted in the build's own grid; an `untextured`
row also carries the sprite ids that missed the atlas. See
`## What cannot be drawn` below.

```json
"untextured": [
  {
    "name": "minecraft:red_bed",
    "count": 1,
    "textures": ["minecraft:entity/bed/red"]
  }
]
```

`render` reports the atlas apart from the views, because a slow job is
either a slow atlas or slow drawing and those are different problems:

```json
"render": {
  "atlas_ms": 7,
  "views_ms": 462,
  "total_ms": 469,
  "wall_ms": 811,
  "retries": [],
  "drawn": ["iso_045", "iso_135", "iso_225", "iso_315", "top", "cut_y04", "sec_z05_s"]
}
```

`atlas_ms`, `views_ms` and `total_ms` are Node measuring itself. `wall_ms`
is what the render cost the engine, process start and any retry included,
which is the number D15's ten-second target is read against. `retries`
names every view that had to be drawn twice.

The whole block is the record of **one renderer call**, never of an
iteration's history (D18). `drawn` names the views that call drew, which is
what makes "these numbers are the last call's" checkable from the file: the
`views` map below can hold records from several calls and nothing else says
which of them the timings belong to. So `views_ms <= total_ms <= wall_ms`
describes the durations exactly, and as written numbers it holds while the
atlas and the gaps between views keep more than half a millisecond of slack
per view drawn, which every real render does; only a call redrawing very many
small views can round a millisecond or two past it. `atlas_ms + views_ms <=
total_ms` is true of the durations and only nearly true of the numbers: each
field rounds its own duration on its own, which costs up to half a millisecond
a term however long the render ran, so the sum can come out one millisecond
over. Nothing is refused over that; a finished build is not thrown away for a
rounding artefact.

## Re-rendering

`build` draws a fixed set and then the run is frozen. When the picture you
want is `iso_090`, or a cutaway one course lower, `baumeister render` draws
exactly the views you name into the latest iteration of a run that already
exists (D3):

```
baumeister render runs/20260918-225551-hut --views iso_090,cut_y02
```

The run argument is optional and defaults to the newest run under `runs/`,
the same default `query` uses. Nothing is rebuilt: the build is read back
out of `final.schem` through the Sponge v3 reader, which is the same
finalized truth `query` reads (D16). The command prints the run path and
then each picture it drew, and a retry warning goes to stderr, as `build`
does.

The pictures land in the latest iteration's `renders/` and each one is
folded into that iteration's `views.json`. No iteration is created: a run
whose manifest lists none, or whose latest iteration nobody has rendered
into, is refused rather than given a thin new sidecar. Appending an
iteration is `build --into <run>` and waits for P4 (D10).

The merge is the whole of it. One view's record is replaced and every other
record is left exactly as it was, field by field:

| Field | After a re-render |
|---|---|
| `dimensions`, `blocks`, `materials`, `top_materials`, `levels` | the build's own, unchanged. This call drew pictures, it did not rebuild |
| `drop`, `renderer`, `deepslate` | this call's. They say what drew the newest pictures in the directory |
| `views` | the same records, with the named ones replaced in place and any new name appended in the order it was asked for |
| `unrendered`, `untextured` | recomputed by one rule: what this call named, plus what a view that was not redrawn still shows. A surviving name keeps the row the file recorded, sprite ids included |
| every field of `render` | this call's, including `views_ms` and the `drawn` list. They are facts about one process, and summing them across calls would invent a measurement |

So the `render` block after a partial redraw describes the last call rather
than the whole directory, and `drawn` says which views that was.
`views.json` is the record of what is on disk beside it; it is not a render
log.

`views_ms` used to be the exception, summed across every view in the file
while the other three numbers were replaced. After a two-view redraw of the
seven-view hut that left `atlas_ms 8, views_ms 613, total_ms 213,
wall_ms 564`: a part larger than its whole, and four fields that could not
all be true of the same thing. A sum across calls is not a measurement of
anything, so it went. The cumulative alternative, making every field
describe the iteration, was rejected rather than adopted: a view redrawn
twice would contribute one `ms` to a cumulative `views_ms` while `total_ms`
had accumulated both calls, so cumulative is not even self-consistent, and
D15 wants the cost of a render and not the lifetime cost of a directory.

One guard before anything is drawn: an iteration whose `views.json` was
written against a different drop is refused. `views.json` carries a single
`drop` for every picture beside it, and there is one pinned drop at a time
(ADR-015).

`renders/job.json` is overwritten, and that is the accepted cost. Node is
handed one job per process (D11) and the job file is written into the output
directory, so after a redraw the file beside the pictures is the job that
drew the named views rather than the whole set. `views.json` still lists the
whole directory, and the whole set is reproducible by passing the names in
it back in.

Flat names have no home in a run yet. `build` writes no `elev_<side>` and no
`plan_yNN` into an iteration, a `views.json` record has a camera and a clip
and a flat drawing has neither, and D12 has not ruled on giving one a
record. So `render` refuses a flat name and names the textured ones instead.
`query plan` is the text channel for a course in the meantime.

## What cannot be drawn

Two states, two lists, and a block is never on both (D17).

A block with no blockstate file, no model variants, or a resolved model
chain with no elements is drawn as a solid `#FF00FF` cube and named in
`unrendered`, by block name and never by full state (D9). Loud on purpose:
a chest has a blockstate and a model and would otherwise draw nothing at
all, silently. `unrendered` counts each name once per build rather than
once per picture, because a chest is one chest however many views it
appears in.

A block whose model does carry elements draws, so it never reaches
`unrendered`, and it can still be wrong. When a sprite one of its meshes
asks for is not in the atlas, deepslate answers with slot 0, which holds
the magenta and black missing-texture checker. The block comes out with
correct geometry wearing the wrong skin. Those are named in `untextured`,
with the sprite ids that failed, so a reader of the sidecar alone learns
what a human sees at a glance.

At drop 26.2 `untextured` is empty, and how it got there is worth stating.
deepslate merges a built-in block-entity mesh on top of every block's own
mesh, and those meshes reach for `minecraft:entity/...` sprites. Sixteen
names on the coverage sheet came back wearing the checker for that reason:
three beds, twelve standing, wall and hanging sign names, and the bell.
P3 step 9 fixed them two different ways. The asset cache now extracts a
fifth tree, `textures/entity`, which is where the bell's body sprite lives,
so the bell draws whole. The other fifteen were asking for
`entity/bed/<colour>` and `entity/signs/<wood>` sheets that **this drop does
not ship at all**: they are paths from an older game drop that deepslate
still names in code. A sprite under `entity/` that a drawable block's mesh
asks for and the pinned drop does not ship is drawn as a fully transparent
tile. The shader discards a fragment under 0.01 alpha before any depth
write, so that mesh draws nothing and hides nothing, and the bed's and the
sign's own block models, which the drop does ship and the atlas already
held, are what the picture shows.

The rule is keyed on the sprite and not on a list of block names, so it
needs no maintenance when deepslate or the drop moves. It is deliberately
narrow: a missing `block/...` sprite still shows the checker, because a
block texture the drop ships and the cache failed to place is a broken
cache and has to be loud. The blanked ids are returned from the resource
loader and asserted in the renderer's own tests, so the list cannot grow in
silence.

Fourteen names remain on `unrendered` at this drop: twelve banners and wall
banners, the chest and the decorated pot. They are annotated in
`src/baumeister/data/palettes/tiers.toml` under `[render] unrendered`, which
`PaletteTiers.unrendered` and `PaletteTiers.draws(name)` read out, so the
generated building reference can tell an author a block will not appear
before they spend a turn on it. The annotation is a hand-written claim and
the render lane is its proof: `tests/test_coverage_sheet.py` compares it
against what the renderer reports, so the data and the picture cannot drift
apart. No stand-in model is written for any of them (D14).

The two lists are kept apart because the repairs are different: one block
drew nothing and needs a model, the other drew the right shape and needs
its textures.

Detection is a discovery probe that runs **before** the one atlas build, not
a wrap around the draw path. Each distinct state's meshes are built once
against a stub atlas, through the same two deepslate entry points the chunk
builder uses, recording every sprite id asked for, per block. A mesh's
geometry and the ids it asks for do not depend on the atlas; only the UV
numbers do. So one probe decides what the atlas has to hold, the atlas is
then built once with the model-declared sprites, the asked-for sprites the
drop ships, and the blank tile, and `untextured` is derived from the same
probe rather than measured again. Wrapping the draw path would see the same
misses and could not say which block asked, because the mesh builder has no
block in hand by then. It costs about 25 ms on the 243 states of the
coverage sheet, against 938 ms of drawing.

Renders sit on a flat opaque `#dde4ea`, one exact colour no vanilla texture
produces, so "not blank" stays a sharp test and one picture reads the same
on a light and a dark viewer. One fixed light direction, so two builds
compare view for view.

## When the renderer falls over

A renderer failure fails the build and removes the whole run directory,
schematic included, exactly as a failed delivery does (D15). A build that
cannot be looked at is not a build, and half a run on disk is worse than
none.

One guard, and it is measured rather than assumed. The render lane flakes
at roughly one run in thirty: twice in about seventy lane runs the
deepslate renderer constructor threw inside Node, and it did not reproduce
in fifty controlled repeats. Throwing away a finished build and its
schematic over a transient is the worse trade, so a failure that looks like
a crash earns one redraw:

- kind `view` or `renderer`: the renderer threw while drawing. Drawn again
  once. The redraw is said on stderr and recorded in `views.json` under
  `render.retries`, so a flake that becomes a pattern is discoverable in
  the artifact rather than absorbed in silence.
- kind `job` or `assets`: the job file or the install is wrong. Never
  retried, because the second attempt fails identically and more slowly.
- A second failure of any kind fails the build.

The retry redraws the whole set rather than the one view, because Node's
result is all-or-nothing: a throw takes the job with it and no result
arrives even for the pictures already written. One redraw of seven views
costs about half a second of drawing on top of the process start.

## What it needs installed

- **Node**, the major in `renderer/.nvmrc`, currently 22 LTS. `engines` in
  `renderer/package.json` and `.npmrc`'s `engine-strict` make a wrong major
  fail the install rather than fail mysteriously later.
- **`npm ci` in `renderer/`.** There is no build step: Node runs the
  TypeScript sources directly, so the file CI runs is the file in the
  repository.
- **`xvfb` on Linux.** headless-gl makes its context against an X display,
  and without one it returns null. Both npm scripts wrap themselves in
  `xvfb-run -a`, so platform knowledge stays in the Node package and Python
  never learns what an X display is. The `gl` prebuilt binary bundles ANGLE
  statically, so no Mesa is needed.
- **The asset cache**, filled with `uv run baumeister assets fetch`. Vanilla
  assets are never committed (ADR-013).

Python finds the package by `BAUMEISTER_RENDERER`, then by `renderer/`
beside the installed package, which is the same shape `BAUMEISTER_CACHE_DIR`
uses for the cache. P2 runs from a checkout; end-user installation is a P4
question.

There is no pre-flight check for either. The renderer's own refusal already
names the fix, and a second copy of that knowledge in Python would drift
from it. The cost of learning late is one deleted run directory and about a
second.

A renderer that outlives `TIMEOUT_SECONDS` is started in its own process
group, and the whole group is killed: TERM first, because `xvfb-run` drops
its display lock on the way out, then KILL after a short grace. Killing
only the process Python started left an orphaned X server and renderer
behind on every timeout.

## The lanes

`uv run pytest -m render` is the render lane: it needs Node,
`renderer/node_modules` and the asset cache, and it runs the real renderer.
It skips with a message naming what is missing, and fails instead of
skipping under `BAUMEISTER_REQUIRE_RENDERER`, so CI can never silently pass
by skipping it.

Everything above the subprocess is proved in the fast lane instead, through
`tests/fake_renderer.py`, a Python script that stands where `npm run render`
stands: it reads a job file, writes stub PNGs and prints a result in the
same contract. So the default set, the job writer, the retry rule, the
sidecar, the iteration layout, the manifest row and the cleanup are all
under test on a machine with neither Node nor the cache, and only what
needs real pixels lives in the lane.

No golden PNGs (D13). The lane asserts what a picture of that build has to
be true of: it exists, it is inside the pixel and byte budget, it is not
blank, its dominant colours are the colours of the material, and the same
job drawn twice on one machine gives the same bytes. Two machines are not
expected to agree.

`npm run check` and `npm test` inside `renderer/` are the Node package's own
checks. `renderer/README.md` documents the package from the inside: the job
schema, the sizing rule, the placeholder, and what is deliberately not in
it.

## Measured

On the owner's machine, `fixtures/hut.py` at seed 1, the seven names of the
default set in one process:

| | |
|---|---|
| Atlas build | 7 ms |
| Drawing, all seven views | 462 ms |
| Node total | 469 ms |
| Wall clock of the render, `views.json`'s `render.wall_ms` | 811 ms |
| Largest image | 693 px, 248 KB |
| `unrendered` | empty |

D15 asks for the default set of a thirty-block-a-side build inside ten
seconds. It is not close to at risk, and the reason is D11: the atlas is
built once per process. The step 2 spike reported 2790 ms for a single
view, and nearly all of that was cold start.
