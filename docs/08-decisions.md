# Decision records

Settled decisions with their rationale, ADR style: context, decision,
consequences. Do not reverse a recorded decision without a new fact;
record a superseding decision instead. Superseded records stay for the
history.

---

## ADR-001: Name: Baumeister

**Status:** accepted

**Context:** The name must survive contact with the public: pip-installable,
searchable, no trademark entanglement. Mojang's rules rule out anything
containing "Minecraft" or "Craft".

**Decision:** **Baumeister** (German for master builder). Free on PyPI at
decision time and rechecked September 2026. An unmaintained npm placeholder
and an unmaintained frontend kit of the same name exist and are not
conflicts.

**Consequences:** Some spelling friction for a US audience, accepted.
NOTICE.md carries the non-affiliation disclaimer.

---

## ADR-002: License: MIT

**Status:** accepted

**Decision:** MIT, copyright Christopher Gayle. Relicensing to Apache-2 for
new versions stays possible since the copyright holder holds it.

---

## ADR-003: Delivery is an interface; schematic files are the first implementation

**Status:** accepted, amended September 2026

**Context:** Live mode and the show are part of the full vision. Generation
must never depend on the game.

**Decision:** Every build records ordered placement events. A `Delivery`
interface consumes them. V1 ships one implementation, the Sponge v3 writer.
Live mode adds a GDMC-HTTP implementation. The show adds a Mineflayer bot.
Generation stays offline and deterministic in all three.

**Consequences:** Nothing gets retrofitted for live mode. The game is a
delivery target, never a generation dependency.

---

## ADR-004: No trained model; the coding agent is the loop

**Status:** accepted, amended by ADR-011

**Decision:** The generation brain is a coding agent writing Python
blueprints against the building API. No model training. Baumeister never
calls a model itself.

---

## ADR-005: Languages: Python engine, Node renderer, TypeScript studio and bot

**Status:** accepted, supersedes the Python-first-only record

**Context:** The original record allowed TypeScript only for a playback
bot. The renderer decision (ADR-014) puts a Node package in the core path,
and the studio reuses the same rendering library in the browser.

**Decision:** Python for the engine. A small Node package around deepslate
for textured renders, shelled out from Python. TypeScript for the studio
frontend and the eventual Mineflayer bot. One repository.

**Consequences:** Users need Python and Node. Every Claude Code user already
has Node. Process isolation means a renderer crash cannot take down a build.

---

## ADR-006: Platform: Java Edition, current drop

**Status:** accepted, supersedes the 1.21.x pin; see ADR-015

**Decision:** Java Edition only. Target the current stable drop (26.2,
DataVersion 4903 at time of writing). Import paths: WorldEdit and Axiom.
Litematica users convert.

---

## ADR-007: Renderer: deepslate, not a from-scratch rasterizer

**Status:** accepted, supersedes the pure-software-isometric record; see ADR-014

---

## ADR-008: Building API: primitives, techniques, material sets, escape hatch

**Status:** accepted, amended

**Decision:** Plain Python blueprints with no sandbox. Parameterized
primitives take material sets. Named techniques carry the community's
vocabulary. `set_blocks` and `get_block` are the escape hatch. A tiered
block registry bounds the default vocabulary. See `04-building-api.md`.

**Consequences:** Techniques are the quality lever and are code plus data.
Blueprints stay small, reviewable, and remixable. Determinism comes from a
seeded generator recorded in the manifest.

---

## ADR-009: Derive from a curated corpus; never redistribute

**Status:** accepted, amended by ADR-016

---

## ADR-010: Positioning: local, open source, personal

**Status:** accepted, public launch timing superseded by the
[2026-12-04 public release decision](decisions/2026-12-04-public-release.md).

**Decision:** Everything runs locally. No hosted service, no monetization.
Built for the owner and a few friends first. Open sourced with a hero
render once P4's gate passes. Docs are written public-ready from day one.

---

## ADR-011: The harness is the loop

**Status:** accepted, September 2026; amended 1 October 2026 by `decisions/2026-09-26-p5-evaluation.md` D5 as amended: the batch runner drives headless Claude Code as a subprocess, not the Agent SDK

**Context:** The original design specified a custom agent loop with its
own tools, sandbox, cost ceiling, and context management. Claude Code and
OpenCode provide all of that, both read the same `SKILL.md` from the same
paths, both view PNGs from disk, and both honor `AGENTS.md`. An MCP server
would add two config formats and a tighter image budget for nothing.

**Decision:** Baumeister ships a CLI, a skill, and knowledge files. No loop
code, no model calls, no sandbox, no MCP server. Renders are written to
disk and read by the agent's own tool. The repository doubles as a Claude
Code plugin marketplace; `baumeister init` installs the skill for OpenCode.
A batch runner on the Claude Agent SDK arrives with evaluation (P5) and
drives the harness rather than a model.

