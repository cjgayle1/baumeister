---
type: research
title: Can the paste fixture drive WorldEdit and vanilla /setblock over RCON on 26.2, and what does T2 need?
date: 2026-09-16
status: complete
phase: P1
work-order: docs/work/p1.md, step 6
upstream:
  - docs/work/p1.md (step 6, Ledger)
  - docs/decisions/2026-09-16-p1-core.md (D1, D2, D7, open questions)
  - docs/08-decisions.md (ADR-021, ADR-022)
tags: [research, fixture, paste-lane, worldedit, rcon, schematic, t1, t2]
---

# Research: Can the paste fixture drive WorldEdit and vanilla /setblock over RCON on 26.2, and what does T2 need?

Step 6 needs a headless 26.2 Fabric server with WorldEdit that tests can drive with no player, for
two lanes: T1 pastes our file, T2 places blocks with `/setblock`. I brought the container up on
this machine and drove it over RCON. Both lanes work from the console with no player, so Carpet
and a headless client are not needed. The surprise is in T2. The nudge that D2 and ADR-022
describe (set a neighbour to a block and back to air) does **not** recompute fence sides. What
makes the game compute them is leaving the connection properties out of the `/setblock`
argument: vanilla recomputes every property the command does not name, and keeps every property
it does name, even a wrong one.

**Commit**: `3971bf2` on `main`

## Question

As given: settle empirically (a) whether WorldEdit selection, `//schem load`, `//paste`, `//copy`
and `//schem save` can be driven over RCON with no player, else which fallback works; (b) where
WorldEdit reads and writes schematics inside the container, so a bind mount carries files both
ways; (c) the T2 procedure for an adjacent `oak_fence` pair, with the exact command sequence and
its output as the stake. Also map what exists in the code for the fixture, the RCON client, the
pytest wiring, and lifting the step 5 structures into `fixtures/`.

Sharper form: what exact command sequence, run from the RCON console of
`itzg/minecraft-server:java25` with Fabric 26.2 and WorldEdit 7.4.5, gives (T1) a WorldEdit Sponge
v3 file our reader reads back equal to the grid, and (T2) game-computed states for a fence pair?
What in that sequence is asynchronous, stateful or order-sensitive enough that a naive fixture
breaks?

## Summary

- **F1** WorldEdit's region commands all work from RCON with no player, after one
  `//world world_minecraft:overworld` per server start. Without it every region command answers
  `You need to provide a world (Try //world)`. No Carpet, no headless client. (Probe P1, P2)
- **F2** Schematics live at `/data/config/worldedit/schematics/` (`schematic-save-dir=schematics`
  in `/data/config/worldedit/worldedit.properties`). With `/data` bind-mounted, a file written by
  the host was loaded by WorldEdit, and a file saved by WorldEdit was read by
  `baumeister.schematic.read_schematic`. Files are owned by uid 1000. (Probe P2, P3)
- **F3** `//schem load` needs the `.schem` extension. Load and save are **asynchronous**: RCON
  returns an empty body at once, and the result shows up only in the server log
  (`Rcon loaded ...`, `Rcon saved ...`). `//paste`, `//copy`, `//set` and `/setblock` block until
  they finish. (Probe P2)
- **F4** WorldEdit places a pasted file at `pos1 + Offset`, and a console `//copy` saves with
  `Offset (0,0,0)`. Our writer's `Offset` is the grid's minimum corner
  (`src/baumeister/schematic/writer.py:89`), and the reader keys blocks from the file's own
  corner (`src/baumeister/schematic/reader.py:51`). So T1 compares `read.blocks` with
  `relative_cells(grid)` (`src/baumeister/schematic/writer.py:51`), and step 5's D-P4 bet holds.
  (Probe P3)
- **F5** WorldEdit's save of our pasted file read back with the same states, including
  `oak_stairs[facing=east,half=top,shape=straight,waterlogged=false]`. DataVersion is 4903 and
  Version is 3. WorldEdit adds `Metadata.Date` and `Metadata.WorldEdit`, which the reader skips.
  (Probe P3)
- **F6** `/setblock` answers `That position is not loaded` outside loaded chunks. With no player,
  only `forceload add` makes chunks loaded, and forceloads persist in the world. WorldEdit
  commands load chunks by themselves. (Probe P4)
