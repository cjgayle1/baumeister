---
type: plan
title: Renderer spike
date: 2026-09-18
status: approved
work-order: docs/work/p2.md, step 2
phase: P2
upstream:
  - docs/work/p2.md, step 2
  - docs/decisions/2026-09-18-p2-renderer.md (D6, D7, D11, D13, D14)
  - docs/work/p2.md, the Ledger (Node pin, PNG encoder, background, light, CI meaning)
  - docs/08-decisions.md (ADR-013, ADR-014, ADR-015)
  - docs/plans/2026-09-18-p2-s01-assets-lane.md (the CI job shape this step copies)
tags: [plan, renderer, node, deepslate, gl, ci]
---

# Plan: Renderer spike

Baumeister cannot see its own buildings yet. This step gives it the first eye: a small Node
package under `renderer/` that reads a job file describing one view of one structure, loads the
vanilla blockstates, models and textures out of the asset cache, and writes a textured
isometric PNG through headless OpenGL. Nothing in Python calls it and no view grammar exists;
the whole point is to prove the one piece of P2 that can fail per machine, headless-gl, on the
owner's box and on a GitHub runner, before steps 3 and 4 build anything on top of it. When it
lands, `xvfb-run -a npm test` in `renderer/` renders `fixtures/hut.py` and the owner can open
the picture.

**Sources**:

- `docs/decisions/2026-09-18-p2-renderer.md`: binding. D6 (headless-gl first, context creation
  behind one function, the spike is the second step of the work order), D7 (every named view is
  orthographic, isometric views sit 30 degrees above the horizon), D11 (Python hands Node a job
  file with clipped grids; the Node package splits into a resource loader, a view module and a
  headless entry), D13 (renders are tested by properties and determinism, not goldens), D14 (the
  render lane runs in `ci.yml` on every push and pull request). On disagreement this document
  wins, except where the operator's launch note amends it.
- **The operator's launch note at this run's launch**, which wins over the decisions doc where
  the two differ. It fixes the package contents (deepslate 0.27.1, gl 8.1.6, pngjs), the scope
  (one view, one fixture, no view grammar, no `views.json`, no slicing, no levels, no magenta
  placeholder, no Playwright evaluation, `paste.yml` untouched, Python does not call the
  renderer yet), and binds five ledger rulings: the Node pin is 22 LTS in `renderer/.nvmrc` and
  `engines` with CI reading the same file; the PNG encoder is `pngjs` so `gl` stays the only
  native build; renders sit on a flat opaque `#dde4ea` background with one fixed light; and "CI
  produces the same PNG" means the same named view of the same fixture renders successfully on
  both machines, not a byte-identical file across machines.
- `docs/work/p2.md`, step 2: the done-condition ("the PNG exists locally and in CI") and the
  dependencies (step 1 before 2, step 2 before 4, step 3 runs beside it with a disjoint write
  set).
- `docs/work/p2.md`, the Ledger: the D6 pre-check on this machine (gl 8.1.6 installs from a
  prebuilt binary on Node 22.23.2, returns a null context with no X display, and under
  `xvfb-run -a` reports `WebGL 1.0 stack-gl 8.1.6`, renderer ANGLE, and reads back a cleared
  buffer), and the rule that a step whose done-condition names CI opens a draft pull request for
  the signal.
- `docs/08-decisions.md`: ADR-013 (no vanilla asset is ever committed, the cache is read from
  `~/.cache/baumeister/<drop>/`), ADR-014 (deepslate is the renderer), ADR-015 (one drop and one
  DataVersion at a time).

## Current state

There is no `renderer/` directory. Nothing in the repository is JavaScript or TypeScript, there
is no `package.json` anywhere, and no workflow installs Node.

What already exists and shapes this step:

- **The asset cache is populated and complete for the pinned drop.** `src/baumeister/drop.py`
  pins `DROP = "26.2"` and four expected counts; `src/baumeister/assets/cache.py:89` added
  `colormaps_dir` in step 1. On this machine `~/.cache/baumeister/26.2/assets/minecraft/` holds
  `blockstates/`, `models/block/`, `textures/block/` and `textures/colormap/`. The renderer reads
  that tree and writes nothing into it.
- **`ci.yml` has two jobs**, `test` (`.github/workflows/ci.yml:9`) and `assets`
  (`.github/workflows/ci.yml:27`). The `assets` job resolves the drop from the pin, restores
  `~/.cache/baumeister/<drop>` under a key that carries the drop and a hash of the code that
  fills the cache, fetches, runs `pytest -m assets` with `BAUMEISTER_REQUIRE_ASSETS=1`, and saves
  the cache on a miss. That job is the pattern the render job copies.
- **`fixtures/hut.py` finalizes to a 9 by 5 by 10 structure with 222 non-air blocks and an
  18-entry palette**, read back with `read_schematic` from a run built as
  `uv run baumeister build fixtures/hut.py --seed 1`. The palette carries complete property sets
  (`minecraft:oak_stairs[facing=east,half=bottom,shape=straight,waterlogged=false]`), because the
  finalizer already computed them. That matters: it means the job file can hand deepslate fully
  specified states and the renderer never has to guess a default.
- **`.gitignore:20` ignores `runs/` and `.gitignore:29` ignores `node_modules/`.** Nothing
  ignores a render output directory yet.
- `pyproject.toml:54` declares two pytest markers, `paste` and `assets`. There is no `render`
  marker; D13 puts it in step 4, where Python first calls the renderer.

### What the spike was proved against before this plan was written

Every claim below was run on this machine (Node 22.23.2, `xvfb-run -a`) against deepslate 0.27.1,
gl 8.1.6 and pngjs, with the real asset cache for drop 26.2 and the real finalized hut. They are
the constraints the design is built on, and each one is a trap the implementer would otherwise
hit:

1. **`gl.canvas` does not exist.** deepslate's `Renderer` constructor calls
   `this.getPerspective()`, and that method reads `this.gl.canvas.clientWidth`
   (`lib/render/Renderer.js`). A headless-gl context has `drawingBufferWidth` and
   `drawingBufferHeight` and no `canvas` property at all (`'canvas' in gl` is `false`). So the
   base camera throws a `TypeError` before anything renders, and an orthographic override is not
   an improvement in this step, it is the only way the constructor survives. See Deviations.
2. **The override is called before the subclass exists.** `getPerspective()` runs inside the base
   constructor, before any subclass field is initialized, so it must tolerate its own
   configuration being undefined and the projection must be recomputed afterwards. deepslate
   already exposes the way to do that: `setViewport()` re-reads `getPerspective()`.