**Consequences:** Roughly half the planned engine is deleted. Capability
improves as harnesses and models improve. Constraints inherited from the
harnesses: one PNG per view under 2000 pixels and 500 KB; critique stays in
the primary agent in OpenCode; skill frontmatter limited to the fields both
harnesses accept. See `10-harness.md`.

---

## ADR-012: Own the exporter and the state finalizer

**Status:** accepted, September 2026

**Context:** `mcschematic` writes Sponge v2 only and stops at 1.21.5.
`litemapy` is GPL-3 and beta. `amulet-core` is no longer open source.
WorldEdit pastes block states exactly as stored and declined an update
command, so fence, wall, pane, stair-corner, and door states must be
correct in the file.

**Decision:** Baumeister writes Sponge v3 itself over an NBT library and
runs a state finalizer over the grid before export and before render.
Litematica output is out of scope. Axiom `.bp` is a later addition.

**Consequences:** One small writer to maintain. The finalizer is a real
component with its own tests. Both renderer and exporter see the same
finalized grid.

---

## ADR-013: Vanilla assets are downloaded at first run, never committed

**Status:** accepted, September 2026; amended by ADR-023 (the registry reads a derived table, the cache serves the renderer)

**Context:** Mojang's usage guidelines prohibit redistributing textures,
models, and blockstate JSON. The established pattern is to fetch the client
jar from Mojang's public version manifest and extract to a cache.

**Decision:** The CLI downloads the jar matching the target drop on first
run, extracts blockstates, models, and textures to a user cache, and the
registry and renderer read from there. Users may point at their own jar.

**Consequences:** First run needs network and about thirty seconds. The
repository contains no Mojang assets. The registry is always exact for the
target drop.

---

## ADR-014: Renderer: deepslate via a Node package

**Status:** accepted, September 2026

**Context:** Measured and surveyed in September 2026. mcbuild's numpy
rasterizer is MIT but approximates geometry with box templates and took
137 seconds per six-view sheet at 100 cubed. structura-render is the best
technical fit (full model JSON, real textures, about two seconds) but has
no license. deepslate is MIT, released within the week, resolves real
blockstate and model JSON, and deepslate-mcp proves headless PNG output
under Node with jar extraction. Chunky, Blender, and world mappers are the
wrong shape. A from-scratch Python model loader is 1,500 to 2,000 lines
plus a long fidelity tail.

**Decision:** A small Node package around deepslate, driven by the CLI
over a subprocess, renders textured views. Pure Python renders flat
projections. If structura-render gains a permissive license it is
reconsidered as a drop-in replacement.

**Consequences:** A native headless-gl dependency that needs a pinned Node
version and one system package on Linux CI. In exchange: wiki-grade
fidelity, a maintained upstream, and the same engine for the studio viewer.

---

## ADR-015: Version policy: track the current drop, one at a time

**Status:** accepted, September 2026

**Context:** Mojang ships about three drops a year with year-based names.
A version pinned once goes stale within months.

**Decision:** One DataVersion constant, bumped per drop as a routine
commit. Assets follow the constant. No multi-version support. Manifests
record the drop a run was built for.

**Consequences:** Old runs stay interpretable. Users on older servers
import through WorldEdit's own version handling or wait.

---

## ADR-016: Curated corpus with provenance; techniques from text

**Status:** accepted, September 2026

**Context:** GrabCraft hosts no files. Planet Minecraft and Abfielder
prohibit systematic extraction. minecraft-schematics.com is clean but
small. Geometric technique mining has been tried in the literature without
producing named techniques, while the community has already written the
vocabulary down.

**Decision:** The corpus is a local, gitignored folder of hand-curated
builds with a provenance line each. It is used for palettes, proportion
statistics, retrieval cards, exemplar renders, and technique validation.
Techniques come from written builder knowledge and are implemented as
code. Exemplar renders ship only with the builder's permission. No
scraping of sites that prohibit it, and no use of undocumented public
datasets.

**Consequences:** The data pipeline shrinks and moves after evaluation.
The technique library moves earlier, into the building API phase.

---

## ADR-017: Evaluation: fixed prompts, lint, and the GDMC rubric

**Status:** accepted, September 2026

**Decision:** A fixed benchmark set of about ten prompts, a build lint
with scored checks, and a human rubric adapted from the GDMC competition.
Every gate from P3 on is stated in these terms. The owner is the human
judge. See `09-evaluation.md`.

---

## ADR-018: Studio: local web app served by the CLI