- **F7** The T2 finding: vanilla `/setblock` in replace mode recomputes every property the
  argument leaves out, from the current neighbours, and keeps every property the argument names.
  Neighbours placed later then fix the earlier block's facing side through shape updates. Result:
  a fence pair placed **with its connection properties left out** comes out correct in either
  order and on either axis. A pair placed with **wrong explicit** connection states keeps the
  sides that face air. (Probes P5, P6, P7)
- **F8** The nudge in D2 and ADR-022 fails in both forms tried. Stone then air **above** a
  fence changes nothing, because a fence recomputes only the side facing the change. Stone then
  air **beside** a strict-placed pair recomputes only the side facing the nudge. What works instead
  is removing and re-placing each cell with its owned properties left out. That fixed a pair
  placed with wrong states. (Probes P5, P7)
- **F9** Cold start with the image cached took 19 to 21 s from `docker compose up` to RCON
  (Fabric, fabric-api and WorldEdit downloaded into `/data`, about 80 MB). A restart took 28 s.
  `docker compose up -d --wait` returns once the image's built-in healthcheck passes. The image is
  1.25 GB. (Probe P8)
- **F10** Mods pin with `MODRINTH_PROJECTS: "fabric-api:0.160.0+26.2,worldedit:7.4.5"` and the
  loader with `FABRIC_LOADER_VERSION: "0.19.5"`. Both were verified. (Probe P8)
- **F11** The RCON protocol is about 15 lines of `socket` and `struct`, and one was verified from
  the host (a bad password answers request id `-1`). An in-repo client is trivial, which answers
  the decisions doc's open question. (Probe P8)
- **F12** All RCON connections share **one** WorldEdit console session, called `Rcon`: positions,
  clipboard and the world override carried over between separate `rcon-cli` connections. So paste
  tests must run one at a time. The world override does not survive a restart. (Probes P2, P8)
- **F13** A top-level `fixtures/` package is **not importable** from tests as the repo is
  configured: `ModuleNotFoundError`. It imports once `pythonpath = ["."]` is set for pytest.
  pyright's `include` (`pyproject.toml:45`) and ruff's `src` (`pyproject.toml:38`) do not list it
  either. (Probe P9)

## Findings

### Empirical probes (the stake)

Environment: Docker 29.7.2 on Linux, image `itzg/minecraft-server:java25`
(digest `sha256:46919d151d39e89993c40fa3cedddd200b1bbb4aa44217e17a638c047817b9f4`, built
2026-09-15). The server log says `Starting minecraft server version 26.2`, and
`WorldEdit for Fabric (version 7.4.5+7590-b8dc4c1) is loaded`. `version` over RCON reports
`data = 4903`, which matches `src/baumeister/drop.py:15`. Probe compose file:

```yaml
services:
  mc:
    image: itzg/minecraft-server:java25
    environment:
      EULA: "TRUE"
      TYPE: FABRIC
      VERSION: "26.2"
      MODRINTH_PROJECTS: "fabric-api,worldedit"   # pinned form verified in P8
      ENABLE_RCON: "true"
      RCON_PASSWORD: "baumeister"
      ONLINE_MODE: "false"
      LEVEL_TYPE: "minecraft:flat"
      SPAWN_PROTECTION: "0"
      MEMORY: "2G"
      GENERATE_STRUCTURES: "false"
      SPAWN_MONSTERS: "false"
    ports: ["25575:25575"]
    volumes: ["./data:/data"]
```

The flat world logs `[Worker-Main-13/ERROR]: No key layers in MapLike[{}]` at creation. It is
harmless: the world has the default flat layers, with the top solid layer at y = -61, so y = -60
and up is air.

**P1: WorldEdit from the console.**

```
>>> //version        (as "we version")
WorldEdit version 7.4.5 ... * Fabric-Official(7.4.5+7590-b8dc4c1) ... WORLD_EDITING: Fabric-Official
>>> //pos1 0,-60,0
You need to provide a world (Try //world)
>>> //world minecraft:overworld
Invalid value for [world] (Not a valid world: minecraft:overworld), ...
>>> //world world_minecraft:overworld
Set the world override to world_minecraft:overworld. (Use //world to go back to default)
```

