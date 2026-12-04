# @baumeister/renderer

The eye. A small Node package that reads a job file describing one or more views of a
structure, loads the vanilla blockstates, models and textures out of the asset cache, and
writes one textured PNG per view through headless OpenGL (ADR-014).

It knows nothing about schematics, levels or sections. A view arrives already clipped, as a
palette plus a list of `[x, y, z, paletteIndex]` rows, because clipping lives in Python where
`query` and the flat projections share it (D11). A view name means nothing here either: the job
carries a camera as two angles, and Python is the only side that knows `cut_y04` is a name.

One process handles the whole view list and builds its texture atlas once for all of them, which
is what the result's `atlas.builds` says out loud.

## Running it

```
npm ci
npm run render -- fixtures/hut_iso_045.job.json
```

That writes `out/iso_045.png` and prints one line of JSON: the atlas build time, sprite count and
build count, the job-level `unrendered` and `untextured` lists, and per view a file, a pixel size,
a byte count, a millisecond count, how many cells drew as placeholders and how many times the
image was halved to fit the byte budget. The atlas time is reported apart from the per-view times
on purpose: they answer different questions about where a slow job went.

Every invocation goes through `xvfb-run -a`, and both npm scripts have it built in. headless-gl
creates its context against an X display; without one it returns null and the package throws a
message telling you to use `xvfb-run`. On Linux the only system package needed is `xvfb`: the
`gl` prebuilt binary bundles ANGLE statically and links no Mesa.

## The job

The job file is schema 2 and any other number is refused by name, because a job written against
the spike's schema 1 would half-render rather than fail. `src/job.ts` is the whole contract, and
`src/baumeister/render/job.py` is the same contract in Python; a change to one is a change to the
other.

```jsonc
{
  "schema": 2,
  "assets_root": "~/.cache/baumeister/26.2/assets/minecraft",
  "drop": "26.2",
  "out_dir": "out",
  "image": { "pixels_per_block": 48, "max_side": 1024, "budget_bytes": 512000 },
  "views": [
    {
      "name": "cut_y04",
      "camera": { "kind": "iso", "azimuth": 45, "elevation": 30 },
      "size": [9, 5, 10],
      "palette": ["minecraft:air", "minecraft:cobblestone"],
      "blocks": [[0, 0, 0, 1]]
    }
  ]
}
```

Azimuth 0 is the camera due south looking north and azimuth increases toward the east, so 90 is
east, 180 north and 270 west. `top` is elevation 90, an isometric view is elevation 30 (D7) and a
section is elevation 0. `fixtures/compass.job.json` is a slab with three differently coloured
edges, and the test that reads it is what stops a named view from quietly mirroring.

A view's `size` is the whole build's size even when its block list has been clipped, so two views
taken with the same camera get the same frame and the same pixel size and a cutaway lands exactly
on top of its isometric view.

`image` is the budget, and the renderer honours all three parts of it. The side of the image is
`round(2 * frame * pixels_per_block)` clamped to 256 and `max_side`, where the frame is the
rotated bounding box of the build, which is the one number only this side of the contract knows.
After encoding, an image over `budget_bytes` is halved with a box filter and re-encoded while it
is still over the budget and its side is over 256 pixels, and the result counts the halvings
under `downscales`. One halving may land below that floor, which is the signal that the cap was
optimistic for this build. The budget is therefore an invariant of the renderer rather than an
assertion in a test.

## What cannot be drawn

A block is undrawable when its blockstate file is missing, when its definition yields no model
variants, or when the resolved model chain of its first variant carries no `elements`. That last
clause is the one that matters: `minecraft:chest` has a blockstate and a model and would
otherwise draw nothing at all, silently. Every undrawable block is drawn as a solid `#FF00FF`
cube and named in the result's job-level `unrendered` list, by block name and never by full state
(D9). Counting them belongs to Python, which knows the build.

## What draws with the wrong skin

A block whose model does carry elements draws, and can still be wrong. deepslate's atlas answers
any sprite id it does not hold with slot 0, which is the magenta and black missing-texture
checker, so such a block comes out with correct geometry in the wrong skin and never reaches
`unrendered`. `src/resources.ts` names those in the result's job-level `untextured` list, one row
per block name with the sprite ids that missed, both sorted so one job gives one result. A name on
`unrendered` is never also here: its special mesh is hidden inside the opaque placeholder cube, so
listing it would name something nobody can see (D17).

