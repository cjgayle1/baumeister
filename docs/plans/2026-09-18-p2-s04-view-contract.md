---
type: plan
title: The view contract
date: 2026-09-18
status: approved
work-order: docs/work/p2.md, step 4
phase: P2
upstream:
  - docs/work/p2.md, step 4
  - docs/decisions/2026-09-18-p2-renderer.md (D7, D8, D9, D11, D12, D13, D14, D15)
  - docs/work/p2.md Ledger, 2026-09-18 (background and light, image sizing, atlas time, the
    determinism scope, the owed ci.yml line)
  - docs/plans/2026-09-18-p2-s02-renderer-spike.md (the Node package this widens)
  - docs/plans/2026-09-18-p2-s03-slicing.md (the clipping, levels and build space this reuses)
  - docs/08-decisions.md (ADR-013, ADR-014, ADR-020)
tags: [plan, renderer, views, job-file, views-json, ci]
---

# Plan: The view contract

Baumeister can already cut a build open in Python and draw one textured picture out of Node,
but the two halves have never spoken. This step makes them a contract. Python learns the
names in D8's grammar (`iso_045`, `top`, `cut_y04`, `sec_z05_s`, `elev_n`, `plan_y01`), turns
any list of them into one job file with a clipped grid per view, runs the renderer once, reads
what came back, and writes `views.json` beside the pictures. Node learns the rest of the
camera set, builds its texture atlas once for the whole job instead of once per picture, draws
a loud magenta cube for anything it cannot model and names it in the result, and sizes every
image to the agent's budget. What lands is the seam everything after it plugs into: step 5
calls it to render the default set into a run, step 6 re-renders a named view, and the coverage
sheet in step 8 is just another job.

**Sources**:

- `docs/decisions/2026-09-18-p2-renderer.md`: binding. D7 (orthographic everywhere, iso at 30
  degrees), D8 (the grammar and the default set), D9 (the magenta placeholder and the
  `unrendered` list), D11 (Python writes a job file with clipped grids; Node knows nothing
  about levels or sections), D12 (the `views.json` schema), D13 (the `render` marker, property
  and determinism tests, no goldens), D14 (the render lane runs in `ci.yml`), D15 (render time
  is a target, not a test).
- **The operator's launch note**, which amends the decisions doc where they differ and is
  recorded under Deviations where it does: the Python half is the parser, the job writer, the
  result reader and the `views.json` writer; the Node half is the orthographic subclass, the
  fixed camera set, clipped grid handling and the magenta placeholder; clipping is not
  reimplemented and does not move into Node; the `gl` import stays inside `renderer/src/context.ts`;
  the result JSON reports atlas time separately from per-view time; "the same PNG" across
  machines is not a goal; the owed `ci.yml` artifact line is paid here; and steps 5, 6 and 7
  are out of scope.
- `docs/work/p2.md` Ledger: the flat opaque background `#dde4ea`, one fixed light direction,
  image sizing (longest side under 2000 px, floor of eight pixels per block, inside the 500 KB
  budget of `docs/10-harness.md`), the Node pin and `pngjs`, and the ruling that D13's
  determinism test is two renders on one machine.
- `docs/plans/2026-09-18-p2-s03-slicing.md`: the code this step stands on, and its Flags for
  step 4 (the parser routes by prefix; a `sec_x07_s` whose letters disagree is refused).
- `docs/glossary.md`: **View**, **Default set**, **Dollhouse cutaway**, **Section**,
  **Render lane**, **Unrendered**. This plan uses those nouns and adds one, **job file**.

## Current state

Both halves exist and neither has met the other. Everything below was read or measured on this
checkout today.

### Python

- `src/baumeister/views/` is the step 3 package. `clip_below(grid, y)` and
  `clip_half(grid, side, coordinate)` take world coordinates and return a grid
  (`views/clip.py:26`, `views/clip.py:35`); `BuildSpace` converts between world and build
  coordinates and `label` formats a coordinate the way a name spells it (`views/space.py:50`,
  `views/space.py:88`); `detect_levels` and `default_section` derive the storeys and the one
  section from the grid (`views/levels.py:66`, `views/levels.py:96`); `plan`, `elevation`,
  `Projection.as_text` and `diagram_png` draw the flat views
  (`views/projection.py:109`, `views/projection.py:132`, `views/diagram.py:104`).
- The package docstring states its invariant: it "knows no camera, starts no Node process and
  reads no asset" (`views/__init__.py:1`). Nothing outside reaches past `__init__.py`.
- `views/diagram.py:92` already owns a sizing rule for the diagrammatic path:
  `scale_for(longest)` targets 1600 pixels on the longest side, clamped to 8..32, then clamped
  down so no side passes 2000.
- **There is no view-name parser anywhere.** `cut_y04` is a string nothing reads.
- `src/baumeister/assets/cache.py:141` is `cache_root`, and `default_cache()` is the value that
  knows where the extracted assets are; `AssetCache.root` is
  `~/.cache/baumeister/26.2`, and the renderer wants `<root>/assets/minecraft`.
- `src/baumeister/pipeline.py:28` is `build_run`: load, build, finalize, write run, deliver. No
  render stage. `src/baumeister/run.py:66` is `Iteration`, still an empty list in every
  manifest.
- `pyproject.toml` registers two markers, `paste` and `assets`. `ci.yml`'s fast lane selects
  `-m "not paste and not assets"`.

### Node

- `renderer/src/job.ts` is the wire contract as the spike left it: `Job` (schema 1,
  `assets_root`, `drop`, `out_dir`, `views`), `JobView` (`name`, `camera {kind: 'iso',
  azimuth, elevation}`, `size`, `palette`, `blocks`), `ViewResult` (`name`, `file`, `pixels`,
  `bytes`, `ms`, `unrendered`) and `JobResult`.
- `renderer/src/view.ts:14` is `OrthographicStructureRenderer`, the D7 subclass overriding
  `getPerspective()`, plus `isometricView` and `frameFor`, which fit a square orthographic
  frame around the rotated bounding box of the structure. **The camera code is already
  general in azimuth and elevation**; what is missing is the naming of the other two kinds.
- `renderer/src/headless.ts:25` hardcodes `const PIXELS = 512` for every view, and
  `headless.ts:47` calls `loadResources` **inside the per-view loop**, so the atlas is rebuilt
  once per picture. This is the thing the ledger's spike-time note is about.
- `renderer/src/resources.ts:56` is `loadResources`. A state whose blockstate file is missing,
  or whose definition yields no model variants, is pushed onto `unrendered` and then **draws
  nothing at all**: there is no placeholder cube anywhere in the package.
- `renderer/src/context.ts` is the only file that imports `gl`, and a test asserts it
  (`renderer/test/render.test.ts`, last case).
- `renderer/fixtures/hut_iso_045.job.json` is the one committed job: schema 1, one view.

### Measured today, on this box

These numbers are why this plan has the shape it has. `gl` 8.1.6 under `xvfb-run -a`, Node
22.23.2, drop 26.2 assets in the cache.

**The camera's compass, settled by experiment.** A 7x1x7 slab with gold along its east edge,
lapis along its south edge and redstone along its north edge, rendered at four cameras:

| camera | what the picture shows |
|---|---|
| azimuth 0, elevation 90 (`top`) | gold on the right, redstone at the top, lapis at the bottom |
| azimuth 0, elevation 0 | the lapis edge face on |
| azimuth 90, elevation 0 | the gold edge face on |
| azimuth 45, elevation 30 | lapis on the left, redstone on the right |

So **azimuth 0 puts the camera due south looking north, and azimuth increases toward the
east**: 0 south, 90 east, 180 north, 270 west. `top` therefore reads north up and east right,
which is the same orientation `plan()` draws in (`views/projection.py:109`), and `iso_045` is
the camera at the **south-east** corner. This matches the matrices in `view.ts` and is now
pinned by a test in this plan rather than by a reading.

**Image bytes against the 500 KB budget.** `fixtures/hut.py` at seed 1, `iso_045`, the same job
rendered at five sizes:

| side | bytes | fraction of the 500 KB budget |
|---|---|---|
| 384 | 131,165 | 26% |
| 512 | 163,788 | 32% |
| 768 | 253,164 | 49% |
| 896 | 300,136 | 59% |
| 1024 | 347,681 | 68% |

PNG bytes grow well under linearly in pixels, and 1024 on the longest side leaves a third of
the budget spare on this fixture. That is the measurement the sizing rule below is built on.

**Render time.** Seven textured views of the hut (four iso, `top`, `cut_y04`, `sec_z05_s`),
written as one job by hand and rendered in one process: **0.70 s wall**, per view 148, 50, 47,
45, 40, 38, 33 ms, with the atlas rebuilt per view as the code stands. The ledger's watch item,
2790 ms for one view, was a cold first run; warm, the whole default set of a small build is
already a fifth of D15's ten-second target. The atlas-once change in this plan is still made,
because it is what D11 asks for and because the number that matters is a thirty-block build at
step 5, but it is an optimisation with headroom rather than a rescue.