The world id is `<level-name>_<dimension>`: `world_minecraft:the_nether` was also accepted, and
`foo_minecraft:overworld` was refused. `overworld`, `world`, `world/overworld` and
`world_overworld` are all refused.

**P2: select, set, copy, save.**

```
>>> //pos1 0,-60,0
First position set to (0, -60, 0).
>>> //pos2 2,-58,2
Second position set to (2, -58, 2) (27).
>>> //set stone
Operation completed (27 blocks affected).
>>> //copy
27 blocks affected0 biomes affected0 entities affected
>>> //schem save probe-cube -f
(empty)
>>> //schem formats
... SPONGE_V3_SCHEMATIC: sponge.3, sponge, schem
```

The server log then shows `[WorldEdit Task Executor - 0/INFO]: Rcon saved
/data/config/worldedit/schematics/probe-cube.schem`, and on the host
`data/config/worldedit/schematics/probe-cube.schem` exists, owned by chris (uid 1000).
`read_schematic` gives DataVersion 4903, `Size(3, 3, 3)`, `Offset (0, 0, 0)`, palette
`[minecraft:stone]` and 27 blocks. Raw NBT: `Version 3`, `Metadata.Date`, and
`Metadata.WorldEdit.Origin [0, -60, 0]`.

**P3: T1 by hand.** Written on the host with `write_schematic`: `t1-cube.schem` (a 3 by 3 by 3
stone cube at 0,0,0), and `t1-offset.schem` (stone filled from 5,1,-3 to 7,3,-1 plus
`oak_stairs[facing=east,half=top,shape=straight,waterlogged=false]` at 6,4,-2).

```
>>> //schem load t1-cube
Invalid value for <schematic>, acceptable values are schematic filenameUsage: //schem load <schematic> [format]
>>> //schem load t1-cube.schem
(empty; log: Rcon loaded /data/config/worldedit/schematics/t1-cube.schem)
>>> /clearclipboard
Clipboard cleared.
>>> //size -c
Your clipboard is empty. Use //copy first.
>>> //schem load t1-offset.schem
(empty)
>>> //size -c
Offset: (0, 0, 0)Size: (3, 4, 3)Cuboid distance: 4.123105625617661# of blocks: 36
>>> //placement pos1
Now placing at pos #1.
>>> //pos1 40,-60,40
First position set to (40, -60, 40) (1083).
>>> //paste
The clipboard has been pasted at (40, -60, 40)36 blocks affected0 biomes affected0 entities affected
>>> //pos1 45,-59,37
>>> //pos2 47,-56,39
>>> //copy
36 blocks affected0 biomes affected0 entities affected
>>> //schem save t1-offset-back.schem -f
(empty; log: Rcon saved .../t1-offset-back.schem)
```

The readback region was chosen as `pos1 + Offset` = (40+5, -60+1, 40-3), and it holds the
structure exactly. `t1-offset-back`: `Size(3, 4, 3)`, `Offset (0, 0, 0)`, stair at relative
(1, 3, 1) with the identical state string, 28 non-air blocks. The file we wrote reads as the same
28 blocks, keyed the same way. An earlier `//paste` before the load had finished pasted the
**previous** clipboard, which is the async trap in F3.

Note: `//placement pos1` was run in this session before the first paste, so which placement
applies by default was not tested alone. The fixture should set it explicitly.

**P4: chunks.**

```
>>> setblock 100 -60 100 minecraft:oak_fence
That position is not loaded
>>> forceload add 96 96 111 111
Marked chunk [6, 6] in minecraft:overworld to be force loaded
>>> setblock 100 -60 100 minecraft:oak_fence
Changed the block at 100, -60, 100
```

`execute if block 1 -59 1 minecraft:stone` also answered `That position is not loaded`, just
after WorldEdit had `//set` that cell. After a restart, `setblock 0 -60 0 stone` was still not
loaded.

**P5: the D2 nudge, above the pair, on a strict-placed pair.** Strict mode places with no updates,
which is exactly the state a nudge is meant to repair.