The detection is a load-time probe. Once the atlas is built, each distinct state's meshes are
built once more against a provider that records every id the atlas does not hold, through
`BlockDefinition.getMesh` and `SpecialRenderers.getBlockMesh` with `Cull.none()`: the same two
calls `ChunkBuilder` makes, so there is no second implementation of deepslate's special-renderer
table to drift. `Cull.none()` because "which sprites does this block ask for" is a fact about the
block and not about where it was placed, and a throw for one state is swallowed, as `ChunkBuilder`
swallows it. About 25 ms for 243 distinct states.

At drop 26.2 every name that comes back misses a `minecraft:entity/...` sprite, because those are
what deepslate's own block-entity meshes reach for and the P2 asset cache extracts only
`textures/block` and `textures/colormap` (D9). Beds, standing, wall and hanging signs and the
bell's body are the families affected. No stand-in model is written for any of them; that waits
for P3.

A job whose `assets_root` holds no `blockstates/` directory is refused before anything is drawn.
Without that check every block would be undrawable and the job would come back as a full set of
magenta pictures, which is the silent wrong answer this package exists to avoid.

`minecraft:air` is excluded by name before any of that. Air's model has no elements, so without
the exclusion every palette's zero slot would become a magenta cube.

The placeholder is magenta on its up faces and `#E600E6` and `#CC00CC` on its sides, because
deepslate shades faces by direction. That fixed per-face shading is the one light in every
picture: it does not follow the camera, so one wall of a build is the same brightness in
`iso_045` and in `iso_135` and two builds compare view for view.

The job's `assets_root` points at the directory holding `blockstates/`, `models/` and
`textures/`, which is `~/.cache/baumeister/<drop>/assets/minecraft`. A leading `~/` expands.
Fill the cache with `uv run baumeister assets fetch` from the repository root. No vanilla asset
is ever committed (ADR-013).

## Checking it

```
npm run check
npm test
```

`npm run check` is `tsc --noEmit` in strict mode. There is no build step: Node 22 runs the
TypeScript sources directly, so the file CI runs is the file in the repository. The Node pin
lives in `.nvmrc` and in `engines`, and `.npmrc` sets `engine-strict` so a wrong major fails
the install rather than failing mysteriously later.

`npm test` renders the committed fixture jobs and asserts properties rather than comparing
against a golden PNG (D13): the file exists at the size the budget rule gives it, it is inside
the per-image byte budget, it is not blank, the background is exactly `#dde4ea`, every palette
entry drew, the same job rendered twice on one machine is byte identical, and only
`src/context.ts` imports `gl`. Beside those, the compass fixture pins which way every camera
faces, the placeholder fixture proves the magenta cube and the `unrendered` list, a job of beds,
signs and a bell proves the `untextured` list and that no name is on both, a four-view job
proves `atlas.builds` is 1, the sizing rule is checked as a pure function against measured
numbers, a job with a tight budget is halved until it fits, and a job at schema 1 is refused.
Without the asset cache the tests skip, unless `BAUMEISTER_REQUIRE_ASSETS` is set, in which case
they fail. Two renders on two different machines are not expected to be byte identical and
nothing asserts that they are.

## The shape of it

| File | What it owns |
|---|---|
| `src/job.ts` | The job and result types: the contract Python writes against |
| `src/context.ts` | Making and destroying the GL context, the only file that imports `gl` |
| `src/png.ts` | Decoding, encoding and halving a PNG, the only file that imports `pngjs` |
| `src/resources.ts` | The asset cache turned into a deepslate `Resources`, atlas included, plus what could not be drawn and what drew untextured |
| `src/view.ts` | The orthographic projection, the camera matrices and the image size |
| `src/headless.ts` | The entry: read the job, drive the render, write the PNGs, print the result |

What is deliberately not here: the view grammar, level detection and clipping, all of which are
Python's (D11); the colormap tint for grass and leaves, which waits for the coverage sheet to say
which blocks need it; stand-in models for block entities, which a chest being a magenta cube is
meant to make obvious; and any bundling for the browser. `src/resources.ts` and `src/view.ts` are
the two modules the studio will reuse, which is why the GL context and the PNG encoding sit apart
from them.
