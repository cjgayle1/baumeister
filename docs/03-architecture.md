# Architecture

## Three layers

1. **Delivery.** How blocks reach a player's world. V1 ships schematic
   files. Live mode places blocks into a running world. Both are
   implementations of one delivery interface, and every build records its
   placements as an ordered event stream so playback and live mode never
   need a retrofit.
2. **Representation.** What a building is as data: a sparse 3D grid of
   coordinates to block states, plus a manifest. Everything above the grid
   compiles down to it.
3. **Generation.** A coding agent writing Python blueprints against the
   building API inside its own loop, steered by a skill. Baumeister owns no
   part of the loop itself.

Keeping the layers separate is what makes the studio and live mode cheap:
they are new consumers of the grid and new implementations of delivery, not
changes to generation.

## The pipeline

```
prompt (typed into Claude Code or OpenCode)
  │
  ▼
agent reads the skill, picks a palette from style data, plans, writes
blueprints/<slug>.py against the building API
  │
  ▼
baumeister build blueprints/<slug>.py
  ├─ executes the blueprint ──▶ sparse grid + placement events
  ├─ state finalizer ─────────▶ fences, walls, panes, stairs, doors resolved
  ├─ exporter ────────────────▶ final.schem (Sponge v3, current DataVersion)
  ├─ renderer ────────────────▶ one PNG per view + views.json (labels, stats)
  └─ manifest ────────────────▶ runs/<slug>/manifest.json
  │
  ▼
agent reads the PNGs, runs baumeister query for plans and lint,
critiques, edits the blueprint, rebuilds ... until the finish checklist holds
```

Every run writes a self-contained directory:

```
runs/<timestamp>-<slug>/
  manifest.json       prompt, style, seed, api version, game DataVersion,
                      harness, parent run (for remixes), iteration list
  prompt.txt
  iter_01/
    blueprint.py      the source that produced this iteration, byte for byte
    renders/          iso_045.png, ..., top.png, cut_y04.png, sec_z05_s.png
                      job.json, the exact input that drew them
    views.json        per-view file, camera, clip, pixel size and cell count,
                      plus dimensions, block counts, top materials, levels,
                      what could not be drawn and what the render cost
    lint.json         the nine checks with their counts, units and first
                      locations, and the share of the build placed raw
  final.schem
  events.jsonl        ordered placement events for playback and live mode
  marks.json          the owner's marks from Studio, when there are any
```

`build` writes one iteration, `iter_01/`, and the manifest's iteration list
gets its one row. A second iteration waits for P4; the layout is fixed now
so no run written from here on is migrated later. `docs/12-rendering.md`
says what goes in it and why.

The manifest schema is versioned from day one. The studio indexes it; it
never needs to parse blueprints to know what a run is.

`baumeister ui serve` reads the Studio index and serves build files from
the indexed run directories. Marks are saved in the run's `marks.json`.
Pairwise picks go in `picks.json` under the Studio data directory.

## Components

### Block registry

Every block and block state in the target drop, loaded from a derived table
generated per drop from Mojang's data generator and committed under the
package (ADR-023), with its properties, default state, and shape family.
The finalizer, renderer, exporter, and lint all consult it. It is the one
place the game version touches the code.

### Grid and placement events

A sparse map of `(x, y, z)` to block state. Buildings are mostly air. Every
write also appends an ordered placement event, so a build is both a grid and
a replayable sequence.

### Palette tiers

The registry is partitioned into tiers. An **architectural core** of sixty
to eighty blocks is the agent's default vocabulary. An **extended decor**
tier of roughly a hundred and fifty (lanterns, candles, pots, banners, trim
uses of trapdoors and buttons) is available by name. Everything else is off
by default and reachable through the escape hatch. Per-style palettes are
weighted tables per building part, stored as data, drawing on core and
decor alike; a style never names a block in no tier. Tier boundaries are a
tunable knob and a standing experiment. See `04-building-api.md`.

### Building API

Parameterized primitives, named techniques, material sets, and a raw
escape hatch, all plain Python. Detailed in `04-building-api.md`.

### State finalizer

After a blueprint runs, a pass over the grid computes every connection and
shape state: which sides a fence, wall, pane, or bar connects on, whether a
wall has a center post, whether a stair is a straight, inner, or outer
corner, which half of a door is upper and which way the hinge goes. Nothing
downstream fixes these, so the finalizer runs before both export and render,
and both read the same finalized grid.

### Exporter

Sponge Schematic v3, written by Baumeister over an NBT library, tagged with
the current DataVersion. Axiom `.bp` is a later addition for the thumbnail
and metadata it carries. Litematica output is out of scope.

### Renderer

Two parts.

- **Textured views** come from a small Node package wrapping deepslate,
  the same engine the Minecraft wiki uses. The Python CLI shells out to it
  with the finalized grid and a view list, and gets PNGs back. Real block
  models, real textures, correct block-state geometry, a few seconds per
  build. It also renders cutaways by passing a clipped grid.
- **Flat projections** (floor plans per level, elevations, silhouettes) are
  pure Python and need no assets. They are cheap, unambiguous, and feed
  both the query commands and the retrieval cards.

`src/baumeister/render/` is the only package in the engine that starts a
subprocess, and it meets Node at one JSON job file carrying already-clipped
grids and cameras as angles, so the view grammar, level detection and
clipping stay in Python where `query` shares them. One process draws a whole
view list and builds its texture atlas once for all of it.
`docs/12-rendering.md` is the whole picture: the view names, the default set
`build` draws, what a run's `views.json` records, what has to be installed,
and what happens when the renderer falls over.