**The magenta placeholder is reachable through the `Resources` seam, and `air` is the trap.**
A prototype (written, run, reverted) that routes any state whose resolved model chain carries
no `elements` to a synthesized full-cube model over a solid `#FF00FF` atlas tile produced:
`minecraft:chest` and `minecraft:not_a_block` both listed as unrendered and both drawn as
magenta cubes; 2,352 pixels of exactly `#FF00FF` on the up faces and shaded `#E600E6` and
`#CC00CC` on the side faces, because deepslate applies fixed per-face shading. It also listed
**`minecraft:air`**, whose blockstate resolves to a model with no elements: air must be excluded
by name or every empty palette slot becomes a magenta cube.

**The owed `ci.yml` line is already satisfied on `main`.** The ledger says the render job
uploads its PNG with an absolute path so `gh run download` refuses it. The landed file says
`path: renderer/out/iso_045.png`, and the artifact from the step 2 run (id 10565539805) holds
one entry named `iso_045.png`, with no leading slash and no traversal. Nothing is broken. What
step 4 owes is to keep it that way for the second artifact it adds and to delete the owed line.

## End state

- `baumeister.views.parse_view(name)` turns every name in D8's table into a value, refuses
  anything else with a message a person can act on, and round trips: `view_name(parse_view(n)) == n`.
- `baumeister.render.render_views(grid, names, out_dir)` writes a job file, runs the renderer
  once, and returns the typed result: per view a file, a camera, a clip, a pixel size, a byte
  count and a millisecond count, plus the atlas time and the list of blocks that drew as
  placeholders. It is the only way anything in Python starts Node.
- `baumeister.render.write_views_json(...)` writes D12's `views.json`, schema 1: dimensions,
  block count, material histogram, top ten materials, the level detection result, `unrendered`
  with a name and a count, renderer and deepslate versions, drop, atlas and total render time,
  and one entry per view.
- Every one of the twelve names in D8's table produces a file from `fixtures/hut.py`: the seven
  textured ones (`iso_045`, `iso_135`, `iso_225`, `iso_315`, `top`, `cut_y04`, `sec_z05_s`)
  through Node, the four flat ones (`elev_n`, `elev_e`, `elev_s`, `elev_w`) and `plan_y01`
  through `diagram_png`.
- The renderer builds its atlas **once per process** and says so: the result carries
  `atlas: {ms, sprites, builds}` and a seven-view job reports `builds: 1`.
- Any block deepslate cannot draw is a solid `#FF00FF` cube in the picture and a line in
  `unrendered`. `minecraft:air` is never one of them.
- Every textured image is at most 1024 pixels on its longest side and under 500 KB, guaranteed
  rather than hoped: the job carries the budget, and a picture that misses it is halved and
  re-encoded until it fits, which the result reports.
- `uv run pytest -m render` is a new lane: it needs Node, the renderer's `node_modules` and the
  asset cache, it skips with an actionable message when they are missing, and it fails instead
  of skipping when `BAUMEISTER_REQUIRE_RENDERER` is set.
- `ci.yml`'s render job runs `npm run check`, `npm test`, `uv run pytest -m render` and uploads
  the seven-view PNG set as an artifact with a relative path. The fast lane selector becomes
  `-m "not paste and not assets and not render"`.
- `scripts/render_views.py <blueprint> <out dir>` renders any blueprint's textured view set, so
  the owner can look at all seven pictures before `build` learns to (step 5).

## Not doing

- **Wiring the renderer into `build`.** The iteration directory, the manifest row, the default
  set, the failure-removes-the-run rule and the printed paths are step 5. This step is called by
  tests and by one script.
- **The `render` and `query` commands.** Steps 6 and 7. No CLI verb is added.
- **The colormap tint for grass and leaves.** D9 asks for it in the same breath as the
  placeholder; the launch note's scope for step 4 names only the placeholder. Untinted leaves
  draw grey-white, which is visibly wrong but is not a missing model, and step 8's coverage
  sheet is the surface that shows exactly which blocks need it. Flagged for step 8.
- **Block-entity stand-in models.** D9 defers them to what the coverage sheet shows. A chest is
  a magenta cube in this step, which is the point.
- **The default set.** "Four iso, `top`, one cut per detected level, one section" is a policy
  about which names `build` asks for, and it belongs with `build` (step 5). This step renders
  any list of names it is given.
- **A long-lived Node process, a browser bundle, or any second GL path.** D11 and D6.
- **Cross-machine byte equality.** The ledger settled it: D13's determinism test is two renders
  on one machine.
- **Touching `paste.yml`, the paste lane, the registry, the finalizer or delivery.** Nothing
  here reaches them, and the paste lane is therefore omitted from the validation commands.

## Approach

### The seams

Two new places, and a rule about which package may know what.

| module | owns | entered later by |
|---|---|---|
| `src/baumeister/views/names.py` | the D8 grammar: `parse_view`, `view_name`, `View`, `Camera`, `Clip`, `clipped` | step 5's default set, step 6's `--views`, step 7's `--level` |
| `src/baumeister/views/stats.py` | `materials(grid)`, `top_materials(...)`: the histogram D12 records | step 7's `query stats` |
| `src/baumeister/render/errors.py` | `RenderError`, `RendererMissing`, `RenderFailed` | everyone |
| `src/baumeister/render/job.py` | the wire contract both ways, mirroring `renderer/src/job.ts`: `Job`, `JobView`, `JobResult`, `ViewResult`, and the grid to palette-plus-positions encoding | step 5, step 6 |
| `src/baumeister/render/runner.py` | finding the renderer, running it once, parsing its stdout | step 5, step 6 |
| `src/baumeister/render/sidecar.py` | `views.json`, D12 schema 1 | step 5 merges into it, step 6 updates it |

`views/` keeps its invariant: **it starts no Node process and reads no asset.** The parser is
text and the stats are arithmetic, so both belong there, and step 7's `query` still imports the
package without paying for a renderer. `render/` is the only package that knows a subprocess
exists, and it depends on `views/` and never the other way round.

`render/job.py` deliberately mirrors `renderer/src/job.ts` file for file and name for name.
Two languages hold the same contract; putting both directions of it in one file on each side
is what makes a change to one obviously a change to the other.

### The wire contract, schema 2

The spike's schema 1 is widened, and the number is **bumped to 2** rather than redefined. Node
refuses any other number by name. The cost is one constant and one check and the regeneration
of one committed fixture; the gain is that a stale job file fails loudly instead of rendering
something subtly wrong, which is the same rule `run.py` already states for the manifest.

```jsonc
{
  "schema": 2,
  "source": "fixtures/hut.py, seed 1, drop 26.2",   // free text, for a human reading the file
  "assets_root": "~/.cache/baumeister/26.2/assets/minecraft",
  "drop": "26.2",
  "out_dir": "/abs/path/to/renders",
  "image": {
    "pixels_per_block": 48,     // Python's budget rule, one number for the whole job
    "max_side": 1024,           // the hard cap on the longest side
    "budget_bytes": 512000      // 500 KB, docs/10-harness.md
  },
  "views": [
    {
      "name": "cut_y04",
      "camera": { "kind": "iso", "azimuth": 45, "elevation": 30 },
      "size": [9, 5, 10],       // the WHOLE build, not the clipped grid: see below
      "palette": ["minecraft:air", "minecraft:cobblestone", "..."],
      "blocks": [[0, 0, 0, 1], [1, 0, 0, 1]]   // x, y, z, palette index, build space
    }
  ]
}
```

And back, on stdout, one line:

```jsonc
{
  "schema": 2,
  "renderer": "0.2.0",
  "deepslate": "0.27.1",
  "drop": "26.2",
  "atlas": { "ms": 91, "sprites": 34, "builds": 1 },
  "unrendered": ["minecraft:chest"],
  "views": [
    {
      "name": "cut_y04",
      "file": "/abs/path/to/renders/cut_y04.png",
      "pixels": [693, 693],
      "bytes": 143127,
      "ms": 38,
      "placeholders": 0,
      "downscales": 0
    }
  ],
  "ms": 401
}
```

Three things in there are decisions, not shapes:

**Every view's `size` is the whole build's size, and every block position is in the whole
build's build space.** A clipped view carries fewer blocks in the same box. This is the textured
twin of the rule step 3 already made for projections ("an elevation of a section drawn in the
unclipped build's box overlays the plain elevation cell for cell",
`views/projection.py:1`): because `frameFor` fits the camera to `size`, two views taken with the
same camera get the same frame and the same pixel size, so `cut_y04` lands exactly on top of
`iso_045` and a person can flick between them. It costs nothing: deepslate's `Structure` is
happy with a box that is mostly empty. The measured `sec_z05_s` and `cut_y04` renders in this
plan's Manual test steps are drawn this way.