```
>>> setblock 104 -60 100 minecraft:oak_fence strict
>>> setblock 105 -60 100 minecraft:oak_fence strict
>>> execute if block 104 -60 100 minecraft:oak_fence[east=false]
Test passed
>>> execute if block 105 -60 100 minecraft:oak_fence[west=false]
Test passed
>>> setblock 104 -59 100 minecraft:stone
>>> setblock 104 -59 100 minecraft:air
>>> execute if block 104 -60 100 minecraft:oak_fence[east=true]
Test failed
>>> setblock 105 -59 100 minecraft:stone
>>> setblock 105 -59 100 minecraft:air
>>> execute if block 105 -60 100 minecraft:oak_fence[west=true]
Test failed
```

A nudge above the fence does not recompute its horizontal sides. A horizontal nudge beside a
strict pair (stone then air at 214 next to 212 and 213) left 213 not equal to
`[east=false,west=false]`. It changed the chain through the side facing the nudge only, and
could never reach the side between the two fences.

**P6: explicit states are kept.**

```
>>> setblock 204 -60 204 minecraft:oak_fence[north=true,east=false,south=true,west=true,waterlogged=false]
>>> setblock 205 -60 204 minecraft:oak_fence[north=false,east=true,south=false,west=false,waterlogged=false]
>>> execute if block 204 -60 204 minecraft:oak_fence[north=false,east=true,south=false,west=false,waterlogged=false]
Test failed
```

WorldEdit readback: (0,0,0) is `oak_fence[east=true,north=true,south=true,waterlogged=false,west=true]`
and (1,0,0) is `oak_fence[east=true,north=false,south=false,waterlogged=false,west=true]`. Only
the sides facing the other fence were fixed, by the second placement's shape update. The sides
facing air kept the wrong values.

The isolating pair:

```
>>> setblock 200 -60 212 minecraft:stone
>>> setblock 201 -60 212 minecraft:oak_fence
>>> execute if block 201 -60 212 minecraft:oak_fence[west=true]
Test passed                       # unnamed property: computed from the neighbour at placement
>>> setblock 200 -60 214 minecraft:oak_fence[east=true]
>>> setblock 201 -60 214 minecraft:oak_fence[west=false]
>>> execute if block 201 -60 214 minecraft:oak_fence[west=true]
Test failed                       # named property: kept as written
```

This matches vanilla's block-input placement: first update the state from its neighbours'
shapes, then re-apply every property the command named. That reading is inferred from behaviour,
not from source. The behaviour itself is proven.

**P7: the stake for T2, a fence pair, read back through WorldEdit.**

```
>>> forceload add 300 300 315 315
Marked 4 chunks in minecraft:overworld from [18, 18] to [19, 19] to be force loaded
>>> setblock 304 -60 304 minecraft:oak_fence[waterlogged=false]
Changed the block at 304, -60, 304
>>> setblock 305 -60 304 minecraft:oak_fence[waterlogged=false]
Changed the block at 305, -60, 304
>>> //world world_minecraft:overworld
Set the world override to world_minecraft:overworld. (Use //world to go back to default)
>>> //pos1 304,-60,304
First position set to (304, -60, 304) (10100).
>>> //pos2 305,-60,304
Second position set to (305, -60, 304) (2).
>>> //copy
2 blocks affected0 biomes affected0 entities affected
>>> //schem save t2-stake.schem -f
(empty; log: Rcon saved .../t2-stake.schem)
```

`read_schematic(t2-stake.schem)`: DataVersion 4903, `Size(2, 1, 1)`, `Offset (0, 0, 0)`

```
(0, 0, 0) minecraft:oak_fence[east=true,north=false,south=false,waterlogged=false,west=false]
(1, 0, 0) minecraft:oak_fence[east=false,north=false,south=false,waterlogged=false,west=true]
```

Both fences carry the connection. The same held for a z-axis pair placed in reverse order
(`210 -60 211` then `210 -60 210`: south=true and north=true, both `Test passed`), and for a row
of three with the middle placed last (310, 312, then 311: `Test passed` for all three expected
states).

The re-place pass that repairs wrong explicit states, read back through WorldEdit
(`t2-replace.schem`):

```
>>> setblock 304 -60 308 minecraft:oak_fence[north=true,east=false,south=true,west=true,waterlogged=false]
>>> setblock 305 -60 308 minecraft:oak_fence[north=false,east=true,south=false,west=false,waterlogged=false]
>>> setblock 304 -60 308 minecraft:air
>>> setblock 304 -60 308 minecraft:oak_fence[waterlogged=false]
>>> setblock 305 -60 308 minecraft:air
>>> setblock 305 -60 308 minecraft:oak_fence[waterlogged=false]
```