3. **Node has no `ImageData`.** `typeof ImageData` is `undefined` on Node 22.
   `new TextureAtlas(img, idMap)` only reads `img.width`, `img.height` and `img.data`, so a plain
   object works at runtime and needs one cast at the type level.
4. **`TextureAtlas.fromBlobs()` is unusable.** It calls `document.createElement('canvas')` and
   `createImageBitmap`. The atlas has to be assembled by hand from pngjs-decoded textures, and
   `TextureAtlas` throws unless both dimensions are powers of two.
5. **In drop 26.2 a model's `textures` values are not always strings.** `glass_pane_post.json`
   reads `{"pane": {"force_translucent": true, "sprite": "minecraft:block/glass"}}`. deepslate
   handles both forms, but a loader that collects only string values silently misses those
   sprites and the block renders with the missing-texture checker. This was observed: the first
   spike drew a magenta glass pane until the loader read `.sprite`.
6. **The light is baked into deepslate's shader.** Its vertex shader computes
   `vLighting = normal.y * 0.2 + abs(normal.z) * 0.1 + 0.8`. There is no light position or
   direction to set. See Deviations.
7. **gl 8.1.6's prebuilt binary does not link Mesa.** `ldd node_modules/gl/build/Release/webgl.node`
   lists `libX11`, `libXext`, `libxcb`, `libXau`, `libXdmcp`, `libstdc++`, `libm`, `libgcc_s`,
   `libc` and nothing else: ANGLE is statically bundled, which is why the context reports renderer
   `ANGLE`. What CI needs is an X display, not a GL stack. See Deviations.
8. **Node 22.23.2 runs TypeScript directly** (type stripping is unflagged from 22.18), and
   `node --test` with no arguments discovers and runs `*.test.ts`. Both were run and pass.
9. **The render is deterministic and fast.** Two separate processes rendering the same job
   produced byte-identical PNGs (`sha256` equal). The hut renders in 48 ms, and the whole process
   including startup and `xvfb-run` takes about 0.35 s. A 512 by 512 PNG of the hut is about
   160 KB, inside D1's 500 KB per image.
10. **The hut needs seven textures and a 64 by 64 atlas**, and every one of its 18 palette entries
    resolves to a drawable model: nothing in it is unrendered.

## End state

- `renderer/` is a private Node package pinned to Node 22 (`.nvmrc`, `engines`, `engine-strict`),
  depending on exactly `deepslate` 0.27.1, `gl` 8.1.6 and `pngjs`, with `typescript` and
  `@types/node` as the only dev dependencies. `renderer/package-lock.json` is committed and
  `npm ci` is the install.
- `renderer/src/context.ts` is the only file in the repository that imports `gl`, and it exports
  exactly one function that makes a context plus one that destroys it. A test asserts that no
  other source file imports `gl`, so a Playwright swap stays a one-file change (D6).
- `renderer/src/resources.ts` turns an assets root and a list of block states into a deepslate
  `Resources`: blockstate definitions, flattened models, a hand-built power-of-two texture atlas,
  and block flags derived from the model geometry. It reads the cache and writes nothing.
- `renderer/src/view.ts` holds the orthographic camera: a `StructureRenderer` subclass that
  replaces the perspective projection, and the view matrix for an isometric view at 30 degrees
  elevation and a named azimuth.
- `renderer/src/headless.ts` is the entry. It reads a job file, renders each view in it, writes
  one PNG per view, and prints a JSON result on stdout with per-view facts.
- `renderer/fixtures/hut_iso_045.job.json` is a committed job file for `fixtures/hut.py`: the
  assets root, the output directory, and one view carrying its palette and its 222 block
  positions. No production Python code produced it and none reads it; it is what stands in for
  the job writer until step 4.
- `xvfb-run -a npm run render -- fixtures/hut_iso_045.job.json` writes `renderer/out/iso_045.png`,
  a 512 by 512 textured isometric picture of the hut on a flat `#dde4ea` background, and prints a
  one-line JSON result.
- `xvfb-run -a npm test` proves the D13 properties on the Node side: the file exists, it is within
  the pixel and byte budget, it is not blank, its background is exactly `#dde4ea`, every palette
  entry drew, and the same job rendered twice in one process is byte-identical. Without the asset
  cache the tests skip with a message naming `uv run baumeister assets fetch`, unless
  `BAUMEISTER_REQUIRE_ASSETS` is set, in which case they fail, exactly as the Python assets lane
  behaves.
- `npm run check` (`tsc --noEmit`) is clean in strict mode.
- `.github/workflows/ci.yml` has a third job, `render`, running beside `test` and `assets` on
  every push to `main` and every pull request. It restores the asset cache for the pinned drop,
  fetches, installs `xvfb`, installs Node from `renderer/.nvmrc`, runs `npm ci`, `npm run check`
  and `npm test`, and uploads `renderer/out/iso_045.png` as a build artifact so the picture CI
  drew can be opened.
- `.gitignore` ignores `renderer/out/`. No PNG and no vanilla asset is committed.
- `paste.yml` is unchanged. `src/baumeister/`, `tests/` and `fixtures/` are unchanged. No Python
  code is added, changed or deleted by this step.

## Not doing

- **The view grammar, the job writer, `views.json`, slicing, levels, the flat projections and the
  magenta placeholder.** Steps 3 and 4 own them, the launch note names them, and building any of
  them here would collide with step 3's write set.
- **Python calling the renderer.** No `render` pytest marker, no subprocess, no environment
  variable to find the package. D6's discovery rule (one environment variable, then a path
  relative to the package) is step 5's problem, when `build` first renders.
- **Evaluating Playwright.** The ledger pre-check settled D6 in headless-gl's favour. The seam
  exists so the question can be reopened cheaply; it is not reopened here.
- **The full camera set and the image budget rule.** One view, one azimuth, one fixed image size.
  D8's table and the "longest side under 2000 px with a floor of eight pixels per block" sizing
  are step 4's.
- **A generated `blocks.json` of vanilla block flags.** The opacity heuristic below is enough for
  the hut and honest about what it is. If the coverage sheet in step 8 shows it failing, that is
  when it gets replaced.
- **Touching `paste.yml`, the `test` job or the `assets` job.** Stated in the launch note and, for
  the two jobs, needed so a red render job can never be confused with a red fast lane.
- **A linter for the Node package.** `tsc --noEmit` in strict mode is the gate. ESLint is a
  dependency and a config file that would earn its place when the package is larger than five
  files.