**`unrendered` is job level and carries names, not states.** The resources are loaded once for
the whole job, so undrawable blocks are a fact about the job, not about a picture. Node reports
the block name (`minecraft:chest`, never the full state with its properties), and Python turns
that into D9's "name and count" by counting those names in the build's own grid. Counts belong
to the build; if each view counted its own, a block would be counted once per picture and the
sidecar would report eight chests for one chest.

**`atlas.builds` is in the contract on purpose.** It is how "the atlas is built once per
process" stops being a claim and becomes a test: a seven-view job that reports `builds: 1` has
proved it deterministically, where a timing comparison would only have suggested it.

### The camera set

One code path, three named kinds. D12 asks for the kind in `views.json`, so it travels in the
job; Node reads only the azimuth and the elevation.

| name | kind | azimuth | elevation | clip |
|---|---|---|---|---|
| `iso_045`, `iso_135`, `iso_225`, `iso_315` | `iso` | as named | 30 | none |
| `top` | `top` | 0 | 90 | none |
| `cut_yNN` | `iso` | 45 | 30 | `clip_below` at y |
| `sec_zNN_s` | `section` | 0 | 0 | `clip_half(SOUTH, NN)` |
| `sec_zNN_n` | `section` | 180 | 0 | `clip_half(NORTH, NN)` |
| `sec_xNN_e` | `section` | 90 | 0 | `clip_half(EAST, NN)` |
| `sec_xNN_w` | `section` | 270 | 0 | `clip_half(WEST, NN)` |

Azimuth 0 is the camera due south looking north and azimuth increases toward the east, which is
the measurement in Current state, not a convention chosen here. It follows that `iso_045` looks
at the build's south-east corner, and that a section names the side the camera stands on, which
is also the half `clip_half` removes: D8's `sec_z07_s` is "camera on the south looking north,
the south half removed", and both halves of that sentence are the same letter.

The section camera at elevation 0 is the third kind the launch note does not list; D8's own
description of `sec_z07_s` requires it, it is the same matrices with a different number, and
`elev_*` stays Python's diagrammatic drawing as step 3 settled.

### Image sizing and the byte budget

The ledger's rule is "fit the bounds to a longest side under 2000 px with a floor of eight
pixels per block, inside the 500 KB budget". Three parts, and they are split between the two
languages by who can honestly know the answer.

**Python picks the scale**, once per job, from the build's own dimensions:

```python
IMAGE_SIDE: Final = 1024
PIXELS_PER_BLOCK_MIN: Final = 8
PIXELS_PER_BLOCK_MAX: Final = 48
IMAGE_BUDGET_BYTES: Final = 500 * 1024


def pixels_per_block(size: tuple[int, int, int]) -> int:
    """How many pixels one block gets, for every view of one build (the ledger's rule)."""
    return min(max(IMAGE_SIDE // max(size), PIXELS_PER_BLOCK_MIN), PIXELS_PER_BLOCK_MAX)
```

**Node turns it into a pixel count**, because Node is the only side that knows the projected
extent: `side = clamp(round(2 * frameFor(size, camera) * pixels_per_block), 256, max_side)`.
Python could re-derive the rotated bounding box, but that would be a second implementation of
the camera in the language D11 says must not know about cameras, and the two would drift.

**The cap is 1024, not 2000.** The harness allows 2000 px and 500 KB; the measurements above
say the hut at 1024 px is 348 KB, so doubling the side again would break the byte budget long
before the pixel budget. 1024 is the size at which both budgets are satisfied with room to
spare, and it is where the rule sits until a build measured at the gate says otherwise.

**The budget is enforced, not asserted.** After encoding, while `bytes > budget_bytes` and
`side > 256`, Node halves the image with a 2x2 box filter, re-encodes, and counts the
downscale in the result. It is a dozen lines, it is deterministic, and it converts D13's byte
assertion from a test that can fail on a busy build into an invariant of the renderer. A build
that needs it says so in `views.json`, which is how we find out that 1024 was optimistic.

### The placeholder

D9: "A block with no drawable model renders as a solid magenta cube, and every such block is
listed in `views.json` under `unrendered`". The prototype in Current state proved the whole
path through the existing `Resources` seam:

- **What counts as undrawable**: the state's blockstate file is missing, or its definition
  yields no model variants, or the resolved model chain of its first variant carries no
  `elements`. That third clause is the one that matters: `minecraft:chest` has a blockstate and
  a model and draws nothing at all today, silently. `loadResources` already walks that chain for
  its `isFullCube` flag, so the discriminator is one line moved, not a new idea.
- **`minecraft:air` is excluded by name before any of that.** Air's model has no elements, so
  without the exclusion every palette's zero slot becomes a magenta cube.
- **What it draws**: a synthesized `BlockDefinition` pointing at one synthesized full-cube
  `BlockModel`, textured from one solid `#FF00FF` tile written into the atlas under its own id,
  with `{ opaque: true }` flags so neighbouring faces cull. Measured: exactly `#FF00FF` on up
  faces, `#E600E6` and `#CC00CC` on the sides, because deepslate shades faces by direction.
- **What the tests may assert**: that pure `#FF00FF` is present, and that the magenta family
  (red and blue over 200, green under 60) is a meaningful share of the picture. Not that every
  placeholder pixel is exactly `#FF00FF`.

If deepslate refuses a non-`minecraft` namespace anywhere in that path, the fallback is the id
`minecraft:baumeister_placeholder`; the prototype used `baumeister:placeholder` and deepslate
accepted it.

### Light and background

The ledger asks for "a flat opaque background `#dde4ea` with one fixed light direction high
from the image upper left". The background is already exactly that (`headless.ts:22`). The light
is deepslate's own: a fixed per-face shade, brightest on up, then on the z faces, then on the x
faces, **constant in world space rather than in image space**. That is what produced the
`#FF00FF` / `#E600E6` / `#CC00CC` triple above, and it is one fixed light for every view, which
is what the ledger's reason ("so two builds compare view for view") asks for. Making the light
land on the image's upper left in every view would mean rotating it with the camera, which
means patching deepslate's shader and makes the same wall of a build change brightness between
`iso_045` and `iso_135`. Recorded as a deviation; no code implements a second lighting model.

### The grammar

One parser, one formatter, one round trip.

```
iso_<azimuth>          three digits, 000 to 359          camera only
top                                                      camera only
cut_y<coordinate>      two digits or more, build space   clip_below
sec_<axis><coordinate>_<side>   axis is x or z           clip_half
elev_<side>            n, s, e, w                        flat, Python draws it
plan_y<coordinate>                                       flat, Python draws it
cam_...                                                  refused: reserved for P3 interior cameras
```

- A name is lowercase and exact. `ISO_045`, `iso_45` and `iso_0045` are all refused, because two
  spellings of one view would put two files in one directory for one picture.
- `sec_x07_s` is refused: the side already fixes the axis (`views/space.py:38`), so a name whose
  letters disagree cannot be represented, and step 3 flagged it.
- Zero padding is a minimum and not a width, as `label` already implements
  (`views/space.py:88`): `cut_y100` is a legal name.
- `cam_` is refused with a message naming P3, so D2's reserved name is reserved in code rather
  than in prose.
- Any azimuth from 000 to 359 parses. D8's default set names four; D3 lets an agent ask for any
  view by name, and refusing `iso_030` would be a rule D8 never made.

### `views.json`

D12, schema 1, one file per iteration, written by `render/sidecar.py`:

```jsonc
{
  "schema": 1,
  "drop": "26.2",
  "renderer": "0.2.0",
  "deepslate": "0.27.1",
  "dimensions": { "width": 9, "height": 5, "length": 10 },
  "blocks": 222,
  "materials": { "minecraft:oak_planks": 112, "minecraft:cobblestone": 57 },
  "top_materials": [{ "name": "minecraft:oak_planks", "count": 112 }],
  "levels": {
    "threshold": 4,
    "signal": [32, 0, 0, 0, 0],
    "levels": [{ "floor_y": 0, "plan_y": 1, "cut_y": 4, "standing": 32 }]
  },
  "unrendered": [{ "name": "minecraft:chest", "count": 2 }],
  "render": { "atlas_ms": 91, "views_ms": 401, "total_ms": 492 },
  "views": {
    "cut_y04": {
      "file": "renders/cut_y04.png",
      "camera": { "kind": "iso", "azimuth": 45, "elevation": 30 },
      "clip": { "axis": "y", "coordinate": 4, "side": null },
      "pixels": [693, 693],
      "bytes": 143127,
      "ms": 38,
      "cells": 141
    }
  }
}
```

- **`file` is relative to the directory `views.json` sits in.** Node reports absolute paths
  because it writes the files; Python rewrites them relative, so a run directory can be moved
  or archived and the sidecar still reads.
- **`render` reports the atlas separately**, which is the ledger's requirement for step 5, and
  `views_ms` is the sum of the per-view numbers, so the two together account for `total_ms`.