It read back identical to `t2-stake`.

**P8: lifecycle and client.** A restart took 28 s to RCON. After it, `//pos1 0,-60,0` answered
`You need to provide a world (Try //world)` again. A fresh `/data`, with the image cached, took
19 s to `RCON running on 0.0.0.0:25575`. A fresh `/data` with pinned mods and loader took 21 s to
`docker compose up -d --wait` returning `Container bm-probe2 Healthy`, and `data/mods` held exactly
`fabric-api-0.160.0+26.2.jar` and `worldedit-mod-7.4.5.jar`. The image healthcheck pings
25565 (`localhost:25565 : version=26.2 online=0 ...`), not RCON.

A 15-line host client (4-byte little-endian length, request id, type 3 auth or 2 command, body,
two NULs) returned:

```
auth (1, 2, '')
(2, 0, 'Make a region selection first.') 0.001s
(2, 0, 'That position is not loaded') 0.002s
(2, 0, 'First position set to (0, -60, 0).') 0.103s
(2, 0, 'Second position set to (63, -50, 63) (45056).') 0.002s
(2, 0, 'Operation completed (45056 blocks affected).') 1.344s
(2, 0, 'Counted: 45056') 0.016s
```

A bad password returned request id -1. Responses are sometimes glued together with no newline
(`Offset: (0, 0, 0)Size: (3, 4, 3)...`), and the image's `rcon-cli` shows ANSI `[0m` codes in
multi-line output.

**P9: importing `fixtures`.** With `fixtures/__init__.py` at the repo root and a test doing
`import fixtures`, `uv run pytest` failed with `ModuleNotFoundError`. It passed with
`-o pythonpath=.`. The probe files were removed.

### The schematic code step 6 reuses

- `write_schematic(path, grid)` writes gzipped Sponge v3 with `Offset` = bounds minimum
  (`src/baumeister/schematic/writer.py:105`, `:89`). It is byte-deterministic, so a file dropped
  into the bind mount is reproducible.
- `relative_cells(grid)` is documented as the frame "step 6's paste comparison" uses
  (`src/baumeister/schematic/writer.py:51`). The T1 comparison is
  `parse_schematic(bytes).blocks == relative_cells(grid)`.
- `parse_schematic(raw)` exists for "a file pulled out of the container"
  (`src/baumeister/schematic/reader.py:88`). With a bind mount, `read_schematic(path)`
  (`:78`) is enough.
- The reader drops air from `blocks` (`src/baumeister/schematic/reader.py:214`) and the grid
  treats air as absence (`src/baumeister/grid.py:28`). So a readback region that equals the
  grid's bounds compares cleanly, even when the structure has holes, as long as the paste carries
  air (a plain `//paste` does; P3 pasted 36 including air into air).
- `Registry.state(text)` completes a state with every default
  (`src/baumeister/registry/table.py:95`, `:89`). A grid built through it holds
  `oak_fence[east=false,north=false,south=false,waterlogged=false,west=false]`, all explicit.
  Formatted straight into `/setblock`, that is P6's failure mode. T2 must format the pre-finalize
  state **without** the properties the finalizer owns (D7: fence, wall, pane and bar sides, wall
  `up`, stair `shape`, door `hinge`).
- `Grid.set_finalized` (`src/baumeister/grid.py:115`) is the finalizer's door. Step 6 has no
  finalizer, so T2's expected grid is written by hand for the fence pair.

### The step 5 structures

- They live inline in `tests/test_schematic_roundtrip.py:23-99`: nine builders registered in
  `FIXTURES` (`:89`), plus the constants `STONE` (`:17`), `FAMILIES` (`:19`) and `WIDE_PALETTE`.
  Three parametrized tests and three single tests use them (`:103-149`).
- `every_shape_family` and `more_states_than_one_varint_byte` call `default_registry()`
  (`:56`, `:65`), so a lifted module imports `baumeister.registry`. That is fine for a
  developer-side package.