- **Updating the step 2 row in `docs/work/p2.md`.** The landing convention fills in status, run
  slug and commit after the step lands, and the squashed sha is not knowable from inside the run.
  It is in Manual test steps.

## Approach

The job file is the seam, and everything else follows from keeping it thin.

**The seam.** D11 already settled that Python writes a job and Node reads it, and that Node knows
nothing about levels or sections. The spike honours that even though Python is not involved yet:
the renderer's only input is a JSON document, its only outputs are PNG files and a JSON result on
stdout, and nothing in `renderer/` knows what a schematic is, what a level is, or where the cache
lives beyond the path the job hands it. The committed fixture job is therefore not a shortcut; it
is the contract, written by hand once so that step 4 has something to write against. The schema
here is deliberately the smallest thing that carries one view (`schema`, `assets_root`, `drop`,
`out_dir`, and a `views` array of name, camera, size, palette, blocks), and step 4 owns widening
it. The one rule that must survive: **a view's grid arrives already clipped, as a palette plus
positions**, because that is what keeps clipping in Python where `query` and the flat projections
can share it.

**The modules.** D11 names three and the spike lands them plus the context seam:

| Module | What it owns | Why it is its own file |
|---|---|---|
| `src/context.ts` | Making and destroying a GL context | D6: one function, so a Playwright swap is a one-file change. A test enforces that nothing else imports `gl` |
| `src/resources.ts` | Cache directory to deepslate `Resources` | The studio will reuse it in a browser, where the context is a canvas and the files come over HTTP; it must not know about `gl` or the filesystem layout beyond the assets root |
| `src/view.ts` | The orthographic projection and the camera matrices | The studio will reuse it; it touches no file and no context |
| `src/headless.ts` | The entry: read the job, drive the render, encode PNGs, print the result | The only module that does I/O and the only one the CLI runs |
| `src/job.ts` | The job and result types | Types only, so the shape of the contract is readable in one place |

The rule that keeps this honest: `resources.ts` and `view.ts` import nothing from `node:fs` except
what the loader needs to read the cache, and never import `gl` or `pngjs`. If the diff starts
threading a `WebGLRenderingContext` through the loader, it has gone wrong.

**TypeScript without a build step.** The package is TypeScript, checked by `tsc --noEmit` in strict
mode, and run directly by Node's type stripping. There is no `dist/`, no bundler and no build
command, so the thing CI runs is the thing in the repository. This was verified on Node 22.23.2,
and the `engines` floor of 22.18 is exactly the version that made it possible.

**The resource loader.** deepslate's `Resources` is five small interfaces. Four are mechanical
(read a blockstate JSON, read a model JSON and `flatten()` it against the provider, look a
texture up in the atlas, report the atlas pixel size). The fifth, `getBlockFlags`, has no source
in the vanilla assets: the web tools that use deepslate ship a generated table. The spike derives
it instead, from geometry: resolve the model's element list up the `parent` chain, and call a
block opaque when it is a single element from `[0,0,0]` to `[16,16,16]` with all six faces. That
is right for cobblestone and oak planks and right-by-omission for stairs, fences, panes and doors,
which is the whole hut. It is wrong for glass (a full cube that should be semi-transparent), and
that wrongness is invisible until a build has two glass blocks side by side, which the coverage
sheet in step 8 will show. The property providers return `null`, because the job carries complete
property sets read out of `final.schem`.

**The atlas.** Built by hand: collect every sprite the job's palette can reach (reading both the
string and the `{sprite}` forms), lay them out on a power-of-two grid of 16 by 16 tiles with slot
zero reserved for deepslate's black-and-magenta missing-texture checker, and hand the result to
`new TextureAtlas(...)`. Animated textures are taller than they are wide; the loader takes the top
frame. Only the sprites the job needs are loaded, so the hut's atlas is 64 by 64 rather than
something that carries all 1269 block textures.

**The camera.** One class, `OrthographicStructureRenderer`, overriding `getPerspective()`. The
invariant it exists to keep is D7's: the horizontal and vertical half-extents are equal and the
viewport is square, so one block is the same size everywhere in the image. The extent is fit by
projecting the eight corners of the structure's bounding box through the rotation and taking the
larger half-extent plus half a block of margin, which was verified to frame the hut with a small
even border on all four sides.

**Testing sits in the package.** Node's built-in test runner, no framework. The properties are
D13's, run against the committed fixture rather than against a golden PNG.

## Deviations from the decisions doc

- **D14, Mesa.** D14 says CI "installs Node with Mesa and `xvfb-run`". The render job installs
  `xvfb` and no GL stack. `ldd` on gl 8.1.6's prebuilt `webgl.node` shows it links only X11 client
  libraries and libstdc++: ANGLE is statically bundled, which is why the context reports its
  renderer as `ANGLE` rather than as a Mesa driver. Installing Mesa would be cargo. If a runner
  ever fails to create a context, the first thing to try is `libgl1 libglx-mesa0`, and that note
  is in Migration notes rather than in the workflow.
- **D14, what the render lane is.** D14 says `ci.yml` "runs the assets and render lanes". In this
  step the render lane is the Node package's own `npm test`, not a pytest marker, because Python
  does not call the renderer yet (the launch note) and D13 puts the `render` marker in step 4.
  The job is named `render` and step 4 adds the pytest lane to it.
- **D7 and the work order's step boundary, the orthographic subclass.** The work order assigns
  "the orthographic subclass of deepslate's renderer" to step 4. The spike lands it, because
  deepslate's base `Renderer` constructor calls `getPerspective()`, which dereferences
  `this.gl.canvas.clientWidth`, and a headless-gl context has no `canvas` property: without an
  override the renderer throws before drawing anything. The alternative, faking a canvas object so
  the perspective path survives, is throwaway code that produces a picture whose name (`iso_045`,
  which D7 defines as orthographic) would be a lie. What stays in step 4 is the fixed camera set,
  the four azimuths, `top`, the clip-aware cameras and the name grammar. The spike lands one
  camera for one azimuth.
- **The ledger's light direction.** The ledger rules "one fixed light direction, high and from the
  image's upper left, so two builds compare view for view". deepslate computes lighting inside its
  own vertex shader as a function of the face normal
  (`normal.y * 0.2 + abs(normal.z) * 0.1 + 0.8`), with no light vector to set. The renders get one
  fixed shading rule, identical for every view, every build and every machine, which is the
  property the ruling was after. The literal direction would mean replacing deepslate's shader,
  which is not spike work and would be its own decision.