- **`cells`** is D12's "cells visible": how many blocks the view's clipped grid holds. Python
  knows it without asking Node.
- The material histogram counts by block **name**, properties dropped, which is what makes it a
  material histogram rather than a state histogram, and what step 7's `query stats` wants.

### The test lanes

Three, with a clear line between them, because the D13 list and the Node package's existing
tests overlap and duplicating them would double the maintenance without doubling the proof.

- **The fast lane** (`-m "not paste and not assets and not render"`) owns everything pure: the
  grammar, the stats, the job the writer produces from a grid, the sidecar written from a
  synthetic result. No Node, no assets, milliseconds.
- **`npm test` in `renderer/`** owns the renderer's own invariants against small hand-written
  job fixtures: the compass, the placeholder, `atlas.builds == 1`, the sizing rule, the budget
  guard, the `gl` import seam.
- **`uv run pytest -m render`** owns the contract end to end: every name in D8's table rendered
  from `fixtures/hut.py` through the Python writer and back, D13's properties on the files that
  come out, determinism, and `views.json`.

The new marker changes the fast lane's selector everywhere it appears, which is `ci.yml` and
this plan's validation commands. A render test that is only excluded by `not paste and not
assets` would start Node inside the seconds-long lane.

## Deviations from the decisions doc

- **D9, the colormap tint is not in this step.** D9 pairs the placeholder with "Grass and leaf
  tint come from a fixed plains colormap". The launch note's scope for step 4 names the
  placeholder and the `unrendered` list and does not name the tint, and step 8's coverage sheet
  is the surface that shows which blocks need it. The cache already holds the colormaps (step
  1), so nothing blocks it later. Flagged for step 8.
- **The ledger's light direction is fixed in world space, not in the image.** "One fixed light
  direction high from the image upper left" is implemented as deepslate's fixed per-face
  shading, which is one light for every view but does not follow the camera. Rotating it with
  the camera means patching deepslate's shader and makes one wall change brightness between two
  views of one build, which defeats the reason the ledger gave for fixing the light at all.
  Measured face values are in Approach.
- **D8's `unrendered` is reported by block name, not by block state.** D9 says "name and count".
  A chest facing north and a chest facing south are one undrawable block, and listing two
  states would tell the reader about properties that are irrelevant to why it did not draw.
- **The job schema goes to 2.** D11 describes the job's contents and fixes no version; the spike
  shipped `schema: 1`. Widening the shape under the same number would let a stale file
  half-render, so the number moves and Node refuses anything else.
- **The image cap is 1024 px, not the harness's 2000.** The ledger's lean says "a longest side
  under 2000 px". Measured, the hut at 1024 px is 348 KB of a 500 KB budget, so 2000 px would
  break the byte half of the same sentence. 1024 satisfies both, and the halving guard makes
  the byte budget an invariant rather than a hope.
- **The owed `ci.yml` artifact line describes a state that is not on `main`.** The landed
  workflow uses a relative path and the step 2 artifact's single entry is `iso_045.png`
  (verified through the API). The line is paid by keeping the new artifact relative too and by
  deleting the owed line from the ledger, not by changing the existing step.

## Decisions made during planning

This plan was written non-interactively. These calls were made on the user's behalf.

- **D-P1: the parser lives in `views/`, the subprocess lives in a new `render/` package.** The
  parser is text and `query` needs it; `views/__init__.py` promises it starts no Node process,
  and that promise is worth more than one fewer package.
- **D-P2: `render/job.py` mirrors `renderer/src/job.ts`, both directions of the contract in one
  file on each side.** A change to the wire is then one file per language, obviously paired.
- **D-P3: every view's `size` is the whole build's.** So a cutaway overlays its iso view pixel
  for pixel, which is the textured twin of the frame rule step 3 made for projections.
- **D-P4: `pixels_per_block` in Python, pixels in Node.** Python owns the budget policy; Node
  owns the camera. The alternative is a second rotated-bounding-box implementation in the
  package D11 says must not know about cameras.
- **D-P5: `IMAGE_SIDE = 1024`, `PIXELS_PER_BLOCK` clamped to 8..48.** 1024 from the byte
  measurements; the floor of 8 is the ledger's; the ceiling of 48 stops a nine-block hut from
  being drawn at absurd magnification (it lands at 693 px) and is three times a block texture's
  own 16 pixels.
- **D-P6: the byte budget is enforced by halving and re-encoding, up to the 256 px floor.** A
  guarantee beats an assertion when the consumer is a harness that silently recompresses
  anything over 500 KB.
- **D-P7: `atlas.builds` is part of the result.** It makes "built once per process" a
  deterministic test instead of a timing argument.
- **D-P8: `unrendered` is job level and Python counts the occurrences.** Counts are a fact about
  the build; per-view counts would multiply by the number of views.
- **D-P9: the renderer is invoked as `npm run --silent render -- <job>` with cwd at the
  renderer root.** The `xvfb-run` wrapper already lives in `package.json`, so the platform
  knowledge stays in the Node package and Python never learns what an X display is.
- **D-P10: `BAUMEISTER_RENDERER` then a path relative to the package.** D6's words, and the
  same shape as `BAUMEISTER_CACHE_DIR` in `assets/cache.py:141`.
- **D-P11: the render lane skips when Node or the cache is missing and fails when
  `BAUMEISTER_REQUIRE_RENDERER` is set.** The exact shape of `populated_cache` in
  `tests/conftest.py`, so a developer without the renderer installed still runs the fast lane
  and CI can never silently skip.
- **D-P12: `scripts/render_views.py` rather than an inline `python -c` in `ci.yml`.** Step 4 has
  no CLI verb, CI wants a seven-picture artifact for the owner, and `scripts/gen_registry.py`
  is the prior art for a repo script that is not a command.
- **D-P13: any azimuth 000 to 359 parses.** D8 names four for the default set; D3 lets an agent
  ask for any view by name.
- **D-P14: the material histogram counts by block name with properties dropped.** It is a
  material histogram, and it is what `query stats` will print.

## Phase 1: The grammar and the histogram

Pure Python, no Node, no assets. It comes first because the job writer in phase 3 is a function
of it, and because it shares no file with phase 2, so the two run side by side.

### Changes

#### The view-name parser

**File**: `src/baumeister/views/names.py`
**Change**: new. The D8 grammar as a value, a formatter that round trips, and the one function
that applies a parsed clip to a grid. Imports `space` and `clip` and nothing else from the
engine.

```python
ISO_ELEVATION: Final = 30
TOP_ELEVATION: Final = 90
SECTION_ELEVATION: Final = 0
CUT_AZIMUTH: Final = 45
AZIMUTH_PAD: Final = 3
SIDE_AZIMUTH: Final = {Side.SOUTH: 0, Side.EAST: 90, Side.NORTH: 180, Side.WEST: 270}
"""Azimuth 0 is the camera due south looking north, increasing toward the east. Measured
against the renderer, not assumed: see the plan's Current state."""

RESERVED_PREFIX: Final = "cam_"


class UnknownView(ViewError):
    """A view name is not in the D8 grammar."""


class CameraKind(StrEnum):
    ISO = "iso"
    TOP = "top"
    SECTION = "section"


@dataclass(frozen=True)
class Camera:
    """What D12 records under `camera`. Node reads only the two angles."""

    kind: CameraKind
    azimuth: int
    elevation: int


@dataclass(frozen=True)
class Clip:
    """What D12 records under `clip`. Every coordinate is build space."""

    axis: Axis
    coordinate: int
    side: Side | None
    """None for a dollhouse cut, which removes everything at or above the coordinate."""


@dataclass(frozen=True)
class TexturedView:
    """A name Node draws: iso_NNN, top, cut_yNN, sec_<axis>NN_<side>."""

    name: str
    camera: Camera
    clip: Clip | None


@dataclass(frozen=True)
class FlatView:
    """A name Python draws as a diagram (step 3): elev_<side>, plan_yNN."""

    name: str
    side: Side | None
    y: int | None


View = TexturedView | FlatView


def parse_view(name: str) -> View:
    """One name in the D8 grammar as a value. Raises UnknownView on anything else.

    Lowercase and exact: iso_45, ISO_045 and iso_0045 are all refused, because two spellings
    of one view would write two files for one picture. A sec name whose axis letter and side
    disagree is refused too: the side already fixes the axis, so clip_half cannot represent it.
    """


def view_name(view: View) -> str:
    """The name a view is spelled with. view_name(parse_view(n)) == n for every legal n."""


def clipped(grid: Grid, view: View) -> Grid:
    """The grid this view is drawn from: the whole grid, or one clip of it.

    Converts the name's build coordinate to the world coordinate clip_below and clip_half take,
    through BuildSpace, which is the one place the two frames meet. Raises EmptyBuild on an
    empty grid.
    """
```

#### The material histogram

**File**: `src/baumeister/views/stats.py`
**Change**: new. Two functions over a grid, for D12's histogram and top ten, and for step 7's
`query stats`.

```python
TOP_MATERIALS: Final = 10


