---
type: plan
title: The paste fixture, T1 and T2
date: 2026-09-16
status: draft
work-order: docs/work/p1.md, step 6
phase: P1
upstream:
  - docs/work/p1.md, step 6 and the Ledger
  - docs/decisions/2026-09-16-p1-core.md (D1, D2, D7, D10, open questions)
  - docs/08-decisions.md (ADR-013, ADR-015, ADR-021, ADR-022)
  - docs/research/2026-09-16-p1-s06-paste-fixture.md
  - docs/plans/2026-09-16-p1-s05-schematic.md (the reader, the relative frame, D-P4)
tags: [plan, fixture, paste-lane, worldedit, rcon, t1, t2, docker]
---

# Plan: The paste fixture, T1 and T2

This step puts a real 26.2 server with WorldEdit on the developer's machine, in Docker, and lets
pytest drive it with no player and no game client. It adds the two tests every later family is
judged by. T1 pastes our `.schem` through WorldEdit and reads the region back, which proves the
file survives the trip. T2 places the structure block by block through vanilla `/setblock` and
lets the game work out the connections, then reads that back, which is the only thing that can
prove the finalizer wrong. The thin slice is a stone cube through T1 and a fence pair through T2.
Nothing user-facing changes; this is the instrument steps 7 and 11 stand on.

**Sources**:

- `docs/decisions/2026-09-16-p1-core.md`: binding. D2 is the fixture and the two lanes, D7 is the
  set of states the finalizer owns, D1 pins the drop. Where the game disagrees with D2, this plan
  records a deviation below rather than reinterpreting.