- **The ledger's "CI produces the same PNG".** Taken as the launch note reads it: the same named
  view of the same fixture renders successfully on both machines. CI compares nothing against a
  committed image. It uploads its PNG as an artifact instead, so the two can be looked at side by
  side by a human who wants to.
- **D9, the `unrendered` list.** The launch note excludes the magenta placeholder from this step,
  and no placeholder is drawn. The result JSON does carry an `unrendered` array of block names
  whose blockstate is missing or whose variant set is empty, because it is how the test asserts
  that every one of the hut's 18 palette entries actually drew, and a spike that could not tell
  the difference between a rendered wall and a missing one would prove nothing. Drawing the
  placeholder cube and listing counts in `views.json` stay in step 4.

## Decisions made during planning

This plan was written non-interactively. These calls were made on the user's behalf.

- **D-P1: TypeScript source, no build step.** The package is `.ts`, checked with `tsc --noEmit`
  under `strict`, and executed by Node's type stripping (`node src/headless.ts`). No `dist/`, no
  bundler, no `prepare` script. It matches the house standard of a type checker in the validation
  lane, it keeps the studio's future reuse of `resources.ts` and `view.ts` painless, and it means
  the file CI runs is the file in the repository. The cost is an `engines` floor of Node 22.18,
  which is well inside the 22 LTS pin the ledger set.
- **D-P2: `lib: ["es2023", "dom"]` and a local `types/gl.d.ts`.** deepslate's public types speak
  `WebGLRenderingContext` and `ImageData`, so the DOM library has to be on. `@types/gl` exists but
  is stuck at 6.x while the dependency is 8.1.6, so the package declares the three-line module
  shape it actually uses instead of pulling in a stale package.
- **D-P3: the npm scripts embed `xvfb-run -a`, and a null context throws a message naming it.**
  The ledger says every local and CI invocation goes through `xvfb-run`; embedding it in
  `npm test` and `npm run render` makes that a property of the package rather than a thing to
  remember. `createRenderContext` still throws `no GL context: run this under "xvfb-run -a"` when
  `gl` returns null, because that is the exact failure the pre-check found and the message should
  say what to do about it. This ties the package to Linux, which is correct for P2: end-user
  distribution is a P4 `init` question.
- **D-P4: the job's `assets_root` expands a leading `~/`.** The committed fixture job says
  `~/.cache/baumeister/26.2/assets/minecraft`, which is valid on this machine and on a GitHub
  runner, and Python will later write an absolute path that the same code passes through
  untouched. The alternative, having Node work out where the cache lives, would duplicate
  `cache_root()` (`src/baumeister/assets/cache.py:133`) in a second language and put drop
  knowledge on the wrong side of the seam.
- **D-P5: `assets_root` points at the directory holding `blockstates/`, `models/` and
  `textures/`**, that is `<cache>/assets/minecraft`, not the cache root. The loader joins one
  path segment and an identifier path onto it and nothing else.
- **D-P6: the fixture job is generated once and committed; no generator script is committed.**
  The command is in Manual test steps and the job file carries a `source` field naming
  `fixtures/hut.py` and the seed. Keeping a generator would be step 4's job writer written early,
  in the wrong place, twice.
- **D-P7: a fixed 512 by 512 image, with the orthographic extent fit to the projected bounding
  box plus half a block.** One constant instead of D8's budget rule, which needs the view grammar
  to mean anything. It keeps the "not blank" and background-fraction assertions stable, and the
  hut comes out at about 160 KB, well inside D1's 500 KB.
- **D-P8: block flags come from the model geometry, not from a generated table.** Described in
  Approach. The limitation (full-cube translucent blocks such as glass read as opaque) is recorded
  here rather than worked around, because the coverage sheet in step 8 is the thing that should
  decide what replaces it.
- **D-P9: the property providers return `null`.** The job carries complete property sets because
  `final.schem` holds the finalized states. A loader that invented defaults would paper over a
  job file that was missing a property, and a stair with no `shape` matches no variant and draws
  nothing, which is exactly the failure the `unrendered` list should surface.
- **D-P10: tests are `node --test`, no framework.** Verified to discover `*.test.ts` on Node
  22.23.2. The package's dependency list stays at three runtime and two dev.
- **D-P11: the render CI job restores the asset cache and never saves it.** The `assets` job owns
  the entry. There is no `needs:` between them, so the two run in parallel and a slow assets job
  never delays the render signal; on a cold cache the render job downloads the jar itself once,
  which costs about 25 MB and avoids two jobs racing to reserve the same cache key.
- **D-P12: `renderer/.npmrc` sets `engine-strict=true`,** so the Node pin fails an install on the
  wrong major instead of being advisory.
- **D-P13: `pngjs` is pinned to `^7`, `deepslate` to `0.27.1` exactly, `gl` to `8.1.6` exactly.**
  The launch note names the latter two versions; they are the ones the pre-check and this plan's
  spike ran against, and a native addon and a renderer are not things to let float in the step
  whose whole job is to prove they work.

## Phase 1: The Node package renders one view from a job file

Everything under `renderer/`, plus the one `.gitignore` line for its output directory. It comes
first because the CI job in phase 2 has nothing to run until the package exists, and because
everything the step is actually trying to prove is here.

### Changes

#### The package

**File**: `renderer/package.json`
**Change**: new. Private, ESM, pinned.

```json
{
  "name": "@baumeister/renderer",
  "version": "0.1.0",
  "private": true,
  "type": "module",
  "engines": { "node": ">=22.18.0 <23" },
  "scripts": {
    "check": "tsc --noEmit",
    "test": "xvfb-run -a node --test",
    "render": "xvfb-run -a node src/headless.ts"
  },
  "dependencies": {
    "deepslate": "0.27.1",
    "gl": "8.1.6",
    "pngjs": "^7.0.0"
  },
  "devDependencies": {
    "@types/node": "^22",
    "@types/pngjs": "^6",
    "typescript": "^5"
  }
}
```

**File**: `renderer/.nvmrc`
**Change**: new, one line: `22`.

**File**: `renderer/.npmrc`
**Change**: new, one line: `engine-strict=true`.

**File**: `renderer/package-lock.json`
**Change**: new, committed, produced by `npm install` and used by `npm ci`.