def materials(grid: Grid) -> Mapping[str, int]:
    """How many cells each block name covers, properties dropped, descending by count then
    ascending by name so the order is total and the same on every machine."""


def top_materials(counts: Mapping[str, int], limit: int = TOP_MATERIALS) -> tuple[tuple[str, int], ...]:
    """The first `limit` pairs of `materials`, D12's "top ten materials"."""
```

**File**: `src/baumeister/views/__init__.py`
**Change**: re-export `Camera`, `CameraKind`, `Clip`, `FlatView`, `TexturedView`, `View`,
`UnknownView`, `parse_view`, `view_name`, `clipped`, `materials`, `top_materials`,
`TOP_MATERIALS`, `ISO_ELEVATION`, `SIDE_AZIMUTH`, in the existing alphabetical `__all__`. The
package docstring's invariant is unchanged and stays true.

#### The tests

**File**: `tests/test_views_names.py`
**Change**: new.

- Every name in D8's table parses to the camera and clip in the Approach table, including the
  four section sides and their azimuths.
- `view_name(parse_view(n)) == n` for all twelve D8 names plus `cut_y100`, `iso_000`,
  `iso_359`, `sec_x03_w`.
- Refusals, each asserting the message says what is wrong: `ISO_045`, `iso_45`, `iso_0045`,
  `iso_360`, `sec_x07_s`, `sec_y03_n`, `cut_y`, `cut_yab`, `elev_x`, `plan_z01`, `""`,
  `iso_045 ` with a trailing space, and `cam_kitchen`, whose message names P3.
- `clipped` on `fixtures/hut.py` at seed 1: `iso_045` returns all 222 cells, `cut_y04` returns
  141, `sec_z05_s` returns 110. These are the step 3 clipping numbers
  (`tests/test_views_clip.py`), reached through a name instead of through a function call.
- `clipped(Grid(), parse_view("cut_y04"))` raises `EmptyBuild`.

**File**: `tests/test_views_stats.py`
**Change**: new. On `fixtures/hut.py` at seed 1: the counts sum to 222, the order is descending
by count then ascending by name, `oak_stairs` with four different facings counts once as
`minecraft:oak_stairs`, and `top_materials` of a build with fewer than ten materials returns
them all.

### Success criteria

Automated:

- [x] `uv run ruff check .` and `uv run ruff format --check .` are clean
- [x] `uv run pyright` reports 0 errors
- [x] `uv run pytest tests/test_views_names.py tests/test_views_stats.py` passes
- [x] `uv run pytest -m "not paste and not assets"` passes with nothing newly skipped
- [x] This script, run by the implementer, prints exactly these four lines:

      ```
      iso_045 iso 45 30 no clip 222
      cut_y04 iso 45 30 y 4 None 141
      sec_z05_s section 0 0 z 5 s 110
      top top 0 90 no clip 222
      ```

      ```
      uv run python -c "
      from pathlib import Path
      from baumeister.blueprint import load_blueprint, run_blueprint
      from baumeister.finalize import finalize
      from baumeister.views import clipped, parse_view
      g = finalize(run_blueprint(load_blueprint(Path('fixtures/hut.py')), 1))
      for n in ('iso_045', 'cut_y04', 'sec_z05_s', 'top'):
          v = parse_view(n)
          c = v.clip
          clip = 'no clip' if c is None else f'{c.axis} {c.coordinate} {c.side}'
          print(n, v.camera.kind, v.camera.azimuth, v.camera.elevation, clip,
                sum(1 for _ in clipped(g, v).blocks()))
      "
      ```

### Missions

- M1 · The view grammar and the material histogram
  class: specified · deterministic
  taste: low · difficulty: low
  writes: src/baumeister/views/names.py, src/baumeister/views/stats.py,
  src/baumeister/views/__init__.py, tests/test_views_names.py, tests/test_views_stats.py
  pattern: src/baumeister/views/space.py (the module shape, the docstring voice, `StrEnum` and
  frozen dataclasses), src/baumeister/block.py (`BlockState.parse`, for a strict parser that
  refuses with a message naming the malformed part), tests/test_views_levels.py (how a test
  reaches a fixture blueprint and asserts measured numbers)
  forbid: renderer/**; .github/**; fixtures/**; src/baumeister/render/** (phase 3);
  src/baumeister/cli.py; src/baumeister/pipeline.py; pyproject.toml; any other file under
  src/baumeister/views/; any subprocess, any import of `subprocess`, `json` for a job, or
  `baumeister.assets`; no new dependency
  stop: Phase 1 Automated criteria
  depends on: none

## Phase 2: The renderer widens

Node's half, against hand-written job fixtures. It shares no file with phase 1 and can be built
beside it. It comes before phase 3 because phase 3's render lane is the first thing that drives
it end to end.

### Changes

#### The contract

**File**: `renderer/src/job.ts`
**Change**: schema 2. `Job` gains `image: { pixels_per_block: number; max_side: number;
budget_bytes: number }`; `JobView.camera.kind` widens to `'iso' | 'top' | 'section'`;
`JobResult` gains `atlas: { ms: number; sprites: number; builds: number }`, job-level
`unrendered: string[]` and `ms: number`; `ViewResult` loses `unrendered` and gains
`placeholders: number` and `downscales: number`.

```ts
export const SCHEMA = 2

export type Job = {
  schema: 2
  assets_root: string
  drop: string
  out_dir: string
  source?: string
  image: ImageBudget
  views: JobView[]
}

export type ImageBudget = {
  pixels_per_block: number
  max_side: number
  budget_bytes: number
}

export type Camera = { kind: 'iso' | 'top' | 'section'; azimuth: number; elevation: number }
```

#### One atlas per job

**File**: `renderer/src/headless.ts`
**Change**: `loadResources` moves out of the per-view loop and is called once, over the union
of every view's palette, with its duration and its sprite count recorded. `renderView` takes
the loaded resources. `PIXELS` goes; the size comes from the job's `image` block and the
camera's own frame. The job's `schema` is checked against `SCHEMA` and anything else is refused
by name.

```ts
export function renderJob(job: Job, options: { outDir?: string } = {}): JobResult {
  if (job.schema !== SCHEMA) {
    throw new Error(`job schema ${job.schema} is not ${SCHEMA}: rewrite the job file`)
  }
  const started = performance.now()
  const atlasStarted = performance.now()
  const { resources, unrendered, sprites } = loadResources(assetsRoot, unionOfPalettes(job.views))
  const atlas = { ms: Math.round(performance.now() - atlasStarted), sprites, builds: 1 }
  // one resource load, every view drawn from it
}
```

`builds` is 1 by construction here, which is the point: it comes from the one call site, so a
future edit that moves the load back inside the loop has to make it a counter and the test that
asserts 1 fails.

#### The camera set and the image size

**File**: `renderer/src/view.ts`
**Change**: `isometricView` becomes `cameraView(size, camera)`, unchanged in its mathematics
(it is already general in azimuth and elevation) and renamed because it now serves three kinds.
Add the sizing function, which is where the job's budget becomes a pixel count:

```ts
export const MIN_SIDE = 256

export function sideFor(size: Size, camera: Camera, image: ImageBudget): number {
  const across = 2 * frameFor(size, camera)
  return Math.min(Math.max(Math.round(across * image.pixels_per_block), MIN_SIDE), image.max_side)
}
```

#### The magenta placeholder

**File**: `renderer/src/resources.ts`
**Change**: a state is drawable when its definition yields at least one model variant **and**
the resolved model chain of the first variant carries `elements`. Anything else, except
`minecraft:air`, is routed to a synthesized full-cube definition and model over a solid
`#FF00FF` atlas tile, flagged opaque, and its block name is added to `unrendered`.
`loadResources` also returns the sprite count for the result.

```ts
const PLACEHOLDER_SPRITE = 'baumeister:placeholder'
const PLACEHOLDER_MODEL = 'baumeister:block/placeholder'
const PLACEHOLDER_RGB = [255, 0, 255] as const
const AIR = 'minecraft:air'

export type LoadedResources = { resources: Resources; unrendered: string[]; sprites: number }
```

The prototype that proved this is described in the plan's Current state; `minecraft:chest` is
the case to keep in mind, because it has a blockstate and a model and draws nothing today.

#### The byte budget

**File**: `renderer/src/png.ts`
**Change**: add `halve(image: Image): Image`, a 2x2 box filter. `headless.ts` encodes, and while
the result is over `budget_bytes` and the side is over `MIN_SIDE`, halves and re-encodes,
counting the downscales into the view result.

#### The fixtures and the tests

**File**: `renderer/fixtures/hut_iso_045.job.json`
**Change**: regenerated at schema 2 with an `image` block. Same view, same build.