Conventions that matter for the agent's eyes: one PNG per view, at most
2000 pixels on a side and under 500 KB, labels and stats in a sidecar JSON
rather than burned into the image, and view names the agent can request
("iso_225", "cut_y05", "top") so it can ask for exactly the angle it needs.

### Query and lint

Text ground truth, landed in P2. Three read-only commands, each taking
`--run PATH` and defaulting to the newest run under `runs/`, each reading
`final.schem` back through the Sponge v3 reader (D16). `baumeister query
plan --level 2` prints the ASCII floor plan of the second detected storey,
counting 1 from the lowest; `--view plan_yNN` draws a raw course instead.
Either way the plan marks where the course beneath it is open, with a legend
line naming that course and counting its openings, so a hole in a storey's
floor is findable in words and not only in one of the eight pictures. It shows
and does not judge: a stairwell is marked exactly like a hole.
`query stats` gives the dimensions, the block count, the storeys with their
rooms: one row per storey naming its floor, plan and cut course and how many
cells of its floor are open, and under it one row per room with its size,
ceiling, doors and lights. The storeys are the floors of derived rooms; a
build with no enclosed air falls back to the headroom heuristic and prints
the signal and threshold that found its storeys instead. Then the material
histogram.
It ends with an `oriented` section `views.json` does not carry: for every
block name that points more than one way, one row per way it points with the
cell count, because a block facing the wrong way changes no count in a
material histogram.
`query block x y z` reads one cell, and says plainly when it is air or
outside the build. Every coordinate they print or accept is build space:
zero at the build's minimum corner, the same numbers a view name carries.
The answer goes to stdout on its own and the run it came from to stderr, so
a plan captured to a file diffs cleanly against the next build's. None of
the three starts a process, reads an asset or touches the network.

`baumeister lint` is the judgement, landed in P3. It reports nine things
over the rooms derived from the grid: floating blocks, floor gaps, doors
with nothing to stand on, unreachable levels, unlit rooms, sealed rooms,
off-palette blocks, interior open to the sky and flat walls; and beside
them the share of placed cells the author wrote by hand rather than through
a primitive or a technique. The floor gaps it reports are the judgement
built on what `query plan` already draws: P2 says where a course has
nothing under it and P3 decides which of those is a fault, a hole being an
opening nothing climbs to. `build` runs the same checks over the run it just
wrote, leaves `lint.json` beside `views.json` and says one line about it, and
a finding never changes an exit code. Vision is lossy; these are not.

### CLI

`build`, `render`, `query`, `lint`, `export`, `init`, and later `ui` and
`live`. The CLI is the whole interface the agent uses, which keeps one code
path for humans and agents.

### Skill and API reference

One skill per workflow, files per knowledge. The skill is the procedure.
The API reference is generated from the code, sized for a token budget, and
loaded on demand along with the technique catalog, one file per style, and
the retrieval cards. Detailed in `06-agent-loop.md` and `10-harness.md`.

### Data directory

Versioned like code: palettes, proportion tables, technique catalog,
retrieval cards, exemplar renders, each with provenance. Detailed in
`05-data-strategy.md`.

### Delivery interface

`Delivery.place(events)` with two implementations: the schematic writer
(v1) and a live-world client over GDMC-HTTP (later). The show is a third,
slower implementation over a Mineflayer bot. See `11-studio-and-live.md`.

## Assets and version policy

- Baumeister targets the **current stable drop**, one at a time, with the
  DataVersion held in a single constant and bumped per drop. No
  multi-version support. Changing the drop is a small, routine commit.
- Vanilla assets are never committed. On first run the CLI downloads the
  matching client jar from Mojang's public version manifest, extracts
  blockstates, models, and textures to a cache, and both the registry and
  the renderer read from there. Users who already have the game installed
  can point at their own jar.

## Languages and layout

- **Python** for the engine: registry, grid, building API, finalizer,
  exporter, flat projections, query, lint, CLI, data tooling.
- **Node** for the renderer package around deepslate, shelled out from
  Python. Every Claude Code user already has Node.
- **TypeScript** for the studio frontend, which reuses deepslate for the
  interactive viewer, and for the eventual Mineflayer bot.
- One repository: `src/baumeister/`, `renderer/`, `studio/`,
  `skills/baumeister/`, `data/`, `benchmarks/`, `docs/`, plus the plugin
  marketplace manifest. See ADR-020.

## Testing

- **Fixtures.** A folder of tiny hand-authored structures (a fence corner,
  a stair inner corner, a two-block door, a one-room hut) reused by the
  finalizer, renderer, lint, and exporter tests.
- **Determinism.** Same blueprint and seed, same grid, same file, asserted
  in CI.
- **Round trips.** Every writer has a reader; write, read, compare.
- **Render lane.** `uv run pytest -m render` needs Node,
  `renderer/node_modules` and the asset cache and runs the real renderer. It
  asserts properties of a picture rather than comparing it against a golden
  (P2 D13). Everything above the subprocess is proved in the fast lane
  through a fake renderer that speaks the same job contract, so a developer
  with neither Node nor the cache still has `build` under test.
- **Paste fixture.** A headless Fabric server with WorldEdit in Docker.
  Tests paste a schematic through RCON, read the world back through a
  WorldEdit copy and save, and compare to the grid; a second lane places
  blocks through vanilla commands so the game itself computes the states
  the finalizer is judged against (ADR-022). This is the only place the game appears, and it is a
  test fixture, never a generation dependency. See ADR-021.

## What Baumeister does not build

- No agent loop, no model calls, no sandbox, no cost accounting. The
  harness owns all of it.
- No trained generative model.
- No world-file parsing. Live mode reads the world through GDMC-HTTP.
- No Bedrock support.
- No Minecraft trademark usage in the project name or branding.