**Status:** accepted, September 2026

**Decision:** `baumeister ui` serves a small Python server over the run
directories and a SQLite index, with a TypeScript frontend using deepslate
for the interactive viewer. Run directories are the source of truth; the
index is rebuildable. Remix goes through a skill that starts from an
existing blueprint. Favorites feed the data pipeline. See
`11-studio-and-live.md`.

---

## ADR-019: Live mode transport: GDMC-HTTP first, Mineflayer for the show

**Status:** accepted, September 2026

**Context:** Editing in place needs instant placement and world read-back.
A visible bot is slow and cannot read the world well, but it is the
spectacle.

**Decision:** Live mode delivers through the GDMC-HTTP Fabric mod using
the GDPC Python client. The prompt channel is the terminal first; an
in-game chat bridge is later. The show is a separate Mineflayer delivery
implementation replaying placement events. The owner's Java client setup
(Fabric with WorldEdit, Axiom, and GDMC-HTTP) is deferred until live mode
starts; see ADR-021.

---

## ADR-020: Repository layout and tooling

**Status:** accepted, September 2026; amended 16 September 2026: runtime data
(palette tiers, the registry table, style palettes, the technique catalog)
lives under `src/baumeister/data/` so a pip install can read it, and the
top-level `data/` is retired

**Decision:** One repository. `src/baumeister/` (Python 3.12+, uv, ruff,
pyright, pytest), `renderer/` (Node, pinned version), `studio/`
(TypeScript), `skills/baumeister/` plus sibling workflow skills, `data/`,
`benchmarks/`, `docs/`, `.claude-plugin/marketplace.json`. `runs/` and
`corpus/` are gitignored. No code comments unless the code cannot explain
itself.

---

## ADR-021: Paste validation through a headless server fixture; client deferred

**Status:** accepted, September 2026; readback and proof structure superseded by ADR-022

**Context:** The P1 gate needs proof that exported schematics paste
correctly with every block state intact. Verifying that by hand requires
installing the game client and mods and eyeballing the result, and it is
not repeatable. Generation must never depend on the game, but a test
fixture is a different thing from a dependency.

**Decision:** A headless Fabric server with WorldEdit and GDMC-HTTP runs in
Docker as a test fixture (itzg/minecraft-server image, compose file in the
repository). A test loads and pastes a schematic through RCON, reads the
placed region back through GDMC-HTTP, and compares it to the finalized
grid state for state. The fixture runs locally and in CI. The game client
is not installed until live mode begins. Renders from deepslate serve as
the visual check on block-state correctness in the meantime.

**Consequences:** The P1 gate is automated and stronger than a manual
paste. The fixture needs Docker and a Java runtime inside the container,
downloaded at first run and cached. The server accepts Mojang's EULA on the
owner's behalf for private use. No generation code path touches the
fixture.

---

## ADR-022: Fixture readback through WorldEdit; two paste lanes

**Status:** accepted, 15 September 2026, supersedes the readback and proof
structure of ADR-021

**Context:** ADR-021 reads the pasted region back through GDMC-HTTP. On 15
September 2026 GDMC-HTTP's newest release (1.8.4, May 2026) targets
1.21.11, three drops behind, with no 26.x build. WorldEdit for Fabric is
current to 26.2. Separately, a WorldEdit paste stores block states exactly
as written and runs no block updates, so pasting a file and reading it back
proves that the file survived the trip, not that the finalizer computed the
right states.

**Decision:** The fixture is a headless Fabric server with WorldEdit only.
Readback uses WorldEdit as the oracle: select the region, copy, save as
Sponge v3 over RCON, read the saved file from the container volume with our
reader, compare. The paste lane carries two tests. T1, writer fidelity: our
`.schem` pastes and reads back equal to the finalized grid. T2, finalizer
correctness: the structure's pre-finalize states are placed through
vanilla `/setblock`, each cell once with its finalizer-owned properties
left out so the game computes them, and later neighbours' shape updates
settle the earlier cells; the readback must equal our finalizer's output.
Doors are the one exception: `/setblock` computes no hinge, so a lower
half keeps its hinge and the upper half is sent bare for the game to
complete. Every finalized family passes both.
The P1 gate requires both. (Procedure amended 16 September 2026 after
the step 6 research probes P5 to P7: a nudge on an adjacent cell
recomputes only the side facing it, so it cannot be the mechanism.
See `docs/research/2026-09-16-p1-s06-paste-fixture.md`.)