**File**: `renderer/fixtures/compass.job.json`
**Change**: new, hand-written and small (a 7x1x7 slab: cobblestone, gold along the east edge,
lapis along the south edge, redstone along the north edge) with four views: `top`,
`iso_045`, and two sections at elevation 0 and azimuths 0 and 90.

**File**: `renderer/fixtures/placeholder.job.json`
**Change**: new, hand-written and tiny: a palette holding `minecraft:cobblestone`,
`minecraft:chest[facing=north,type=single,waterlogged=false]` and `minecraft:not_a_block`, one
cell each.

**File**: `renderer/test/render.test.ts`
**Change**: keep every existing case, on the regenerated fixture. Add:

- **The compass.** In `top`, the right-hand edge is gold and the bottom edge is lapis and the
  top edge is redstone; at azimuth 0 elevation 0 the picture is dominated by lapis; at azimuth
  90 elevation 0 by gold. This is the test that pins the handedness of every named view.
- **The placeholder.** The result's `unrendered` is exactly
  `['minecraft:chest', 'minecraft:not_a_block']`, the view's `placeholders` is 2, pure
  `#FF00FF` is present in the image, and `minecraft:air` is **not** in `unrendered`.
- **One atlas.** A job with four views reports `atlas.builds === 1` and `atlas.sprites > 0`, and
  every view has its own `ms`.
- **Sizing.** `sideFor` is a pure function, and its numbers for the hut's `[9, 5, 10]` at
  `pixels_per_block` 48 are measured, not guessed: `frameFor` is 7.218 for `iso_045`, 5.5 for
  `top` and 5.0 for a section, so the sides are **693, 528 and 480**. The same camera gives the
  same side for a view with fewer blocks (the cutaway overlay property), and a
  `pixels_per_block` large enough to exceed `max_side` clamps to it.
- **The budget.** A job whose `budget_bytes` is set absurdly low (say 8000) comes back with
  `downscales > 0`, `bytes` under the budget, and a `pixels` side that is the original halved.
- **The schema.** A job with `schema: 1` throws, and the message names 2.

**File**: `renderer/README.md`
**Change**: the shape table gains no file; the "This is a spike" paragraph is replaced by what
the package now is, the job schema is documented at 2, and the placeholder rule and the budget
guard are described.

### Success criteria

Automated:

- [x] `npm --prefix renderer run check` is clean
- [x] `npm --prefix renderer test` passes, with the new compass, placeholder, atlas, sizing,
      budget and schema cases
- [x] `cd renderer && npm run render -- fixtures/hut_iso_045.job.json` writes
      `renderer/out/iso_045.png`, prints one line of JSON whose `atlas.builds` is 1 and whose
      view `bytes` is under 512000
- [x] `cd renderer && npm run render -- fixtures/placeholder.job.json` prints a result whose
      `unrendered` is `["minecraft:chest","minecraft:not_a_block"]`
- [x] `grep -rl "from 'gl'" renderer/src renderer/test` prints only `renderer/src/context.ts`
- [x] `git status --porcelain renderer/out` is empty (the output directory stays gitignored)

Manual:

- [ ] Open `renderer/out/iso_045.png`. It is the hut, on the pale blue-grey background, with the
      roof in place and no magenta anywhere.

### Missions