**File**: `renderer/tsconfig.json`
**Change**: new. The two settings that carry decisions are `lib` (the DOM library is on because
deepslate's types need it) and `allowImportingTsExtensions` with `noEmit` (source files import
each other by their real `.ts` names, which is what Node's type stripping resolves).

```json
{
  "compilerOptions": {
    "target": "es2023",
    "module": "nodenext",
    "moduleResolution": "nodenext",
    "lib": ["es2023", "dom"],
    "types": ["node"],
    "strict": true,
    "noEmit": true,
    "allowImportingTsExtensions": true,
    "verbatimModuleSyntax": true,
    "skipLibCheck": true
  },
  "include": ["src", "test", "types"]
}
```

**File**: `renderer/types/gl.d.ts`
**Change**: new. The dependency ships no types and `@types/gl` is two majors behind.

```ts
declare module 'gl' {
  export type StackGLContext = WebGLRenderingContext & {
    getExtension(name: 'STACKGL_destroy_context'): { destroy(): void } | null
  }
  export default function createContext(
    width: number,
    height: number,
    options?: { preserveDrawingBuffer?: boolean },
  ): StackGLContext | null
}
```

**File**: `renderer/README.md`
**Change**: new. What the package is, the one command that renders the fixture, why every
invocation goes through `xvfb-run`, and the sentence that this is a spike whose job schema step 4
replaces. No em dashes.

#### The job contract

**File**: `renderer/src/job.ts`
**Change**: new. Types only. This is the shape of the seam, and it is the part of the spike step 4
inherits.

```ts
export type Job = {
  schema: 1
  assets_root: string
  drop: string
  out_dir: string
  source?: string
  views: JobView[]
}

export type JobView = {
  name: string
  camera: { kind: 'iso'; azimuth: number; elevation: number }
  size: [number, number, number]
  palette: string[]
  blocks: [number, number, number, number][]
}

export type ViewResult = {
  name: string
  file: string
  pixels: [number, number]
  bytes: number
  ms: number
  unrendered: string[]
}

export type JobResult = {
  schema: 1
  renderer: string
  deepslate: string
  drop: string
  views: ViewResult[]
}
```

A `blocks` row is `[x, y, z, paletteIndex]`. The grid arrives already clipped and air is already
absent: Node never decides what is in a view.

#### The GL seam

**File**: `renderer/src/context.ts`
**Change**: new. The only file in the repository that imports `gl` (D6).

```ts
import createContext from 'gl'
import type { StackGLContext } from 'gl'

export function createRenderContext(width: number, height: number): StackGLContext {
  const gl = createContext(width, height, { preserveDrawingBuffer: true })
  if (gl === null) {
    throw new Error('no GL context: run this under "xvfb-run -a"')
  }
  return gl
}

export function destroyRenderContext(gl: StackGLContext): void {
  gl.getExtension('STACKGL_destroy_context')?.destroy()
}
```

#### The resource loader

**File**: `renderer/src/resources.ts`
**Change**: new. One exported function, `loadResources(assetsRoot, states)`, returning the
deepslate `Resources` plus the names that could not be drawn. It reads the cache and writes
nothing.

The four things that carry decisions:

```ts
export type LoadedResources = { resources: Resources; unrendered: string[] }

const spriteOf = (value: unknown): string | undefined =>
  typeof value === 'string' ? value : (value as { sprite?: string } | null)?.sprite
```

`spriteOf` is the trap from Current state 5: in drop 26.2 a model's `textures` entry is either a
string or `{ "force_translucent": true, "sprite": "minecraft:block/glass" }`, and a loader that
reads only strings draws glass as the missing-texture checker.

```ts
const isFullCube = (elements: ModelElement[]): boolean =>
  elements.length === 1 &&
  String(elements[0].from) === '0,0,0' &&
  String(elements[0].to) === '16,16,16' &&
  Object.keys(elements[0].faces ?? {}).length === 6
```

is the whole of `getBlockFlags`: opaque when the resolved model is one full cube with six faces,
otherwise not. `getBlockProperties` and `getDefaultBlockProperties` return `null` (D-P9).

The atlas is assembled rather than loaded: slot zero is deepslate's black-and-magenta checker,
the grid side is `upperPowerOfTwo(ceil(sqrt(spriteCount + 1)))` tiles of 16 pixels because
`TextureAtlas` rejects a non-power-of-two image, sprites are sorted by id so the layout is
deterministic, and a texture taller than it is wide (an animation strip) contributes its top
frame. Models are read raw for the element chain and the sprite chain, and through
`BlockModel.fromJson(...)` plus `.flatten(resources)` for drawing.

A palette entry lands in `unrendered` when its blockstate file is missing or when
`getModelVariants(props)` returns nothing. Nothing magenta is drawn for it (see Deviations).

#### The camera

**File**: `renderer/src/view.ts`
**Change**: new. The orthographic subclass and the isometric view matrix. No filesystem, no `gl`
import.

```ts
export class OrthographicStructureRenderer extends StructureRenderer {
  private frame: { half: number; near: number; far: number } | null = null

  protected getPerspective(): mat4 {
    if (this.frame === null) return mat4.create()
    const m = mat4.create()
    const { half, near, far } = this.frame
    mat4.ortho(m, -half, half, -half, half, near, far)
    return m
  }

  setFrame(frame: { half: number; near: number; far: number }): void {
    this.frame = frame
    this.setViewport(0, 0, this.gl.drawingBufferWidth, this.gl.drawingBufferHeight)
  }
}
```

The `null` guard is not defensive noise: deepslate's base constructor calls `getPerspective()`
before any subclass field exists (Current state 2), so the first call must survive and
`setFrame` is what recomputes the projection afterwards through deepslate's own `setViewport`.

One half-extent for both axes on a square viewport is D7's promise that a block is the same size
everywhere in the image. The extent comes from the bounding box, not from a bounding sphere, so
the build fills the frame:

```ts
export function frameFor(size: Size, camera: Camera): number {
  // project the eight corners of the box through the rotation, take the larger
  // half-extent, add half a block of margin
}
```

The isometric view matrix is a translation back along z, then `rotateX(elevation)`, then
`rotateY(-azimuth)`, then a translation by minus half the size, so the structure's centre sits on
the camera axis.

#### The entry

**File**: `renderer/src/headless.ts`
**Change**: new. Reads the job, renders every view in it, writes the PNGs, prints the result.
Exports `renderJob(job, options)` so the test can call it without a subprocess, and runs the CLI
when it is the entry module.

The render of one view, in order: build the `Structure` from the palette and the block rows,
`loadResources`, `createRenderContext(512, 512)`, construct the renderer with
`{ useInvisibleBlockBuffer: false }` (otherwise deepslate builds its debug marker cubes for every
empty cell), `setFrame`, clear to `#dde4ea` with `clearColor`, `drawStructure(viewMatrix)`,
`finish()`, `readPixels`, flip the rows (GL reads bottom-up, PNG is top-down), encode with
`pngjs`, `destroyRenderContext`.

The background constant lives here, once:

```ts
export const BACKGROUND = { r: 0xdd, g: 0xe4, b: 0xea } as const
```

The output path is the view's name plus `.png` inside `outDir`, resolved from the job's `out_dir`
against the current working directory when relative. `assets_root` beginning with `~/` expands to
the home directory (D-P4).

#### The fixture job

**File**: `renderer/fixtures/hut_iso_045.job.json`
**Change**: new. Generated once from a finalized `fixtures/hut.py` by the command in Manual test
steps, then committed. About 11 KB: an 18-entry palette of fully specified block states and 222
`[x, y, z, i]` rows, one per line.

```json
{
  "schema": 1,
  "source": "fixtures/hut.py, seed 1, drop 26.2",
  "assets_root": "~/.cache/baumeister/26.2/assets/minecraft",
  "drop": "26.2",
  "out_dir": "out",
  "views": [
    {
      "name": "iso_045",
      "camera": { "kind": "iso", "azimuth": 45, "elevation": 30 },
      "size": [9, 5, 10],
      "palette": ["minecraft:cobblestone", "minecraft:oak_planks", "..."],
      "blocks": [[0, 0, 0, 1], [1, 0, 0, 1], "..."]
    }
  ]
}
```

#### The tests

**File**: `renderer/test/render.test.ts`
**Change**: new. D13's properties against the committed fixture, into a temporary output
directory. When the assets root in the job does not exist, every test skips with a message naming
`uv run baumeister assets fetch`, unless `BAUMEISTER_REQUIRE_ASSETS` is set, in which case they
fail: the same rule `tests/conftest.py` applies to the Python assets lane, so a CI job cannot go
green by skipping.

The seven assertions:

1. the render writes `iso_045.png`, and it is 512 by 512
2. it is under 500 KB (D1's per-image budget)
3. it is not blank: the background covers less than 95 per cent of the image and more than
   10 per cent of it, and the image has more than 32 distinct colours
4. the corner pixel is exactly `221, 228, 234`, the flat `#dde4ea` the ledger fixed
5. `result.views[0].unrendered` is empty: all 18 of the hut's palette entries drew
6. the same job rendered twice in one process produces byte-identical files (D13's determinism,
   scoped to one machine)
7. exactly one file under `src/` imports `gl`, and it is `src/context.ts` (D6's seam, and the
   review dimension that goes with it)

#### The ignore

**File**: `.gitignore`
**Change**: one line, `renderer/out/`, under the existing Node section. No rendered PNG is ever
committed.

### Success criteria

Automated:

- [x] `cd renderer && npm ci` succeeds on Node 22, and `node_modules/gl/build/Release/webgl.node`
      exists (the prebuilt binary, not a source build)
- [x] `cd renderer && npm run check` reports no error
- [x] `cd renderer && npm test` passes with 7 tests and 0 skipped on this machine
- [x] `cd renderer && npm run render -- fixtures/hut_iso_045.job.json` exits 0, writes
      `renderer/out/iso_045.png`, and prints one line of JSON whose `views[0].unrendered` is `[]`
- [x] `file renderer/out/iso_045.png` reports `PNG image data, 512 x 512`
- [x] `grep -rl "from 'gl'" renderer/src renderer/test` prints exactly
      `renderer/src/context.ts`
- [x] Rendering the fixture twice into two directories and comparing with `sha256sum` gives one
      digest
- [x] `git status --porcelain renderer/out` is empty (the output directory is ignored)
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright` and
      `uv run pytest -m "not paste and not assets"` are all exactly as green as before this
      phase: no Python file changed
- [x] With the cache moved aside
      (`BAUMEISTER_CACHE_DIR=$(mktemp -d)` is a Python-side variable, so instead point the fixture
      job's assets root at a missing directory with `npm test` and no
      `BAUMEISTER_REQUIRE_ASSETS`), the tests skip with the message naming
      `uv run baumeister assets fetch` and exit 0

Manual:

- [ ] Open `renderer/out/iso_045.png`. It is the hut seen from the south east, 30 degrees up:
      cobblestone walls with mossy blocks scattered through them, an oak plank roof with a stepped
      stair edge, the porch fence rail at the right, all on a flat pale blue-grey background with
      no transparency and no grid lines

### Missions

- M1 · The Node renderer package
  class: specified · deterministic
  taste: med · difficulty: med
  writes: renderer/**, .gitignore
  pattern: this plan's Phase 1 snippets (there is no Node prior art in this repository);
  src/baumeister/assets/cache.py for how a value over a directory reads here;
  tests/conftest.py for the skip-or-fail rule the render tests mirror
  forbid: src/**, tests/**, fixtures/**, .github/**, docs/**, pyproject.toml;
  no runtime dependency beyond deepslate, gl and pngjs; no `import ... from 'gl'` outside
  src/context.ts; no committed PNG and no committed vanilla asset; no view-name parsing, no
  slicing, no level detection, no second camera, no magenta placeholder cube, no views.json; no
  build step and no dist/
  stop: Phase 1 Automated criteria
  depends on: none

## Phase 2: The render job in ci.yml

The half of the done-condition that says "and in CI". It comes second because it has nothing to
run until the package exists, and it leaves the two existing jobs untouched so a red render check
can never be mistaken for a red fast lane.

### Changes

#### The workflow

**File**: `.github/workflows/ci.yml`
**Change**: the `test` and `assets` jobs are untouched. A third job, `render`, is added below
them. The drop is read from the pin, never written into the workflow (ADR-015), and the Node
version is read from `renderer/.nvmrc`, never written into the workflow (the ledger's Node pin
ruling).

```yaml
  render:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    env:
      NO_COLOR: "1"
      TERM: dumb
      COLUMNS: "200"
      BAUMEISTER_REQUIRE_ASSETS: "1"
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v5
        with:
          enable-cache: true
      - run: uv python install
      - run: uv sync --locked
      - name: Resolve the pinned drop and the cache key
        run: |
          drop=$(uv run python -c 'from baumeister.drop import DROP; print(DROP)')
          echo "BAUMEISTER_DROP=$drop" >> "$GITHUB_ENV"
          echo "ASSETS_CACHE_KEY=baumeister-assets-$drop-${{ hashFiles('src/baumeister/drop.py', 'src/baumeister/assets/**') }}" >> "$GITHUB_ENV"
      - name: Restore the extracted vanilla assets for the drop
        uses: actions/cache/restore@v4
        with:
          path: ~/.cache/baumeister/${{ env.BAUMEISTER_DROP }}
          key: ${{ env.ASSETS_CACHE_KEY }}
      - run: uv run baumeister assets fetch
      - name: Install a virtual X display for headless-gl
        run: |
          sudo apt-get update
          sudo apt-get install -y --no-install-recommends xvfb
      - uses: actions/setup-node@v4
        with:
          node-version-file: renderer/.nvmrc
          cache: npm
          cache-dependency-path: renderer/package-lock.json
      - run: npm ci
        working-directory: renderer
      - run: npm run check
        working-directory: renderer
      - run: npm test
        working-directory: renderer
      - run: npm run render -- fixtures/hut_iso_045.job.json
        working-directory: renderer
      - uses: actions/upload-artifact@v4
        with:
          name: iso_045
          path: renderer/out/iso_045.png
          if-no-files-found: error
```

Five things carry decisions and should not be simplified away:

- **`BAUMEISTER_REQUIRE_ASSETS: "1"`** is what makes a green check mean the renderer ran. Without
  it, a job whose cache restore quietly failed would report skips and pass.
- **The cache is restored and never saved.** The `assets` job owns the entry, so there is no race
  to reserve the same key and no `needs:` serializing the two. On a cold cache this job fetches
  the jar itself, once.
- **Only `xvfb` is installed.** gl 8.1.6's prebuilt binary statically bundles ANGLE and links no
  Mesa (see Deviations). `--no-install-recommends` keeps the install to seconds.
- **`node-version-file: renderer/.nvmrc`.** The pin lives in one file that both the workflow and a
  developer's `nvm use` read.
- **The upload step with `if-no-files-found: error`.** It is what turns "the PNG exists in CI"
  into something a human can open, and it fails the job rather than passing quietly if the render
  wrote nothing.

`paste.yml` is not touched.

### Success criteria

Automated:

- [x] `python3 -c "import yaml,pathlib; yaml.safe_load(pathlib.Path('.github/workflows/ci.yml').read_text())"`
      parses
- [x] `git diff --stat main -- .github/workflows/paste.yml` is empty
- [x] `git diff main -- .github/workflows/ci.yml` shows only added lines, all of them inside the
      new `render` job
- [x] `grep -c 'not paste and not assets' .github/workflows/ci.yml` is still 1
- [x] The job's own commands, run locally in order, reproduce the lane:
      `uv run baumeister assets fetch`, then in `renderer/`, `npm ci`, `npm run check`,
      `npm test`, `npm run render -- fixtures/hut_iso_045.job.json`

Manual:

- [ ] The draft pull request for this step shows three checks, `ci / test`, `ci / assets` and
      `ci / render`, and all three are green
- [ ] The `render` job log shows `npm ci` installing gl from a prebuilt binary (no `node-gyp`
      compile), `npm test` reporting 7 passes and 0 skips, and the render step printing its JSON
      result with an empty `unrendered`
- [ ] The `iso_045` artifact downloads and opens, and shows the same hut as the local render:
      possibly not byte-identical, which is expected and is what the ledger ruled

### Missions

- M2 · The render job in ci.yml
  class: specified · deterministic
  taste: low · difficulty: low
  writes: .github/workflows/ci.yml
  pattern: .github/workflows/ci.yml, the `assets` job (its uv setup, its drop resolution and its
  cache restore are copied verbatim)
  forbid: .github/workflows/paste.yml; the existing `test` and `assets` jobs, including their
  triggers and selectors; src/**; tests/**; renderer/**; no third-party action beyond
  actions/checkout, astral-sh/setup-uv, actions/cache, actions/setup-node and
  actions/upload-artifact; no Mesa or GL package in the apt install; no `needs:` between jobs
  stop: Phase 2 Automated criteria
  depends on: M1 (there is nothing to install or run until the package exists)

## Validation Commands

In order, fastest first. The Python lane is run first and in full even though this step changes no
Python, because "nothing moved" is the claim being made about it.

- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run pyright`
- `uv run pytest -m "not paste and not assets"` (the fast suite; seconds, no container, no
  network. It must report the same counts as on `main`)
- `BAUMEISTER_REQUIRE_ASSETS=1 uv run pytest -m assets` (a precondition, not a target: the
  renderer reads the cache this lane proves is complete. If it fails or skips, run
  `uv run baumeister assets fetch` before going further)
- `cd renderer && npm ci`
- `cd renderer && npm run check` (`tsc --noEmit`, strict)
- `cd renderer && npm test` (the seven D13 property tests; `xvfb-run` is inside the script.
  **7 passed, 0 skipped**)
- `cd renderer && npm run render -- fixtures/hut_iso_045.job.json` (writes
  `renderer/out/iso_045.png` and prints the JSON result; `unrendered` must be `[]`)
- `file renderer/out/iso_045.png` (must report `PNG image data, 512 x 512`)
- `grep -rl "from 'gl'" renderer/src renderer/test` (must print exactly `renderer/src/context.ts`)
- `python3 -c "import yaml,pathlib; yaml.safe_load(pathlib.Path('.github/workflows/ci.yml').read_text())"`
- `git diff --stat main -- .github/workflows/paste.yml` (must be empty)
- `git status --porcelain renderer/out` (must be empty)

Not run, and why:

- `uv run pytest -m paste` is omitted. This step adds no Python at all, and touches no registry,
  finalizer, schematic writer, delivery code or server fixture. The diff is `renderer/`, one line
  of `.gitignore` and one job in `ci.yml`.
- There is no `render` pytest marker to run. D13 puts it in step 4, where Python first calls the
  renderer. The render lane in this step is `npm test`.
- No production build check is configured for this repository, so there is no expensive final gate
  to run. The Node package has no build step by design (D-P1).

## Testing

The tests sit inside the package, at the seam the package exposes: `renderJob` in and PNG plus
`JobResult` out. That is deliberate. Testing the loader or the camera in isolation would pin the
internals of a spike whose internals step 4 will rearrange, while testing through `renderJob`
pins the only thing that has to keep being true: a job file goes in and a correct picture comes
out.

- **`renderer/test/render.test.ts`** is the whole suite, run by Node's built-in runner. Its seven
  assertions are listed in Phase 1 and they are D13's properties, minus the ones that need
  Python: existence, budget, not blank, the fixed background, every palette entry drawn,
  determinism on one machine, and the `gl` import seam.
- **Prior art for the skip-or-fail rule** is `tests/conftest.py`, where `populated_cache` skips
  with a message naming `uv run baumeister assets fetch` and fails instead when
  `BAUMEISTER_REQUIRE_ASSETS` is set. The Node tests read the same variable, so both lanes have
  the same rule and CI sets it once per job.
- **Prior art for a property assertion over an image** does not exist in this repository yet; the
  dominant-colour assertions D13 describes arrive with step 4's pytest lane. What the Node tests
  assert about colour is narrower and exact: the background is `#dde4ea` to the byte, and it does
  not cover the whole frame.
- **No golden PNG is committed**, here or later (D13). The determinism check compares two renders
  made in the same run, which is the only comparison that is true across machines.
- Nothing here needs tests written before the implementation. This is a spike whose stop condition
  is a picture; the tests are what stop it being a picture someone looked at once.

## Migration notes

Nothing to migrate: no data, no config, no on-disk format changes. Two things change for anyone
working in this repository after it lands:

- **A Node toolchain is now needed to run the renderer**, but not to run anything else. `uv run
  pytest`, `ruff` and `pyright` are unaffected, and a contributor who never touches `renderer/`
  never installs Node. The pin is Node 22 (`renderer/.nvmrc`), and `engine-strict` makes a wrong
  major fail the install rather than fail mysteriously later.
- **`xvfb` must be present on Linux.** It already is on this machine (the ledger records it being
  installed for the pre-check). Without it, `npm test` and `npm run render` fail at the
  `xvfb-run` invocation itself, which is a clear error.
- **If a runner ever fails to create a context**, the first thing to try is adding `libgl1` and
  `libglx-mesa0` to the apt install in the `render` job. It should not be necessary: the prebuilt
  binary links only X11 client libraries. The second thing to try, if the prebuilt binary is
  missing for the runner's Node ABI, is the build toolchain headless-gl documents
  (`libxi-dev libglu1-mesa-dev`), which turns a fast install into a slow compile and is worth a
  ledger line if it happens.

Rollback is deleting `renderer/`, the `render` job and the `.gitignore` line. Nothing else depends
on any of it yet.

## Manual test steps

1. Generate the fixture job once, before anything else in Phase 1 can be tested. Build the hut
   with a fixed seed into a scratch runs root, then read the finalized schematic and write the job
   file:

   ```bash
   uv run baumeister build fixtures/hut.py --seed 1 --runs /tmp/hutruns
   ```

   Then, with a throwaway `uv run python -` script: `read_schematic` the newest
   `/tmp/hutruns/*/final.schem`, take `s.size` as the view size, `[str(b) for b in s.palette]` as
   the palette, and `[[c.x, c.y, c.z, index[str(b)]] for c, b in s.blocks.items()]` sorted by
   `(x, y, z)` as the block rows, and write them into
   `renderer/fixtures/hut_iso_045.job.json` with the wrapper fields from Phase 1. Expect a 9 by 5
   by 10 size, an 18-entry palette and 222 block rows, about 11 KB. Do not commit the script.
2. `cd renderer && npm install` once to produce `package-lock.json`, then `npm ci` to prove the
   lockfile installs clean. Watch for gl fetching a prebuilt binary; if it starts a `node-gyp`
   compile, stop and read Migration notes.
3. `cd renderer && npm run check`. No output means clean.
4. `cd renderer && xvfb-run -a node --test` (or `npm test`, which wraps it). Seven passes, no
   skips.
5. `cd renderer && npm run render -- fixtures/hut_iso_045.job.json`. Open
   `renderer/out/iso_045.png`. You should see the hut from the south east, 30 degrees up: mossy
   cobblestone walls, an oak plank roof with a stair edge stepping around it, the porch fence at
   the right, on a flat pale background. If any block is drawn as a black-and-magenta checker, the
   loader missed a sprite: check the `{sprite}` form in `spriteOf` first.
6. Render the same job twice into two different directories and `sha256sum` both PNGs. One digest.
7. Push the branch and open a draft pull request for the CI signal (the ledger's rule for a step
   whose done-condition names CI). All three checks should appear and go green. Read the `render`
   job log for the prebuilt gl install, `7 pass`, and the JSON result line.
8. Download the `iso_045` artifact from the run and open it beside the local PNG. They should show
   the same building. They are not expected to be byte-identical, and nothing asserts that they
   are.
9. After the step lands, fill in the step 2 row of `docs/work/p2.md` with `landed`, the run slug
   and the squashed commit sha, and add a ledger line for anything the CI run taught us (a missing
   apt package, a compile instead of a prebuilt binary, a timing).

## Status notes

- 2026-09-18 Written and approved in one non-interactive pass as the plan phase of the
  `p2-s02-renderer-spike` Factory run. No question was left open. Before writing, the whole render
  path was run on this machine against deepslate 0.27.1, gl 8.1.6, pngjs and the real asset cache:
  the finalized hut rendered to a 512 by 512 textured isometric PNG in 48 ms with nothing
  unrendered, byte-identical across two processes. The ten findings that came out of that run are
  in Current state and they are what the design is built on. Thirteen calls the procedure would
  have asked about are under Decisions made during planning, and the six places this plan reads
  the decisions doc or the ledger differently from how they are written are under Deviations.
- 2026-09-18 Implemented in one non-interactive pass on `feat/p2-s02-renderer-spike`, two
  commits, one per phase. Every Automated criterion in both phases and every Validation Command
  passed on this machine: 7 Node tests with 0 skipped, `unrendered` empty, one sha256 across two
  processes and two output directories, the Python lane unmoved at 1035 passed. Four adaptations
  the code forced, all local: `src/png.ts` is a sixth module so `resources.ts` can decode
  textures without importing `pngjs`, which the Approach forbids it; `view.ts` does its own
  matrix arithmetic on `Float32Array` rather than importing `gl-matrix`, which is only a
  transitive dependency of deepslate and would have been a fourth runtime import; `context.ts`
  re-exports `StackGLContext` so `headless.ts` types its context without a second import of
  `gl`; and the camera's frame guard tests for `undefined` rather than `null`, because a class
  field is still uninitialized when deepslate's base constructor calls `getPerspective()`. The
  fixture job came out at 6.7 KB rather than the estimated 11 KB, with the predicted 9 by 5 by
  10 size, 18-entry palette and 222 block rows. Manual steps 5 and 7 through 9 are open: the
  picture has not been looked at by a human and no pull request has been opened.