- `docs/work/p1.md`, step 6: scope and the done-condition ("a plain cube passes T1 end to end and
  a fence pair passes T2"). The Ledger hands this plan the call on lifting step 5's structures.
- `docs/research/2026-09-16-p1-s06-paste-fixture.md`: the evidence base, probes P1 to P9 run on
  this machine against the exact image and mods pinned here. Trusted as written; one new probe
  (P10, below) was run during planning and changes the design.
- `docs/08-decisions.md`: ADR-021 (Docker fixture, EULA for private use, no generation path
  touches it), ADR-022 (WorldEdit readback, two lanes, "the nudge procedure is specified in the
  step 6 plan"), ADR-015 (one drop constant), ADR-013 (downloaded game files never committed).

## Deviations from the decisions doc

- **DV1, D2 and ADR-022, "nudge neighbors so the game recomputes every cell".** Not followed. The
  research proved the nudge does nothing useful: stone then air above a fence recomputes none of
  its sides, and beside a pair it recomputes only the side facing the nudge (P5). What does make
  the game compute a state is leaving the property out of the `/setblock` argument: vanilla
  recomputes every property the command does not name and keeps every property it does name,
  even a wrong one (P6, P7). So T2 places each cell's pre-finalize state **with the properties
  the finalizer owns (D7) removed**, in `Grid.blocks()` order, and reads back. A fence pair came
  out correct in either order and on either axis (P7). ADR-022 delegates the procedure to this
  plan, so no superseding ADR is needed; a Ledger line is owed (Migration notes).
- **DV2, D2 and ADR-022, "a WorldEdit paste stores states as written and runs no block updates".**
  False for WorldEdit 7.4.5 as it ships. Probe P10 (run while planning, below) pasted a fence pair
  whose file said every side was false (bar one `north=true`), and the readback came out with `east=true` and
  `west=true` on the facing sides; a stone pasted beside a lone fence flipped that fence's side.
  WorldEdit's `Neighbors` side effect is on by default. With `//perf neighbors off` and
  `//perf update off` sent first, the same wrong pair read back verbatim and the lone fence was
  untouched. The two-lane structure still stands and is still needed, but T1 is only writer
  fidelity when the session switches those side effects off, so the session does that at start
  and fails loudly if WorldEdit does not confirm. Without it, T1 would silently repair connection
  states and mask writer bugs in exactly the families step 7 adds.
- **DV3, D2 "a second GitHub Actions workflow ... arrives with step 6".** Deferred to a human. The
  research brief excluded it because the push credentials this run lands with lack the
  `workflow` scope, so a commit touching `.github/workflows/` cannot be pushed by `factory land`.
  The intended workflow is written out in Migration notes for the owner to add by hand.
  `.github/workflows/ci.yml` is untouched.

## Decisions made during planning

The procedure is interactive; this run was not. Each call below would otherwise have been a
question, with what would reverse it.

- **D-P1: lift the step 5 structures into `fixtures/structures.py`.** Steps 6, 10 and 11 all
  expect an importable `fixtures/`, and T1's cube is step 5's `solid_cube`. Lifting now costs
  three lines of config (`pythonpath`, pyright `include`, ruff `src`) and a changed import in one
  test file. Leaving them inline would mean a second copy of the cube in the paste tests.
  *Reversed by*: nothing foreseen.
- **D-P2: the owned-property set lives in `src/baumeister/registry/families.py`, now.** T2 is an
  oracle only if the fixture strips exactly what the finalizer recomputes (research, History), so
  the set must have one home that both import. The finalizer module does not exist yet, and
  inventing its shape here would pre-empt step 7. `families.py` already exists to tell the
  finalizer what to recompute (its docstring says so), so D7's table sits next to the family
  enum it is keyed by. It covers every D7 family, not just fences, because D7 already settled the
  contents and step 7 should not have to edit it. *Reversed by*: step 7 finding a family whose
  owned set depends on more than the family, in which case it becomes a function of the state.
- **D-P3: Python lives in `fixtures/`, config lives in `fixtures/server/`.** `fixtures/rcon.py`
  (the protocol client), `fixtures/container.py` (docker compose lifecycle and the paths and
  credentials the server exposes), `fixtures/paste.py` (the paste session, the one stateful
  object over the console). Nothing under `src/baumeister/` imports any of it (ADR-021). The name
  `fixtures/server.py` is avoided on purpose: it would shadow the `fixtures/server/` directory.
- **D-P4: an in-repo RCON client, no dependency.** The decisions doc's open question recommended
  it, and P8 proved the protocol is fifteen lines of `socket` and `struct`.
- **D-P5: the session is the seam, with a `Console` protocol under it.** `PasteSession` takes
  anything with `command(text) -> str`, so the fast suite drives it with a scripted console and
  the paste lane with the real client. The paste lane exercises the real sequence; the fast suite
  pins the session-start handshake and the refusal to continue when WorldEdit does not confirm.
- **D-P6: container lifetime.** The session fixture starts the server with
  `docker compose up -d --wait` only when it is not already running, and stops it
  (`docker compose stop`, never `down -v`) at session end only if it started it. A developer who
  leaves it running keeps a warm server between runs (about 20 s saved each time). The gitignored
  `fixtures/server/data/` keeps the downloaded server, mods and world between sessions.
- **D-P7: world state across sessions is handled by fixed, distinct areas cleared before use.**
  Every test names its own corner, far apart on the x axis. Before placing, the session
  forceloads the area and runs `//set air` over the structure's box grown by one cell on x and z
  and one cell up, so a leftover block from an earlier session can neither survive inside the box
  nor sit beside a fence and change its connections. The ground (y = -61 and below on the flat
  world) is never cleared.
- **D-P8: waiting on async load and save is polling with a timeout.** Load: `/clearclipboard`,
  `//schem load`, then poll `//size -c` until it stops saying the clipboard is empty (P3 showed
  that pasting before the load finishes pastes the previous clipboard). Save: delete the target
  file, `//schem save <name>.schem -f`, then poll until the file exists, its size is unchanged
  across two polls, and `read_schematic` succeeds. On timeout the error carries the last 50 lines
  of `docker compose logs`, because WorldEdit reports load and save failures only in the log.
- **D-P9: T1 runs the cube and the hollow box; T2 runs the fence pair and a fence pair whose
  blueprint claimed a side it does not have.** The hollow box proves air is carried by the paste
  and dropped on read, for one extra paste. The lying pair proves the strip, which is D7's whole
  point, for one extra placement. Step 5's "one of every shape family" is not pasted here: its
  door and pane cells sit next to each other with defaults that are not their finalized states,
  and it belongs to step 7, family by family.
- **D-P10: a fast test pins the compose file's `VERSION` to `DROP`.** A drop bump that forgets the
  fixture then fails the fast suite instead of minutes into the paste lane (ADR-015). The paste
  tests additionally assert every readback's `DataVersion` equals `DATA_VERSION`.
- **D-P11: RCON binds to `127.0.0.1:25575` with the password `baumeister`.** Local-only, so a
  fixed password in the compose file is not a secret. The paste tests must run serially: every
  RCON connection shares one WorldEdit console actor (F12), so `-n` / xdist is never used on this
  lane.

## Current state

- No `fixtures/` directory exists. The step 5 structures are inline in
  `tests/test_schematic_roundtrip.py:17-99` (`STONE`, `FAMILIES`, `WIDE_PALETTE`, nine builders,
  `FIXTURES`), used by the tests at `:103-149`. Two builders call `default_registry()`.
- `pyproject.toml:38` ruff `src = ["src", "tests"]`; `:45` pyright `include = ["src", "tests",
  "scripts"]`, strict; `:52-57` pytest `testpaths = ["tests"]` and the `paste` and `assets`
  markers, but no `pythonpath`, so `import fixtures` fails under pytest (P9).
- `.gitignore` has no entry that would keep the server's downloaded jar, libraries, mods or world
  out of git.
- `.github/workflows/ci.yml:21` runs `pytest -m "not paste and not assets"`; it stays as is.
- `tests/conftest.py` holds function-scoped asset fixtures only. The skip idiom to copy is
  `tests/test_registry_assets.py:22`: a skip reason that names the fix.
- `src/baumeister/schematic/writer.py:51` `relative_cells(grid)` is the comparison frame;
  `src/baumeister/schematic/writer.py:105` `write_schematic` is byte-deterministic;
  `src/baumeister/schematic/reader.py:78` `read_schematic` reads a WorldEdit save and skips its
  `Metadata.Date` and `Metadata.WorldEdit` (P3, F5); `:214` drops air from `blocks`.
- `src/baumeister/registry/table.py:95` `Registry.state` completes a state with every default, so
  a grid built through it holds `oak_fence[east=false,north=false,south=false,waterlogged=false,
  west=false]`: every connection explicit, which is P6's failure mode if formatted straight into
  `/setblock`.
- `src/baumeister/registry/families.py:20` `SIDES` and `:31` `ShapeFamily`; nothing yet says which
  properties a family's finalizer owns.
- `src/baumeister/grid.py:115` `Grid.set_finalized` is the finalizer's door, usable by a test to
  write an expected finalized grid by hand.
- `src/baumeister/drop.py:14-15` `DROP = "26.2"`, `DATA_VERSION = 4903`, which the server reports
  (P1 header).
- Docker 29.7.2 is on this machine and `itzg/minecraft-server:java25` (1.25 GB) is already pulled.

### Probe P10: WorldEdit's paste runs neighbour updates unless told not to

Run during planning against `/tmp/bm-probe2` (the pinned compose file of P8, host port 25576),
with two files written by `write_schematic`: `pp-wrong.schem`, an `oak_fence` pair along x with
every side false except `north=true` on the first, and `pp-stone.schem`, one stone.

```
>>> //world world_minecraft:overworld
>>> //placement pos1
>>> /clearclipboard
>>> //schem load pp-wrong.schem
>>> //pos1 500,-60,500
>>> //paste
The clipboard has been pasted at (500, -60, 500)2 blocks affected...
>>> execute if block 500 -60 500 minecraft:oak_fence[east=false,north=true]
Test failed
>>> setblock 510 -60 510 minecraft:oak_fence
>>> /clearclipboard
>>> //schem load pp-stone.schem
>>> //pos1 511,-60,510
>>> //paste
>>> execute if block 510 -60 510 minecraft:oak_fence[east=true]
Test passed
```

Readback of 500..501 through `//copy` and `//schem save`, read with `read_schematic`:

```
Cell(x=0, y=0, z=0) minecraft:oak_fence[east=true,north=true,south=false,waterlogged=false,west=false]
Cell(x=1, y=0, z=0) minecraft:oak_fence[east=false,north=false,south=false,waterlogged=false,west=true]
```

Then, in the same session:

```
>>> //perf neighbors off
Side effect "Neighbors" set to Off
>>> //perf update off
Side effect "Update" set to Off
>>> /clearclipboard
>>> //schem load pp-wrong.schem
>>> //pos1 504,-60,504
>>> //paste
>>> execute if block 504 -60 504 minecraft:oak_fence[east=false,north=true,south=false,west=false]
Test passed
>>> execute if block 505 -60 504 minecraft:oak_fence[east=false,north=false,south=false,west=false]
Test passed
>>> setblock 516 -60 516 minecraft:oak_fence
>>> /clearclipboard
>>> //schem load pp-stone.schem
>>> //pos1 517,-60,516
>>> //paste
>>> execute if block 516 -60 516 minecraft:oak_fence[east=false]
Test passed
```

`//perf` with no arguments prints the table without marking which value is active, so the
confirmation to check is the `Side effect "<name>" set to Off` answer. Whether the setting
survives a server restart was not tested; the session sets it at every start, so it does not
matter. The probe container was stopped afterwards and its probe files removed.

## End state

- `fixtures/` is an importable, type-checked, linted package that is not in the wheel. It holds
  the step 5 structures, the fence pair builders, an RCON client, the container lifecycle and the
  paste session.
- `fixtures/server/compose.yaml` brings up Fabric 26.2 with fabric-api `0.160.0+26.2`, WorldEdit
  `7.4.5` and loader `0.19.5`, RCON on `127.0.0.1:25575`, EULA accepted, a flat world, and a
  bind-mounted `fixtures/server/data/` that git ignores.
- `uv run pytest -m paste` on a machine with Docker brings the server up if it is not running,
  and passes:
  - T1 for a solid stone cube and a hollow stone box: the WorldEdit save of the pasted region
    reads back with `blocks == relative_cells(grid)`, `size` equal to the grid's bounds, and
    `data_version == 4903`;
  - T2 for an `oak_fence` pair and for the same pair with a false `north=true` in the blueprint:
    the readback equals the hand-written finalized grid, `east=true` on the west fence and
    `west=true` on the east one, every other side false.
- On a machine without Docker, `uv run pytest -m paste` skips with a reason that names Docker.
- `uv run pytest -m "not paste and not assets"` never starts a container and still passes, with
  new fast tests for the RCON packet codec and handshake, the owned-property table, the T2 state
  strip, the session-start handshake, and the compose file's drop pin.
- `tests/test_schematic_roundtrip.py` imports its structures from `fixtures.structures` and its
  test count is unchanged apart from the added fence pair fixture.
- Nothing under `src/baumeister/` imports `fixtures`.

## Not doing

- **The GitHub Actions paste workflow.** DV3; written out in Migration notes for the owner.
- **The finalizer.** Step 7. T2's expected grids are written by hand with `Grid.set_finalized`.
- **Pasting any family other than fences.** Step 7 adds walls, panes, stairs and doors one commit
  at a time, each through both lanes, by adding builders to `fixtures/structures.py` and cases to
  `tests/test_paste.py`. Doors in particular need their own T2 procedure (both halves, and no air
  under them), which step 7 settles.
- **A remove-and-re-place second sweep in T2.** P7 shows it repairs wrong explicit states, but
  stripping owned properties before the first placement already avoids them, and the sweep breaks
  doors. Not needed for fences; step 7 can add it if a family needs it.
- **The D2-style nudge.** Proven ineffective (DV1).
- **Host UID mapping for other machines.** The image writes as uid 1000, which matches this
  machine. A CI runner with another uid is the workflow's problem (research Q5), recorded in
  Migration notes.
- **Editing ADR-022, the decisions doc or the work order.** This run writes code and tests. The
  Ledger lines this plan owes are listed in Migration notes for whoever updates the status table.
- **Tearing down the world or removing forceloads.** The areas are fixed and few; leftovers are
  cleared before use (D-P7).

## Approach

Three modules and one seam.

```
fixtures/
  __init__.py      the developer-side package: never shipped, never imported by src/
  structures.py    the step 5 builders, FIXTURES, and the fence pair builders
  rcon.py          the protocol: packets, auth, command -> str
  container.py     docker compose up / stop / logs, and what the server exposes
  paste.py         PasteSession: the one stateful object over the console
  server/
    compose.yaml
    data/          gitignored: server jar, libraries, mods, world, WorldEdit config
```

**The seam is `PasteSession`.** WorldEdit's console actor is shared by every RCON connection
(F12), and its state (world override, placement mode, side effects, clipboard, positions) decides
whether a command means what the test thinks it means. So exactly one object owns it. It is
opened once per pytest session, sets that state explicitly, and offers three verbs in the
relative frame the reader already speaks:

- `paste(grid, corner, name)`: T1. Write the file into the bind mount, load it, wait, paste so
  the grid's minimum corner lands on `corner`, read back.
- `place(grid, corner, name)`: T2. `/setblock` each cell with its owned properties stripped, in
  `Grid.blocks()` order (bottom-up, then z, then x), read back.
- `readback(corner, size, name)`: select the box, `//copy`, save, wait, read.

Both lanes clear and forceload the area first. T1 and T2 are then two-line tests over the
session, and step 7 widens them by adding structures, not by touching the session.

**The owned set is one table in the registry.** `families.py` gains D7 as data, keyed by the
family enum. The fixture's T2 strip reads it through `Registry.family`; step 7's finalizer reads
the same table to decide what to recompute. If the two ever disagree, T2 stops being an oracle,
which is why there is only one copy.

**Everything compares in the relative frame.** `read.blocks` against `relative_cells(grid)`,
never world coordinates (research F4, step 5 D-P4, confirmed by P3). The world corner a test
chooses only matters to the session.

Prior art: `src/baumeister/schematic/reader.py` and `src/baumeister/registry/table.py` for error
messages that say what was found and what was expected; `src/baumeister/drop.py` for `Final`
constants; `tests/test_registry_assets.py:18-23` for a lane fixture that skips with the fix in its
reason; `scripts/gen_registry.py` for driving Docker with `subprocess` from Python under pyright
strict.

## Phase 1: The `fixtures` package and the owned-property table

Makes `fixtures/` real and gives T2 its one source for what to strip. It comes first because
both later phases import from it, and it is fully proved by the fast suite. Two missions with
disjoint write sets.

### Changes

#### The package and its wiring

**File**: `fixtures/__init__.py` (new)
**Change**: a module docstring only: developer-side structures and the paste fixture; never
shipped in the wheel; nothing under `src/baumeister/` imports it (ADR-021).

**File**: `fixtures/structures.py` (new)
**Change**: move `STONE`, `FAMILIES`, `WIDE_PALETTE`, the nine builders and `FIXTURES` out of
`tests/test_schematic_roundtrip.py` verbatim, docstrings included. Add two T2 structures and their
finalized expectations, and register `fence_pair` in `FIXTURES` as `"a fence pair"` so the round
trip covers it:

```python
FENCE: Final = "oak_fence"


def fence_pair() -> Grid:
    """Two oak fences side by side along x, as a blueprint writes them: completed by the registry,
    so every side is explicitly false until the finalizer says otherwise."""


def fence_pair_claiming_a_side() -> Grid:
    """The same pair, but the blueprint wrote `north=true` on the west fence with nothing to its
    north. D7 says the finalizer overrides it, so its finalized form is `fence_pair_finalized`."""


def fence_pair_finalized() -> Grid:
    """What the finalizer must produce for either pair: `east=true` on the west fence, `west=true`
    on the east fence, every other side false. Written with `Grid.set_finalized` over
    `fence_pair()` until step 7's finalizer exists."""
```

The pair sits at `(0, 0, 0)` and `(1, 0, 0)`.

**File**: `tests/test_schematic_roundtrip.py`
**Change**: import `FIXTURES`, `STONE`, `WIDE_PALETTE`, `solid_cube`, `hollow_box` and
`more_states_than_one_varint_byte` from `fixtures.structures`; keep every test body as is.

**File**: `pyproject.toml`
**Change**: three lines of wiring, nothing else.

```toml
[tool.ruff]
src = ["src", "tests", "fixtures"]

[tool.pyright]
include = ["src", "tests", "scripts", "fixtures"]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
```

#### The owned-property table

**File**: `src/baumeister/registry/families.py`
**Change**: D7 as data, next to the enum it is keyed by.

```python
FINALIZER_OWNED: Final[Mapping[ShapeFamily, frozenset[str]]] = MappingProxyType(
    {
        ShapeFamily.FENCE: frozenset(SIDES),
        ShapeFamily.PANE: frozenset(SIDES),
        ShapeFamily.WALL: frozenset({*SIDES, "up"}),
        ShapeFamily.STAIRS: frozenset({"shape"}),
        ShapeFamily.DOOR: frozenset({"hinge"}),
    }
)


def owned_properties(family: ShapeFamily) -> frozenset[str]:
    """The properties the finalizer recomputes for a family and overrides whatever the blueprint
    wrote (D7). Empty for every family it leaves alone.

    The paste fixture strips exactly these before `/setblock` so the game computes them too;
    that is what makes T2 an oracle, so this is the only copy."""
```

**File**: `src/baumeister/registry/__init__.py`
**Change**: export `FINALIZER_OWNED` and `owned_properties`.

**File**: `tests/test_shape_families.py`
**Change**: add tests: the table has exactly the five D7 families; fence and pane own the four
sides and nothing else; wall owns the sides and `up`; stairs own `shape` and not `facing` or
`half`; door owns `hinge` and not `facing`, `half`, `open` or `powered`; `FULL`, `SLAB`,
`TRAPDOOR` and `OTHER` own nothing; and, against `default_registry()`, every owned property of
`oak_fence`, `glass_pane`, `iron_bars`, `cobblestone_wall`, `oak_stairs` and `oak_door` is a
property that block really has.

### Success criteria

Automated:

- [x] `uv run pytest tests/test_schematic_roundtrip.py tests/test_shape_families.py` passes
- [x] `uv run pytest -m "not paste and not assets"` passes, with the round-trip parametrized count
  one higher per test than before (the fence pair)
- [x] `uv run pyright` is clean, and `grep -n '"fixtures"' pyproject.toml` prints the pyright
  `include` and ruff `src` lines
- [x] `uv run ruff check .` and `uv run ruff format --check .` are clean
- [x] `grep -rn "fixtures" src/baumeister` prints nothing
- [x] `grep -n "def solid_cube" tests/test_schematic_roundtrip.py` prints nothing

### Missions

- M1 · lift the structures into `fixtures/`
  class: specified · deterministic
  taste: low · difficulty: low
  writes: `fixtures/__init__.py`, `fixtures/structures.py`, `tests/test_schematic_roundtrip.py`,
  `pyproject.toml`
  pattern: `tests/test_schematic_roundtrip.py` (the code being moved)
  forbid: `src/`, `uv.lock`, `.github/`, `docs/`; no new dependency
  stop: Phase 1 Automated criteria
  depends on: none
- M2 · the owned-property table
  class: specified · deterministic
  taste: low · difficulty: low
  writes: `src/baumeister/registry/families.py`, `src/baumeister/registry/__init__.py`,
  `tests/test_shape_families.py`
  pattern: `src/baumeister/registry/families.py` (constants and the enum it keys on)
  forbid: `src/baumeister/data/`, `pyproject.toml`, any other module under `src/`
  stop: Phase 1 Automated criteria
  depends on: none

## Phase 2: The server, the RCON client and the paste session

Everything the paste lane needs, proved as far as a machine without a container can prove it:
the protocol against an in-process fake server, the session handshake against a scripted
console, the T2 strip against the registry, and the compose pin against `DROP`.

### Changes

#### The server

**File**: `fixtures/server/compose.yaml` (new)
**Change**: the P8 compose file, pinned, with RCON bound to loopback.

```yaml
name: baumeister-paste
services:
  mc:
    image: itzg/minecraft-server:java25
    environment:
      EULA: "TRUE"
      TYPE: FABRIC
      VERSION: "26.2"
      FABRIC_LOADER_VERSION: "0.19.5"
      MODRINTH_PROJECTS: "fabric-api:0.160.0+26.2,worldedit:7.4.5"
      ENABLE_RCON: "true"
      RCON_PASSWORD: "baumeister"
      ONLINE_MODE: "false"
      LEVEL_TYPE: "minecraft:flat"
      GENERATE_STRUCTURES: "false"
      SPAWN_MONSTERS: "false"
      SPAWN_PROTECTION: "0"
      MEMORY: "2G"
    ports:
      - "127.0.0.1:25575:25575"
    volumes:
      - ./data:/data
```

The image tag is pinned by name, not digest; the research's digest is recorded in
`fixtures/container.py`'s docstring as the one proven.

**File**: `.gitignore`
**Change**: add `fixtures/server/data/` under a comment naming it the paste fixture's downloaded
server and world (ADR-013).

#### The RCON client

**File**: `fixtures/rcon.py` (new)
**Change**: the Source RCON protocol as Minecraft speaks it. Pure codec functions plus a client.

```python
AUTH: Final = 3
COMMAND: Final = 2
AUTH_REJECTED: Final = -1


class FixtureError(Exception):
    """The paste fixture could not do what a test asked of it."""


class RconError(FixtureError):
    """The connection failed, closed, or answered something that is not an RCON packet."""


class RconAuthFailed(RconError):
    """The server answered the login with request id -1: the password is wrong."""


def encode_packet(request_id: int, kind: int, body: str) -> bytes:
    """Little-endian length, request id, type, UTF-8 body, two NULs."""


def decode_packet(payload: bytes) -> tuple[int, int, str]:
    """The inverse of everything after the length prefix. Raises RconError on a short payload
    or a missing terminator."""


class RconClient:
    @classmethod
    def connect(cls, host: str, port: int, password: str, timeout: float = 10.0) -> RconClient:
        """Opens the socket and logs in. RconAuthFailed on id -1, RconError otherwise."""

    def command(self, text: str) -> str:
        """One command, one response packet, the body decoded as UTF-8 with replacement.

        Reads exactly the length the prefix announces, looping on short reads. Raises RconError
        when the response's request id is not the one sent. Every command the fixture sends
        answers in well under one 4096-byte packet, so multi-packet responses are not handled."""

    def close(self) -> None: ...
    def __enter__(self) -> RconClient: ...
    def __exit__(self, *exc: object) -> None: ...
```

Request ids count up from 1 per client.

#### The container

**File**: `fixtures/container.py` (new)
**Change**: the compose lifecycle and the three things the server exposes to tests: the RCON
address, the password, and the host path WorldEdit reads and writes schematics in.

```python
SERVER_DIR: Final = Path(__file__).parent / "server"
COMPOSE_FILE: Final = SERVER_DIR / "compose.yaml"
DATA_DIR: Final = SERVER_DIR / "data"
SCHEMATICS_DIR: Final = DATA_DIR / "config" / "worldedit" / "schematics"
SERVICE: Final = "mc"

RCON_HOST: Final = "127.0.0.1"
RCON_PORT: Final = 25575
RCON_PASSWORD: Final = "baumeister"

START_TIMEOUT: Final = 900.0
RCON_TIMEOUT: Final = 120.0
LOG_TAIL: Final = 50


def docker_unavailable() -> str | None:
    """None when `docker` is on PATH and `docker info` succeeds; otherwise the reason, phrased
    so a skip message can end with the fix."""

def is_running() -> bool:
    """`docker compose -f COMPOSE_FILE ps --status running -q` printed a container id."""

def start() -> None:
    """Creates DATA_DIR on the host first, so the bind mount is owned by the developer rather
    than by the Docker daemon, then `docker compose -f COMPOSE_FILE up -d --wait` with
    START_TIMEOUT. The first run pulls a 1.25 GB image and downloads about 80 MB of server and
    mods. Raises FixtureError carrying the command's stderr and `logs()` on failure."""

def stop() -> None:
    """`docker compose -f COMPOSE_FILE stop`. Never `down -v`: the world and the downloads
    stay."""

def logs() -> str:
    """The last LOG_TAIL lines of the service's log, for attaching to a failure."""

def wait_for_rcon() -> RconClient:
    """Connects, logs in and sends `list` until it answers, within RCON_TIMEOUT. The image's
    healthcheck pings 25565, which can come up before RCON does (P8)."""
```

#### The paste session

**File**: `fixtures/paste.py` (new)
**Change**: the seam. Signatures, the handshake and the invariants; the bodies are the procedure
in D-P7, D-P8 and Approach.

```python
class Console(Protocol):
    def command(self, text: str) -> str: ...


WORLD: Final = "world_minecraft:overworld"
GROUND_Y: Final = -60
LOAD_TIMEOUT: Final = 30.0
SAVE_TIMEOUT: Final = 30.0
POLL_INTERVAL: Final = 0.1

HANDSHAKE: Final[tuple[tuple[str, str], ...]] = (
    (f"//world {WORLD}", "Set the world override"),
    ("//placement pos1", "Now placing at pos #1"),
    ("//perf neighbors off", 'Side effect "Neighbors" set to Off'),
    ("//perf update off", 'Side effect "Update" set to Off'),
)


class PasteFailed(FixtureError):
    """The server answered a command with something other than success. Names the command,
    the answer, and what was expected."""


def placement_state(state: BlockState, registry: Registry) -> BlockState:
    """The state T2 hands `/setblock`: `state` without the properties its family's finalizer
    owns, so the game computes them from the neighbours (DV1). Every other property is kept,
    including ones the blueprint set to their default."""


class PasteSession:
    def __init__(
        self, console: Console, schematics: Path, registry: Registry, logs: Callable[[], str]
    ) -> None: ...

    def open(self) -> None:
        """Sends HANDSHAKE in order and raises PasteFailed at the first answer that does not
        contain its expected text. Must run before any other verb and after every server
        start: the world override does not survive a restart (P8), and without the two side
        effects off a paste repairs connection states and T1 stops testing the writer (DV2)."""

    def paste(self, grid: Grid, corner: Cell, name: str) -> Schematic:
        """T1. Prepares the area, writes `<name>.schem` into `schematics` with write_schematic,
        `/clearclipboard`, `//schem load <name>.schem`, polls `//size -c` until it no longer says
        the clipboard is empty, sets pos1 to `corner - bounds.min` (so the file's Offset lands
        the minimum corner on `corner`), `//paste`, then `readback`."""

    def place(self, grid: Grid, corner: Cell, name: str) -> Schematic:
        """T2. Prepares the area, then `setblock x y z <placement_state>` for each cell in
        `grid.blocks()` order translated so the minimum corner is `corner`; every answer must
        start with "Changed the block". Then `readback`."""

    def readback(self, corner: Cell, size: Size, name: str) -> Schematic:
        """pos1 `corner`, pos2 `corner + size - 1`, `//copy`, delete `<name>-back.schem` if
        present, `//schem save <name>-back.schem -f`, poll until the file exists, its size is the
        same across two polls, and read_schematic succeeds; returns that Schematic."""

    def _prepare(self, corner: Cell, size: Size) -> None:
        """`forceload add` over the box's x and z, then `//set air` over the box grown by one
        cell on x and z and one cell up, never below `corner.y` (D-P7)."""
```

Timeouts in `paste` and `readback` raise `PasteFailed` whose message includes `logs()`.
WorldEdit coordinates are sent as `//pos1 x,y,z`; vanilla ones as `setblock x y z`.

#### Fast tests

**File**: `tests/test_fixtures_rcon.py` (new)
**Change**: `encode_packet` then `decode_packet` round-trips id, type and a non-ASCII body; a
payload with no terminator or shorter than ten bytes raises `RconError`; against a fake RCON
server on a thread bound to `127.0.0.1:0` that accepts one password and echoes commands:
`connect` with the right password then `command("list")` returns the echo, the wrong password
raises `RconAuthFailed`, and a response delivered in two `send` calls is still read whole.

**File**: `tests/test_fixtures_paste.py` (new)
**Change**: `placement_state` against `default_registry()`: a completed `oak_fence` becomes
`minecraft:oak_fence[waterlogged=false]`; `oak_fence[north=true]` completed becomes the same;
completed `oak_stairs[facing=east,half=top]` keeps `facing`, `half` and `waterlogged` and loses
`shape`; completed `cobblestone_wall` loses the four sides and `up`; completed `oak_door` loses
only `hinge`; `stone` is unchanged. `PasteSession.open` against a scripted console: sends
exactly the four HANDSHAKE commands in order when every answer matches, and raises `PasteFailed`
naming `//perf neighbors off` when that answer is `Unknown command`, sending nothing after it.

**File**: `tests/test_fixtures_server.py` (new)
**Change**: the compose file's `VERSION` equals `DROP` (read the file as text and match
`VERSION: "<drop>"`, no YAML dependency); the compose file names `worldedit:` and binds RCON to
`127.0.0.1`; `container.RCON_PORT` and `container.RCON_PASSWORD` are the values in the compose
file.

### Success criteria

Automated:

- [x] `uv run pytest tests/test_fixtures_rcon.py tests/test_fixtures_paste.py tests/test_fixtures_server.py` passes
- [x] `uv run pytest -m "not paste and not assets"` passes and `docker ps --filter name=baumeister-paste -q` prints nothing afterwards
- [x] `uv run pyright` and `uv run ruff check .` and `uv run ruff format --check .` are clean
- [x] `git check-ignore fixtures/server/data/probe` prints the path
- [x] `docker compose -f fixtures/server/compose.yaml config -q` exits 0
- [x] `grep -rn "fixtures" src/baumeister` prints nothing

### Missions

- M3 · server, RCON client, container lifecycle, paste session
  class: specified · deterministic
  taste: med · difficulty: med
  writes: `fixtures/server/compose.yaml`, `.gitignore`, `fixtures/rcon.py`,
  `fixtures/container.py`, `fixtures/paste.py`, `tests/test_fixtures_rcon.py`,
  `tests/test_fixtures_paste.py`, `tests/test_fixtures_server.py`
  pattern: `scripts/gen_registry.py` (subprocess and Docker under pyright strict),
  `src/baumeister/schematic/reader.py` (error voice)
  forbid: `src/`, `pyproject.toml`, `uv.lock`, `.github/`, `docs/`; no new dependency; no test in
  this mission may start a container
  stop: Phase 2 Automated criteria
  depends on: M1, M2

## Phase 3: The paste lane, T1 and T2

The done-condition: a real server, a cube through T1, a fence pair through T2. The first phase
that needs Docker, and the one that finds out whether the session's procedure matches the game.
If a readback disagrees, the builder fixes the session (`fixtures/paste.py`,
`fixtures/container.py`), never the expected grids, and reports what the game did.

### Changes

**File**: `tests/conftest.py`
**Change**: one session-scoped fixture, requested only by paste tests.

```python
@pytest.fixture(scope="session")
def paste_session() -> Iterator[PasteSession]:
    """Skips with "docker is not available (<reason>); install Docker and start the daemon to run
    the paste lane" when `docker_unavailable()` gives a reason. Starts the server only when it is
    not already running, waits for RCON, opens the session, yields it, closes the client, and
    stops the server only if this fixture started it (D-P6)."""
```

**File**: `tests/test_paste.py` (new)
**Change**: `pytestmark = pytest.mark.paste`. Corners are module constants, one per case, on
`y = GROUND_Y`, at least 64 blocks apart on x and never reused by another test. Each case's file
name is its id with spaces replaced by hyphens (`a fence pair` writes `a-fence-pair.schem` and
reads back `a-fence-pair-back.schem`).

```python
T1_CASES: Final = {"a solid cube": solid_cube, "a hollow box": hollow_box}
T2_CASES: Final = {
    "a fence pair": fence_pair,
    "a fence pair claiming a side": fence_pair_claiming_a_side,
}
```

- `test_t1_a_pasted_structure_reads_back_as_written`, parametrized over `T1_CASES`:
  `read = paste_session.paste(grid, corner, slug)`; assert `read.data_version == DATA_VERSION`,
  `read.size == Size(*bounds.size)`, `read.blocks == relative_cells(grid)`.
- `test_t2_the_game_connects_a_placed_structure_as_the_finalizer_does`, parametrized over
  `T2_CASES`: `read = paste_session.place(grid, corner, slug)`; assert
  `read.data_version == DATA_VERSION` and `read.blocks == relative_cells(fence_pair_finalized())`.

Assertion failures print both mappings; no custom diffing.

### Success criteria

Automated:

- [x] `uv run pytest -m paste -v` passes 4 tests (2 T1, 2 T2) and skips none, on this machine
- [x] Running `uv run pytest -m paste` a second time right after passes again (areas are cleared,
  stale files are replaced)
- [x] With the server started beforehand by
  `docker compose -f fixtures/server/compose.yaml up -d --wait`, `uv run pytest -m paste` passes
  and `docker compose -f fixtures/server/compose.yaml ps --status running -q` still prints an id
  afterwards; without it, that command prints nothing afterwards
- [x] `uv run pytest -m "not paste and not assets"`, `uv run pyright`, `uv run ruff check .`,
  `uv run ruff format --check .` all clean
- [x] `git status --porcelain fixtures/server/data` prints nothing

Manual:

- [ ] With the Docker daemon stopped (or `docker` off `PATH`), `uv run pytest -m paste` reports 4
  skipped with the Docker reason and no error

### Missions

- M4 · the paste lane
  class: specified · deterministic
  taste: low · difficulty: med
  writes: `tests/conftest.py`, `tests/test_paste.py`, and fixes to `fixtures/paste.py` and
  `fixtures/container.py` when the real server disagrees with Phase 2's procedure
  pattern: `tests/test_registry_assets.py` (a lane fixture that skips with the fix)
  forbid: `src/`, `fixtures/structures.py` expected grids, `pyproject.toml`, `.github/`, `docs/`;
  never `docker compose down -v`; never mark a paste test xfail or skip to get green
  stop: Phase 3 Automated criteria
  depends on: M3

## Validation Commands

In order, fastest first:

- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run pyright`
- `uv run pytest -m "not paste and not assets"` (the fast suite; must not start a container)
- `uv run pytest tests/test_schematic_roundtrip.py tests/test_shape_families.py tests/test_fixtures_rcon.py tests/test_fixtures_paste.py tests/test_fixtures_server.py`
- `grep -rn "fixtures" src/baumeister` (expect no output)
- `docker compose -f fixtures/server/compose.yaml config -q`
- `uv run pytest -m paste -v` (the paste lane: Docker required, 4 passed. About 30 s with the
  image pulled and `fixtures/server/data/` warm, a few minutes on a cold machine. This step is
  the fixture, so this lane is required.)
- `git status --porcelain fixtures/server/data` (expect no output)

The assets lane is omitted: nothing here touches the asset cache or the version pin's counts. No
expensive final-gate check (production build) is configured for this repo, so none is run.

## Testing

- **Fast suite, the seams without Docker.** The codec and handshake of `fixtures/rcon.py` against
  an in-process fake server (no prior art in the repo; a `socketserver` or plain `socket` thread
  is enough). `PasteSession.open` against a scripted `Console`, which is why the session takes a
  protocol rather than the client. `placement_state` and `owned_properties` against the real
  committed registry, as `tests/test_shape_families.py` and `tests/test_registry.py` already do.
  The compose pin as text.
- **Paste lane, the procedure against the game.** Four cases in `tests/test_paste.py` over one
  session-scoped fixture. T1 and T2 assertions are relative-frame equalities, the same shape as
  the step 5 round trip (`tests/test_schematic_roundtrip.py`), so a failure diff reads the same
  way.
- **What step 7 adds.** A builder and its finalized expectation in `fixtures/structures.py`, and a
  case in each of `T1_CASES` and `T2_CASES`. If a family needs a different T2 placement procedure
  (doors), it is a new verb on `PasteSession`, not a branch inside `place`.
- Phase 1 and Phase 2 tests are written before their implementations; Phase 3's tests are the
  implementation.

## Migration notes

- **First run downloads.** The first `uv run pytest -m paste` on a machine pulls
  `itzg/minecraft-server:java25` (1.25 GB) unless present, and fills `fixtures/server/data/` with
  the server jar, libraries, Fabric, fabric-api and WorldEdit (about 80 MB) plus the world. None
  of it is committed (ADR-013). Deleting `fixtures/server/data/` resets the world.
- **Ledger lines owed** in `docs/work/p1.md`, for whoever updates the status table:
  - `2026-09-16 T2 does not nudge. /setblock recomputes every property the argument leaves out and
    keeps every one it names, so T2 places pre-finalize states with the finalizer-owned
    properties (D7) stripped; a neighbour nudge recomputes only the side facing it. Research
    2026-09-16-p1-s06, step 6 plan DV1.`
  - `2026-09-16 WorldEdit 7.4.5 pastes with neighbour updates on by default, so a paste repairs
    connection states. The paste session sends //perf neighbors off and //perf update off before
    anything else; T1 is writer fidelity only under that. Step 6 plan DV2, probe P10.`
  - `owed: the paste workflow in .github/workflows/ (D2) needs a push with the workflow scope;
    the step 6 plan's Migration notes carry the file.`
- **ADR-022's Context sentence** ("a WorldEdit paste stores block states exactly as written and
  runs no block updates") is true only with the side effects off. Flag for the owner; an amendment
  note is the owner's call.
- **The paste workflow, for the owner to add by hand** as `.github/workflows/paste.yml`:

```yaml
name: paste

on:
  workflow_dispatch:
  push:
    branches: [main]

jobs:
  paste:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v5
        with:
          enable-cache: true
      - uses: actions/cache@v4
        with:
          path: fixtures/server/data
          key: paste-server-${{ hashFiles('fixtures/server/compose.yaml') }}
      - run: uv python install
      - run: uv sync --locked
      - run: uv run pytest -m paste -v
```

  The image writes as uid 1000, and a hosted runner's user may not be uid 1000. If the first run
  fails on permissions under `fixtures/server/data`, pass the runner's `id -u` and `id -g` as the
  image's `UID` and `GID` through a compose override file in the workflow, not in the committed
  compose file. Unverified; research Q5.
- **Rollback.** Revert the commit. Nothing outside `fixtures/`, `tests/`, `pyproject.toml`,
  `.gitignore` and the additive `families.py` table changes, and `fixtures/server/data/` can be
  deleted by hand.

## Manual test steps

1. `uv run pytest -m paste -v` with Docker running and no server up. Expect the server to start
   (first time, a few minutes), 4 passed, and `docker ps` to show no `baumeister-paste` container
   afterwards.
2. `docker compose -f fixtures/server/compose.yaml up -d --wait`, then `uv run pytest -m paste`
   twice. Expect both runs to pass in well under a minute and the container still running.
3. Optional check by eye (no game client: port 25565 is not published, by design): read the T2
   readback file with
   `uv run python -c "from pathlib import Path; from baumeister.schematic import read_schematic; print(read_schematic(Path('fixtures/server/data/config/worldedit/schematics/a-fence-pair-back.schem')).blocks)"`
   and see `east=true` on (0, 0, 0) and `west=true` on (1, 0, 0).
4. `docker compose -f fixtures/server/compose.yaml stop` when done. Add the Ledger lines and the
   paste workflow from Migration notes.