- M2 · The renderer's camera set, placeholder and budget
  class: specified · deterministic
  taste: med · difficulty: high
  writes: renderer/src/**, renderer/test/**, renderer/fixtures/**, renderer/README.md
  pattern: renderer/src/view.ts (the matrix helpers and the frame fit, which the new camera
  kinds reuse unchanged), renderer/src/resources.ts (the chain walk that already computes
  whether a model has elements), renderer/test/render.test.ts (the skip-or-fail rule and the
  pixel-sampling helpers)
  forbid: src/**; tests/**; fixtures/**; .github/**; docs/**; pyproject.toml;
  renderer/package.json dependencies and `engines`; any `import ... from 'gl'` outside
  renderer/src/context.ts; any new runtime dependency; any clipping, level detection or view
  name parsing in TypeScript (D11); any committed PNG or vanilla asset; any build step or dist/
  stop: Phase 2 Automated criteria
  depends on: none

## Phase 3: Python drives the renderer

The two halves meet. Everything here is new Python plus the render lane that proves the
contract end to end.

### Changes

#### What the package refuses

**File**: `src/baumeister/render/errors.py`
**Change**: new.

```python
class RenderError(BaumeisterError):
    """Anything the render package refuses."""


class RendererMissing(RenderError):
    """The Node package is not where BAUMEISTER_RENDERER or the repository layout says."""


class RenderFailed(RenderError):
    """The renderer ran and did not come back with a result."""
```

#### The contract, Python side

**File**: `src/baumeister/render/job.py`
**Change**: new. Mirrors `renderer/src/job.ts`: the job going out, the result coming back, and
the one function that turns a grid into a palette and positions.

```python
JOB_SCHEMA: Final = 2
IMAGE_SIDE: Final = 1024
PIXELS_PER_BLOCK_MIN: Final = 8
PIXELS_PER_BLOCK_MAX: Final = 48
IMAGE_BUDGET_BYTES: Final = 500 * 1024
AIR_NAME: Final = "minecraft:air"


@dataclass(frozen=True)
class ImageBudget:
    pixels_per_block: int
    max_side: int
    budget_bytes: int

    @classmethod
    def of(cls, size: tuple[int, int, int]) -> ImageBudget:
        """The ledger's rule: one scale for every view of one build, so two views of it
        overlay; a longest side at or under IMAGE_SIDE; a floor of eight pixels a block."""


@dataclass(frozen=True)
class JobView:
    name: str
    camera: Camera
    size: tuple[int, int, int]
    """The WHOLE build, never the clipped grid, so a cutaway overlays its iso view."""
    palette: tuple[str, ...]
    blocks: tuple[tuple[int, int, int, int], ...]


@dataclass(frozen=True)
class Job:
    schema: int
    assets_root: str
    drop: str
    out_dir: str
    source: str | None
    image: ImageBudget
    views: tuple[JobView, ...]

    def as_dict(self) -> dict[str, object]: ...


@dataclass(frozen=True)
class ViewResult:
    name: str
    file: Path
    pixels: tuple[int, int]
    bytes: int
    ms: int
    placeholders: int
    downscales: int


@dataclass(frozen=True)
class JobResult:
    schema: int
    renderer: str
    deepslate: str
    drop: str
    atlas_ms: int
    sprites: int
    builds: int
    unrendered: tuple[str, ...]
    views: tuple[ViewResult, ...]
    ms: int

    @classmethod
    def of(cls, payload: object) -> JobResult:
        """Reads what the renderer printed. Raises RenderFailed on a schema that is not
        JOB_SCHEMA, on a missing field, or on a field of the wrong type, naming the field."""


def job_view(grid: Grid, view: TexturedView, space: BuildSpace) -> JobView:
    """One view's payload: the clipped grid as a palette plus positions, in the whole build's
    frame.

    The palette is `minecraft:air` at index 0 then every distinct state ascending by string, so
    the same grid always gives the same job bytes. Air is never a position: air is absence in
    the grid and a magenta cube in the renderer if it ever reached the palette.
    """
```

The reader is strict on purpose. Node's stdout is the one place a typo becomes a silent wrong
picture, and `run.py`'s manifest reader is the prior art for refusing a payload by name rather
than getting half of it.

#### Running it

**File**: `src/baumeister/render/runner.py`
**Change**: new.

```python
RENDERER_ENV: Final = "BAUMEISTER_RENDERER"
RENDER_SCRIPT: Final = ("npm", "run", "--silent", "render", "--")
TIMEOUT_SECONDS: Final = 300
JOB_NAME: Final = "job.json"


def renderer_root() -> Path:
    """BAUMEISTER_RENDERER, else `renderer/` beside the installed package (D6).

    Raises RendererMissing naming the variable and `npm ci` when package.json is not there.
    """


def render_views(
    grid: Grid,
    names: Sequence[str],
    out_dir: Path,
    *,
    cache: AssetCache | None = None,
    source: str | None = None,
) -> tuple[Job, JobResult]:
    """Write one job for these view names, render it in one process, read the result.

    The whole list goes to one process, because the atlas is built once and amortised over it
    (D11). The job file is written into out_dir as job.json and left there: it is the exact
    input that produced the pictures, it is a few tens of kilobytes, and it is what makes a
    render reproducible by hand.
    """
```

`render_views` refuses a name that parses to a `FlatView` with a message saying Python draws it
through `diagram_png`: the two media are not interchangeable, and a caller that mixes them
wants to know which half it is talking to.

#### The sidecar

**File**: `src/baumeister/render/sidecar.py`
**Change**: new. D12's schema, written from the facts the caller already has.

```python
VIEWS_SCHEMA: Final = 1
VIEWS_NAME: Final = "views.json"


@dataclass(frozen=True)
class ViewsSidecar:
    """D12's views.json, schema 1: one file per iteration."""

    schema: int
    drop: str
    renderer: str
    deepslate: str
    dimensions: tuple[int, int, int]
    blocks: int
    materials: Mapping[str, int]
    levels: LevelReport
    unrendered: tuple[tuple[str, int], ...]
    atlas_ms: int
    views_ms: int
    total_ms: int
    views: Mapping[str, ViewRecord]

    @classmethod
    def of(cls, grid: Grid, job: Job, result: JobResult, *, directory: Path) -> ViewsSidecar:
        """Every fact D12 asks for, from the build and from what came back.

        `unrendered` counts each undrawable block name in the build's own grid, not per view:
        a chest is one chest however many pictures it appears in. Every `file` is written
        relative to `directory`, so a run directory can be moved and the sidecar still reads.
        """

    def as_dict(self) -> dict[str, object]: ...


def write_views_json(sidecar: ViewsSidecar, directory: Path) -> Path:
    """Writes views.json into directory, two-space indented with a trailing newline, the
    shape `run.py` already writes a manifest in."""
```

**File**: `src/baumeister/render/__init__.py`
**Change**: new. The import surface, in the shape of `views/__init__.py`: what the package is
for, that nothing outside it reaches past this file, then the re-exports.

#### The inspection script

**File**: `scripts/render_views.py`
**Change**: new. `uv run python scripts/render_views.py fixtures/hut.py out/ [--seed 1]` loads a
blueprint, finalizes it, renders the seven textured D8 names of that build, writes `views.json`
beside them and prints every path. This is what CI uploads and what the owner opens.

#### The render lane

**File**: `pyproject.toml`
**Change**: one marker.

```toml
"render: needs Node, renderer/node_modules and the asset cache; runs the deepslate renderer (P2 D13)",
```

**File**: `tests/conftest.py`
**Change**: one fixture, in the shape of `populated_cache`.

```python
REQUIRE_RENDERER_ENV = "BAUMEISTER_REQUIRE_RENDERER"


@pytest.fixture
def renderer(populated_cache: AssetCache) -> Path:
    """The renderer package, or a skip. Fails instead of skipping under
    BAUMEISTER_REQUIRE_RENDERER, so CI can never silently skip the lane."""
```

**File**: `tests/test_render_job.py`
**Change**: new, fast lane, no Node. The job writer and the sidecar as pure functions.

- `ImageBudget.of` on the hut's `(9, 5, 10)` is `pixels_per_block=48`; on a `(200, 40, 200)`
  build it is 8 (the floor); on a `(3, 3, 3)` build it is 48 (the ceiling).
- `job_view` for `iso_045` on the hut: 222 positions, palette index 0 is `minecraft:air`, every
  position's index is at least 1, positions are in build space (the minimum corner is 0, 0, 0),
  and the same grid twice gives byte-identical JSON.
- `job_view` for `cut_y04` carries 141 positions and the **whole build's** size `(9, 5, 10)`.
- `Job.as_dict()` round trips through `json.dumps`/`loads` and carries schema 2.
- `JobResult.of` on a hand-written payload reads every field; on a payload with schema 1, a
  missing `atlas`, or a `pixels` that is not two integers it raises `RenderFailed` naming the
  field.
- `ViewsSidecar.of` from a synthetic `JobResult` and the hut's grid: the histogram sums to 222,
  `unrendered` counts by name in the build, `views_ms` is the sum of the per-view numbers, every
  `file` is relative, and the JSON matches D12 field for field.
- `renderer_root()` with `BAUMEISTER_RENDERER` pointed at an empty directory raises
  `RendererMissing` with a message naming the variable and `npm ci`.

**File**: `tests/test_render_lane.py`
**Change**: new, every test marked `render`. The D13 list, end to end.

- **Every name in the D8 table.** The seven textured names of `fixtures/hut.py` at seed 1 render
  in one call; each file exists, each is a PNG by its signature, each is at most 1024 on a side
  and under 500 KB, and the result's `atlas.builds` is 1.
- **Not blank.** For each, the background `#dde4ea` covers between 10% and 95% of the pixels and
  the picture holds more than 32 distinct colours.
- **Dominant colours match the material.** A hand-built 5x5x5 solid of `minecraft:cobblestone`
  renders `iso_045` as mostly grey (every non-background pixel has its three channels within 24
  of each other); the same solid of `minecraft:gold_block` renders with red above blue in the
  mean of its non-background pixels.
- **The placeholder.** A grid holding one chest renders with pure `#FF00FF` present, the view's
  `placeholders` at least 1, and `views.json`'s `unrendered` exactly
  `[{"name": "minecraft:chest", "count": 1}]`.
- **Determinism.** The same job rendered into two different directories gives byte-identical
  PNGs, and the two `views.json` files differ only in their timing fields.
- **The sidecar.** `views.json` written beside the renders parses, is schema 1, names all seven
  views with relative files, and its `render.atlas_ms` and `render.views_ms` are both present
  and non-negative, which is the ledger's requirement for step 5.
- **A failure is a `RenderFailed`.** A job pointed at an assets root that does not exist comes
  back as `RenderFailed` with the renderer's stderr in the message, not as a traceback.

### Success criteria

Automated:

- [x] `uv run ruff check .` and `uv run ruff format --check .` are clean
- [x] `uv run pyright` reports 0 errors, including `scripts/render_views.py`
- [x] `uv run pytest tests/test_render_job.py` passes
- [x] `uv run pytest -m "not paste and not assets and not render"` passes and starts no Node
      process (time it: it is still seconds)
- [x] `BAUMEISTER_REQUIRE_RENDERER=1 BAUMEISTER_REQUIRE_ASSETS=1 uv run pytest -m render -v`
      passes, and every test in `tests/test_render_lane.py` is selected by `-m render`
- [x] `uv run python scripts/render_views.py fixtures/hut.py /tmp/p2s4 --seed 1` exits 0 and
      prints eight paths: seven PNGs and `views.json`
- [x] `python -c "import json,sys; d=json.load(open('/tmp/p2s4/views.json')); print(d['schema'],
      len(d['views']), d['render']['atlas_ms'] >= 0, d['blocks'])"` prints `1 7 True 222`
- [x] `uv run pytest -m render --collect-only -q | tail -1` and
      `uv run pytest -m "not paste and not assets and not render" --collect-only -q | tail -1`
      together account for every test in `tests/`

Manual:

- [ ] Open all seven PNGs in `/tmp/p2s4`. `cut_y04` shows the hut with its roof off and the
      floor, the door opening and the mossy patches visible from above; `sec_z05_s` shows the
      inside of the north wall with the door in it; the four iso views show four different
      corners and not the same one four times.

### Missions

- M3 · The job writer, the runner and the sidecar
  class: specified · deterministic
  taste: med · difficulty: med
  writes: src/baumeister/render/**, scripts/render_views.py, tests/test_render_job.py,
  tests/test_render_lane.py, tests/conftest.py, pyproject.toml
  pattern: src/baumeister/run.py (a value that writes JSON, with `as_dict` and a reader that
  refuses a payload by name), src/baumeister/assets/cache.py (an env var with a fallback path,
  and a value over a directory), tests/conftest.py (`populated_cache`, the skip-or-fail rule
  the render fixture copies), src/baumeister/views/__init__.py (the import surface)
  forbid: renderer/**; .github/**; fixtures/**; src/baumeister/cli.py;
  src/baumeister/pipeline.py; src/baumeister/run.py; src/baumeister/views/** (phase 1 owns it);
  no new dependency; no iteration directory, no manifest change, no CLI verb; no clipping or
  level detection reimplemented here; `uv run pytest -m "not paste and not assets and not
  render"` must start no Node process
  stop: Phase 3 Automated criteria
  depends on: M1, M2

## Phase 4: The lanes in CI

The render lane runs on every push, and the fast lane stops picking it up. Last because it
tests what phases 1 to 3 landed.

### Changes

**File**: `.github/workflows/ci.yml`
**Change**: three edits, and nothing else touched.

1. The `test` job's selector becomes `uv run pytest -m "not paste and not assets and not render"`.
2. The `render` job gains, after `npm test` and the existing `npm run render` step:

   ```yaml
   - run: uv run pytest -m render -v
     env:
       BAUMEISTER_REQUIRE_RENDERER: "1"
   - name: Render the D8 view set of the hut for inspection
     run: uv run python scripts/render_views.py fixtures/hut.py renderer/out/views --seed 1
   - uses: actions/upload-artifact@v4
     with:
       name: views
       path: renderer/out/views
       if-no-files-found: error
   ```

3. The existing `iso_045` upload is left exactly as it is. Its path is already relative and the
   artifact from the step 2 run holds one entry named `iso_045.png`, so the owed ledger line is
   paid by verification plus keeping the new upload relative, and the owed line is deleted.

**File**: `AGENTS.md`
**Change**: the testing paragraph names three lanes rather than two: the fast suite is
`uv run pytest -m "not paste and not assets and not render"`, the paste lane is unchanged, and
the render lane needs Node and the asset cache.

### Success criteria

Automated:

- [x] `python -c "import yaml,sys; yaml.safe_load(open('.github/workflows/ci.yml'))"` parses
- [x] `grep -c 'not paste and not assets and not render' .github/workflows/ci.yml` is 1, and
      `grep -c 'not paste and not assets"' .github/workflows/ci.yml` is 0
- [x] `git diff --stat .github/workflows/paste.yml` is empty
- [ ] The draft pull request's `ci` workflow is green on all three jobs, and the run has two
      artifacts, `iso_045` and `views`
- [ ] `gh run download <run id> -n views -D /tmp/views` succeeds and writes seven PNGs plus
      `views.json`, which is the owed line proved rather than asserted

Manual:

- [ ] Open the seven PNGs downloaded from the `views` artifact. They are the same seven pictures
      the local run produced; they are not expected to be byte identical to them (the ledger's
      ruling on cross-machine equality), and nothing in them is magenta.

### Missions

- M4 · The render lane in ci.yml
  class: specified · deterministic
  taste: low · difficulty: low
  writes: .github/workflows/ci.yml, AGENTS.md
  pattern: .github/workflows/ci.yml, the existing `render` job (its uv setup, drop resolution,
  cache restore, xvfb install and node setup are already right and are not touched)
  forbid: .github/workflows/paste.yml; the `assets` job; the existing `iso_045` upload step;
  src/**; tests/**; renderer/**; docs/**; no absolute path in any `upload-artifact` `path`; no
  new third-party action; no `needs:` between jobs; no change to the workflow triggers
  stop: Phase 4 Automated criteria
  depends on: M3

## Validation Commands

In order, fastest first. Real commands for this repository.

- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run pyright`
- `uv run pytest -m "not paste and not assets and not render"` (the fast suite; seconds, no
  container, no Node, no network)
- `uv run pytest tests/test_views_names.py tests/test_views_stats.py tests/test_render_job.py`
  (the tests this step adds to the fast lane, named explicitly)
- `npm --prefix renderer run check`
- `npm --prefix renderer test` (the renderer's own invariants; needs the asset cache, skips
  without it unless `BAUMEISTER_REQUIRE_ASSETS` is set)
- `BAUMEISTER_REQUIRE_RENDERER=1 BAUMEISTER_REQUIRE_ASSETS=1 uv run pytest -m render -v` (the
  render lane; needs Node, `renderer/node_modules` and the asset cache; about a minute)
- `uv run python scripts/render_views.py fixtures/hut.py /tmp/p2s4 --seed 1` (writes seven PNGs
  and `views.json`; the artifact a human looks at)

Not run, and why:

- `uv run pytest -m paste` is omitted. Nothing here touches the registry, the finalizer, the
  schematic writer or delivery; no file under `src/baumeister/schematic/`,
  `src/baumeister/finalize/`, `src/baumeister/registry/` or `delivery.py` is in any mission's
  write set.
- `uv run pytest -m assets` is omitted. The render lane reads the asset cache but nothing here
  changes what is fetched or extracted, and the drop pin and the expected counts are untouched.
- There is no production build to gate on in this repository.

Never `uv run pytest` unqualified: it pulls in the paste lane and now the render lane too.

## Testing

The three lanes and what each owns are in Approach. What sits where:

- `tests/test_views_names.py` and `tests/test_views_stats.py` are pure unit tests beside
  `tests/test_views_clip.py` and `tests/test_views_levels.py`, which are the prior art for
  asserting measured numbers against a fixture blueprint at seed 1.
- `tests/test_render_job.py` is a pure test of two JSON shapes, modelled on `tests/test_run.py`,
  which does the same for the manifest.
- `tests/test_render_lane.py` is the D13 lane. Every test is marked `render` and every test
  takes the `renderer` fixture, so the lane is skipped whole when Node or the cache is missing
  and fails whole under `BAUMEISTER_REQUIRE_RENDERER`.
- `renderer/test/render.test.ts` keeps its existing cases and gains the six in phase 2.

No goldens anywhere near a PNG, per D13. The text goldens step 3 introduced are untouched, and
nothing in this step regenerates them.

The one test worth calling out as load bearing is the compass. Handedness is the mistake this
kind of code makes, it is invisible in a passing render, and every named view in the grammar
depends on it. It is asserted in Node, against a fixture built for the purpose, with three
different coloured edges so a mirrored picture cannot pass.

## Migration notes

- The job file's schema moves from 1 to 2, and the one committed job fixture is regenerated. No
  job file exists outside the repository, because nothing has written one yet.
- `views.json` is schema 1 and is new; nothing reads it yet.
- No run directory on disk changes shape. `baumeister build` produces byte-identical output to
  what it produced before this step, because nothing in the pipeline is touched.
- Reverting the commit removes `src/baumeister/render/`, `src/baumeister/views/names.py`,
  `src/baumeister/views/stats.py`, `scripts/render_views.py`, three test files and the `render`
  marker, and restores the renderer to its spike shape. Nothing else has to be undone.

## Flags for later steps

Not open questions, and not this step's to answer.

- **Step 5, the default set and how many cutaways.** `detect_levels` reports every level; step 3
  already flagged the cap. This step renders whatever list it is handed.
- **Step 5, the render time to watch.** Measured here: seven views of the nine-block hut is
  0.70 s wall. D15's target is about eight images of a thirty-block build under ten seconds, and
  `views.json` now reports `atlas_ms` and `views_ms` separately so the gate measures the right
  number.
- **Step 5, a renderer failure removes the run directory.** `render_views` raises `RenderFailed`;
  the `shutil.rmtree` on failure already exists for delivery in `pipeline.py:66` and is the
  pattern to copy.
- **Step 6, `render --views` merges into an existing `views.json`.** `ViewsSidecar.of` builds a
  whole file; merging a subset of views into an existing one is step 6's, and the per-view
  records are keyed by name precisely so that it is a dictionary update.
- **Step 8, the colormap tint.** Deferred here with its reason. The coverage sheet is what says
  how much it matters, and the cache already holds `textures/colormap`.
- **Step 8, the `diagram_png` palette ceiling.** Unchanged and still owed: more than 256
  materials in one flat projection raises a bare `ValueError`.
- **After step 9, whether 1024 pixels is the right cap.** The byte measurements are for the hut.
  A busy thirty-block build may push `downscales` above zero, and `views.json` reports it, which
  is the signal to lower `PIXELS_PER_BLOCK_MAX` rather than to guess now.

## Manual test steps

1. `uv run pytest -m "not paste and not assets and not render"`. Seconds, everything passes,
   nothing newly skipped, and no Node process appears.
2. `npm --prefix renderer test`. The compass case is the one to watch: if it fails, a named view
   is mirrored and every picture after it would have been quietly wrong.
3. `uv run python scripts/render_views.py fixtures/hut.py /tmp/p2s4 --seed 1`, then open all
   seven PNGs.
   - `iso_045`, `iso_135`, `iso_225`, `iso_315` are four different corners of the same hut. The
     porch should move around the picture, not stay put.
   - `top` reads north at the top and east to the right, the same way the ASCII plan does.
   - `cut_y04` is the dollhouse: no roof, the floor and the door opening visible from above.
   - `sec_z05_s` is the section: the inside of the north wall, with the door in it.
4. `cat /tmp/p2s4/views.json`. Check by eye that `dimensions` is 9 by 5 by 10, `blocks` is 222,
   the top material is `minecraft:oak_planks`, `levels.levels` holds exactly one level with
   `cut_y` 4, `unrendered` is empty, and `render.atlas_ms` and `render.views_ms` are two
   different numbers.
5. Render the same blueprint again into a second directory and `diff` the two PNG sets. They
   should be identical byte for byte. Two different machines are **not** expected to agree; the
   ledger settled that.
6. Open the `views` artifact from the pull request's CI run and compare it with the local set by
   eye. Same seven pictures, same content, byte equality not expected.
7. After the step lands, fill in the step 4 row of `docs/work/p2.md` with `landed`, the run slug
   and the squashed commit sha, and delete the owed `ci.yml` artifact line from the Ledger.

## Status notes

- 2026-09-18 Written and approved in one non-interactive pass as the plan phase of the
  `p2-s04-view-contract` Factory run. No question is left open. Four things the plan depends on
  were verified by running them on this box rather than reasoned about: the camera's compass
  (a three-colour probe at four cameras), the PNG byte curve from 384 to 1024 pixels, the wall
  time of a seven-view job, and the magenta placeholder through deepslate's `Resources` seam
  (prototyped, measured, reverted). Two of those changed the plan: the byte curve set the image
  cap at 1024 rather than the harness's 2000, and the placeholder prototype found that
  `minecraft:air` resolves to a model with no elements and would otherwise have become a magenta
  cube in every picture. The owed `ci.yml` line was checked against the real artifact and is
  already satisfied on `main`; the plan says so rather than changing a working step.