- The Ledger line of 2026-09-16 hands the lift-or-not call to this plan (`docs/work/p1.md`,
  Ledger). The work order names `fixtures/hut.py` (step 10) and `fixtures/gate_p1.py` (step 11) as
  paths, and step 6 puts the server under `fixtures/server/`.

### Test wiring and CI

- The `paste` and `assets` markers are already registered (`pyproject.toml:53`). CI runs
  `pytest -m "not paste and not assets"` (`.github/workflows/ci.yml:21`), and the Factory
  validation command excludes both (D10). Paste tests are therefore never run by the default
  lanes, and must be run by hand with `uv run pytest -m paste`.
- The skip idiom to copy: `pytest.skip(f"asset cache for {DROP} is empty; run: uv run baumeister
  assets fetch")` (`tests/test_registry_assets.py:22`, `tests/test_assets_counts.py:18`). There
  is no `tests/__init__.py`. The shared `tests/conftest.py` holds function-scoped fixtures only.
- The fast suite at `3971bf2`: 617 passed, 5 deselected.
- The paste workflow in D2 is excluded from this run by the brief (the push credentials lack the
  workflow scope). `.github/workflows/ci.yml` is the only workflow and stays untouched.

## Modules and seams

- **Server fixture (new, `fixtures/server/`)**: `compose.yaml` with the environment in P8,
  pinned (F10), plus a `data/` bind mount that is gitignored. The server jar, libraries and mods
  are downloaded game files and must never be committed (ADR-013 in spirit). `.gitignore` has no
  entry for it today. The seam to tests is three things: the RCON port, the password, and the
  host path of `data/config/worldedit/schematics/`.
- **RCON client (new)**: connect, authenticate, `command(text) -> str`. It lives outside
  `src/baumeister/`, because no generation path may touch the fixture (ADR-021, Consequences).
  `fixtures/server/` or a `fixtures/rcon.py` module is the natural home. Handle responses as UTF-8
  that may be glued together, and a request id of -1 as a failed login.
- **Paste session (new, the highest workable seam)**: one object over the RCON client that owns
  the stateful console session (F12). On start: set the world override (F1), `//placement pos1`,
  forceload a working area (F6). Then three verbs:
  - `paste(grid, at) -> Schematic`: write, `/clearclipboard`, `//schem load`, poll `//size -c`
    until it is not empty, `//pos1`, `//paste`, then readback.
  - `place(grid, at, omit) -> Schematic`: `/setblock` per cell with the owned properties left
    out, then readback.
  - `readback(bounds, at) -> Schematic`: `//pos1`, `//pos2`, `//copy`, delete any stale file,
    `//schem save <name>.schem`, poll until the file exists and parses, then return it.

  T1 and T2 are thin tests over it. Step 7 widens T2 by passing each family's owned set, which the
  finalizer should export so the fixture and the finalizer cannot disagree.
- **pytest fixture (new)**: session scope, `docker compose -f fixtures/server/compose.yaml up -d
  --wait`, then poll RCON until a command answers (the healthcheck pings 25565 before RCON is
  certain). Skip when `docker` is missing or `docker info` fails. The plan decides whether to tear
  down at session end. Keeping `data/` between sessions saves the downloads but keeps old
  forceloads and blocks, so each test should either use its own area or clear it first.
- **`fixtures/` package (new)**: the step 5 builders move to an importable module (for example
  `fixtures/structures.py`). `tests/test_schematic_roundtrip.py` imports `FIXTURES` from it. This
  requires `pythonpath = ["."]` under `[tool.pytest.ini_options]`, `fixtures` added to pyright's
  `include` and ruff's `src`, and an `__init__.py`. It is not added to the hatch wheel
  (`pyproject.toml`, `packages = ["src/baumeister"]`), which is correct.

## Conventions to follow

- Skip with a reason that names the fix: `tests/test_registry_assets.py:22`.
- Error and docstring voice: long plain sentences that say what was found and what was expected
  (`src/baumeister/schematic/reader.py:303`, `src/baumeister/grid.py:115`). No code comments
  unless unavoidable (ADR-020).
- Frozen values and `Final` constants (`src/baumeister/drop.py:14`,
  `src/baumeister/block.py:33`). pyright strict, so the RCON client and the fixture need full
  types (`pyproject.toml:45`).