**Consequences:** No GDMC-HTTP in the fixture and one mod fewer to wait
for on each drop. T2 is the only test that can falsify a connection rule,
so it is the proof the finalizer is judged by. WorldEdit's writer is
independent of ours, so the comparison is not a round trip through our own
code. The T2 placement procedure was verified against the game in step 6's
research and is implemented in `fixtures/paste.py`. ADR-019 (live mode over GDMC-HTTP) is
untouched but now carries a known lag risk to be revisited when live mode
starts.

---

## ADR-023: Registry from Mojang's data generator, committed as a derived table

**Status:** accepted, 15 September 2026, amends ADR-013

**Context:** Blockstate JSON in the client jar cannot yield a complete
registry. Checked against the 26.2 and 26.3 jars on 15 September 2026:
stair blockstates never mention `waterlogged`, fence multipart names only
`north=true`, walls never name `none`, and no file carries a default
state. Defaults live in game code. Mojang's server jar exposes them
through its data generator (`java -DbundlerMainClass=net.minecraft.data.Main
-jar server.jar --reports`), which writes `blocks.json` with every
property, every allowed value, and the default state flagged. Running that
at every user's first run would put a JVM in the generation path.

**Decision:** A developer runs the generator once per drop in a throwaway
Docker container and commits a compact derived table (block name,
properties with allowed values, default state, shape family) under the
package. The registry loads the table. Shape family is derived from the
property signature. An assets-lane test proves the committed table and the
cached blockstate files name the same block set, so a stale table fails
loudly. The asset cache (ADR-013) stays for the renderer and for that
cross-check. The table is regenerated in the same commit that bumps the
DataVersion constant (ADR-015).

**Consequences:** One data file per drop in the repository, a derived
artifact rather than a game asset. The registry is exact and needs no
network or JVM at runtime. The drop bump gains one script run.

---

## Index of decisions documents

Decisions settled for one piece of work live in `decisions/` and bind the
planner of every Factory run given them (see `docs/README.md`).

| Document | Date | Scope | Settles |
|---|---|---|---|
| `decisions/2026-09-16-p1-core.md` | 2026-09-16 | P1, all steps | Drop pin, fixture readback and paste lanes, registry source, Build contract, block state value, blueprint contract, finalizer precedence, data layout, asset cache, scaffold tooling |
| `decisions/2026-09-18-p2-renderer.md` | 2026-09-18, D4 amended 2026-09-20 | P2, all steps | Render set for the agent, cutaways and sections, default set and view grammar, defect-hunt gate, query in P2, headless-gl behind a spike, orthographic cameras, placeholder and coverage sheet, iterations, job contract, views.json, render tests and CI lanes. D4 amended: the gate bar is every defect found across at most three sealed passes, the hunter may be an agent |
| `decisions/2026-09-20-p3-building-api.md` | 2026-09-20 | P3, all steps | P2 closed by record, sealed agent writes the gate cottage, raw placements counted, cottage early and choosing the techniques, rooms derived from the grid, techniques as registered functions with a generated catalog, material sets and regions as values, lint as command and build step, TOML palettes, reference generator in P3, gate is lint clean plus rubric, technique sheet, entity textures, structural interior primitives plus `place`, free functions taking `b`, nine lint checks and rooms replacing the level heuristic, four roof families, model routing, the work order shape |
| `decisions/2026-09-22-p4-skill.md` | 2026-09-22 | P4, all steps | P4 is the customer experience and the P3 re-run is a measurement, the style file hand-authored and owner-reviewed, install from a checkout, the benchmark through a loop script, OpenCode on GLM 5.3 Flash, a fresh-eyes critic in Claude Code, a budget in builds with the last file built as the delivered one, one reference file canonical in the skill directory, one TOML style file read by agent and code, sealed protocol and routing and the grant, an instrument pass, no retrieve or exemplar step until P6, what `init` does, no hooks, which prompt where |
| `decisions/2026-09-26-p5-evaluation.md` | 2026-09-26 | P5, all steps | A model judge calibrated against the owner, anchors drafted and ratified, the gate's three columns and what reproducible means, the seal tightened and the baseline re-run, the runner running arms (on `claude -p`, D5 amended 2026-10-01), the carve share, lint scored per set, the compare command and the owner's pages, how the judge works, routing and the grant, how the phase closes |
| `decisions/2026-11-29-studio.md` | 2026-11-29 | Studio, all steps | Gallery plus review desk, runs registering their roots, benchmark sets as collections, remix as a procedure in the product skill, the owner's marks in the run directory, React with Vite built ahead, a new stdlib server, light pairwise picks, the viewer with a floor slider, always on for the owner, the functional gate, the browser lane, the look and its checkpoint, the seven steps, routing and the grant |
| `decisions/2026-12-04-public-release.md` | 2026-12-04 | Public release | Open-source the repository before the P4 rubric gate is asserted, superseding ADR-010's launch timing |