- Compare in the relative frame, never world coordinates: `relative_cells` and `Schematic.blocks`
  (`src/baumeister/schematic/writer.py:51`, `src/baumeister/schematic/reader.py:51`).
- One drop constant: the compose `VERSION` must agree with `DROP` (`src/baumeister/drop.py:14`).
  A test that reads `version` over RCON and asserts `data = 4903` equals `DATA_VERSION` makes a
  stale compose file fail loudly (ADR-015).

## History (from docs/)

- `docs/decisions/2026-09-16-p1-core.md` D2 / ADR-022: WorldEdit readback, two lanes, T2 with
  "nudge neighbors so the game recomputes every cell". The readback half is confirmed. **The nudge
  half disagrees with the game**: P5 shows a neighbour nudge cannot recompute a fence side it does
  not face. P6 and P7 show that leaving owned properties out of `/setblock` (plus a remove and
  re-place pass when states are suspect) does what the nudge was meant to do. ADR-022 itself says
  the procedure "is specified in the step 6 plan", so the plan can record this without superseding
  the ADR. The decisions doc's open question on this, which recommends the nudge, should be
  answered by pointing at this document.
- `docs/decisions/2026-09-16-p1-core.md` D7: "the finalizer always recomputes the states it
  owns". T2 is an oracle only if the game also recomputes exactly those states. F7 shows the game
  does that only for properties left out of the command. So the owned set is shared between the
  finalizer (step 7) and the T2 formatter (step 6), and belongs in one place.
- `docs/decisions/2026-09-16-p1-core.md` open question (RCON client): the recommendation for an
  in-repo client is confirmed trivial (F11).
- `docs/decisions/2026-09-16-p1-core.md` Codebase Findings: the itzg image supports Fabric,
  `MODRINTH_PROJECTS`, `ENABLE_RCON`, `RCON_PORT` and `RCON_PASSWORD`. Still true for the `java25`
  tag, which reports 26.2 and DataVersion 4903.
- `docs/plans/2026-09-16-p1-s05-schematic.md` D-P4 (Offset is the minimum corner, "reversed by
  step 6 finding that WorldEdit places the structure shifted"): not reversed. WorldEdit placed at
  `pos1 + Offset` (P3). The concern about a missing `Date` field (D-P7 area, "WorldEdit unhappy
  with its absence") is also not borne out: WorldEdit loaded our file, which has no `Date`.
- `docs/08-decisions.md` ADR-021: GDMC-HTTP readback is superseded by ADR-022. The rest
  (Docker fixture, EULA accepted for private use, no generation path touches it) still binds.

## Open questions

- **Q1 (planner)**: Where does the owned-property set live in step 6, before the finalizer exists?
  Recommendation: a small constant keyed by shape family in the fixture's T2 formatter, for fence
  only, with a note that step 7 moves it into the finalizer and the fixture imports it from there.
- **Q2 (planner)**: T2 placement procedure. Recommendation: `forceload` the area, `/setblock` every
  cell in `Grid.blocks()` order with owned properties left out, then read back. Skip the
  D2-style nudge (proven ineffective). Keep the remove and re-place pass as an optional second
  sweep, and do not use it for doors, since air under a door breaks it (step 7).
- **Q3 (planner)**: Waiting on the async load and save. Recommendation: for load, run
  `/clearclipboard` first, then poll `//size -c` until it stops answering "Your clipboard is
  empty". For save, delete the target file first, then poll until it exists and
  `read_schematic` succeeds, with a timeout that attaches `docker compose logs --tail` to the
  failure.
- **Q4 (planner)**: Container lifetime and world state across sessions. Recommendation: keep the
  gitignored `data/` for download caching, give each test a distinct area far from the others,
  and clear it with `//set air` over the region before use. Tear down with `docker compose stop`
  at session end, not `down -v`.
- **Q5 (planner)**: Host uid. The image writes as uid 1000, which matches this machine. A CI
  runner with another uid may not be able to write to or read from the bind mount. Pass `UID` and
  `GID` through the environment when the workflow is added by hand. This is not needed in this
  run.
- **Q6 (grill, low stakes)**: Should the deviation from the D2 and ADR-022 nudge wording get a
  dated Ledger line or an amendment note? This run may not edit docs beyond its artifacts, so it
  is flagged for whoever updates the status table.
