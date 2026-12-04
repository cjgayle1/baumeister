# Research: landscape and prior art

Survey done September 2026, verified against live sources. Every claim
below was checked at the time of writing; star counts and versions drift.

## The game, as of now

- Mojang switched to year-based version names in 2026. Releases are "drops"
  named `YY.N`, roughly three a year. Current stable at time of writing is
  **26.2** (DataVersion **4903**). See ADR-015 for how Baumeister tracks
  this. The old `1.21.x` naming is retired.
- WorldEdit, Litematica, Axiom, Paper, and Fabric all track the current
  drop within days to weeks.

## How blocks get into the game

| Surface | What it is | Role in Baumeister |
| --- | --- | --- |
| **Schematic files** | Portable block-grid files imported in-game with WorldEdit or Axiom | The v1 delivery path and the unit of every build |
| **GDMC-HTTP** | Fabric mod exposing block placement and world reading over HTTP; mature MIT Python client (GDPC) | The planned live-mode transport |
| **Player bot** | Mineflayer (Node) client that joins as a visible player and places blocks one at a time | The planned "show" on top of live mode |
| **RCON** | Vanilla server console protocol; `/setblock`, `/fill`, WorldEdit commands | Used only by the headless paste-test fixture (ADR-021) |
| **Server plugin** | Paper or Spigot plugin in Java | Not pursued: GDMC-HTTP covers the need |

### File formats and libraries

- **Sponge Schematic v3 (`.schem`)** is the WorldEdit format. Spec:
  [SpongePowered/Schematic-Specification](https://github.com/SpongePowered/Schematic-Specification).
  WorldEdit 7.3+ reads and writes v3 by default. Dimensions are unsigned
  shorts, so the format is never the size limit.
- **WorldEdit does not recompute block states on paste.** Fence, wall, and
  pane connections, stair corner shapes, and door halves are placed exactly
  as stored ([issue 1396](https://github.com/EngineHub/WorldEdit/issues/1396)),
  and a general `//update` was declined
  ([issue 1765](https://github.com/EngineHub/WorldEdit/issues/1765)). The
  exporter must finalize states itself. See ADR-012.
- **Litematica does not import `.schem`** natively; it reads only
  `.litematic`. Converters exist. **Axiom imports `.schem`** directly and
  has its own `.bp` blueprint format that bundles a preview thumbnail.
- **Structure blocks** cap at 48 by 48 by 48 and are not a realistic import
  path for buildings.
- **Python libraries, and why we own the writer.** `mcschematic` (Apache-2)
  writes Sponge **v2 only** and its version table stops at 1.21.5.
  `litemapy` is GPL-3 and has never had a stable release. `amulet-core`
  is **no longer open source**; its license now requires a purchase. The
  v3 writer is small (mcbuild hand-rolled one in MIT Python), so Baumeister
  writes it over an NBT library and skips all three.

### Vanilla assets

Block models, blockstate JSON, and textures live in the client jar. Mojang's
usage guidelines prohibit redistributing them. Every serious open source
tool extracts them from the user's own client jar or downloads the jar from
Mojang's CDN on first run and caches the extraction (deepslate-mcp,
structura-render, Chunky, Overviewer). mcbuild bundles them with a
disclaimer; Baumeister does not. See ADR-013.

## Prior art

### mcbuild (closest prior art)

[github.com/harrynull/mcbuild](https://github.com/harrynull/mcbuild), MIT,
Python. One author, written in a week in July 2026, four stars at time of
writing. An LLM writes a blueprint in a sandboxed Python DSL, a pure-numpy
renderer draws a multi-view contact sheet, a vision model critiques and
edits via tool calls until it emits a `.schem`, and a NeoForge mod streams
the same loop live.

What it demonstrates: the render-critique-edit loop converges on small
builds, and the blueprint-as-code shape is right for LLM output. What it
does not demonstrate: quality at scale, cross-run memory, or a usable
renderer. Its renderer bundles vanilla blockstate JSON but replaces model
geometry with hardcoded box templates, and it was measured at 137 seconds
for a six-view sheet of a 100-block cube. Its blockstate parser
(`blockstate.py`, 105 lines) and its cutaway culling logic are worth
reading. Its architecture is plausible, not proven.

### Commercial and community tools

- [Structmatic](https://structmatic.com): text or reference image to
  `.schem`, `.litematic`, `.nbt`, `.mcstructure`, or a world zip, with a
  browser editor. Credit packs. The most current direct competitor.
- [BlockGPT](https://blockgpt.ai): text to `.schem`, `.litematic`, `.nbt`.
- [BuilderGPT](https://github.com/CyniaAI/BuilderGPT) (Apache-2): open
  source, discontinued in favor of
  [MineClawd](https://github.com/Zhou-Shilin/MineClawd), an in-game agent.
- [Craftpilot](https://github.com/mmmfrieddough/craftpilot): in-game
  completion assistant built on a trained 15-cube transformer
  ([minecraft-schematic-generator](https://huggingface.co/mmmfrieddough/minecraft-schematic-generator)),
  trained on ten million samples carved from player worlds. The "train a
  model" route, demonstrated: it completes, it does not design.
- [minecraftlm](https://github.com/mattzh72/minecraftlm) (GPL-3): natural
  language to worlds, the closest independent analogue to the pitch.

Takeaway: "generate an image, but blocks" is an existing category. The open
space is output taste, not concept novelty.

### Agents and MCP servers

- [Voyager](https://github.com/MineDojo/Voyager) (MIT): an LLM writes
  skill code against a game API, executes, reads feedback, repairs, and
  stores working skills in a growing library. The citation for Baumeister's
  technique promotion path and for the studio as memory.
- [Mindcraft](https://github.com/mindcraft-bots/mindcraft) (MIT): LLM
  agents living in the game via Mineflayer.
- [minecraft-mcp-server](https://github.com/yuniko-software/minecraft-mcp-server)
  (Apache-2): a Mineflayer-backed MCP server that lets any MCP client
  control a visible player. The reference for the show.
- [GDPC](https://github.com/avdstaaij/gdpc) (MIT) and the
  [GDMC-HTTP](https://github.com/Niels-NTG/gdmc_http_interface) mod: the
  competition toolchain for editing a live world from Python.

### Research

- [APT](https://arxiv.org/abs/2411.17255): architectural planning and
  text-to-blueprint construction with LLMs, with memory and reflection.
- [T2BM](https://arxiv.org/abs/2406.08751): 3D building generation via LLMs
  with a layered encoding and a repair pass.
- [MineCEraft](https://arxiv.org/abs/2608.28884) (August 2026): 723
  expert-written construction instructions across 17 categories with
  programmatic verification, and an error analysis of where current models
  fail. The most current evaluation target.
- [mc-bench](https://github.com/mc-bench): a head-to-head arena for
  LLM-generated builds with human preference voting. Dormant, but the
  reference architecture for pairwise evaluation.
- [GDMC](https://gendesignmc.wikidot.com/): the Generative Design in
  Minecraft competition, running since 2018, with a human-judged rubric
  (adaptability, functionality, evocative narrative, aesthetics) that
  Baumeister adopts. See `09-evaluation.md`.
- [3D-Craft](https://github.com/facebookresearch/voxelcnn): 2,500 houses
  built sequentially by annotators, cleanly licensed for research. The
  cleanest structure dataset that exists.
- Mining patterns from builds has been tried: style classification on 391
  schematics reached 55 percent, and shape grammars were induced from nine
  buildings. Neither produced named techniques. See `05-data-strategy.md`
  for why Baumeister takes techniques from text instead.

### Renderers

Full evaluation in ADR-014. Summary:

- [deepslate](https://github.com/misode/deepslate) (MIT, TypeScript,
  actively released): the engine behind the Minecraft wiki's structure
  renderer. Resolves real blockstate and model JSON with real textures.
  [deepslate-mcp](https://github.com/Philogag/deepslate-mcp) (MIT) proves
  headless PNG output under Node with client-jar extraction and caching.
  **Chosen.**
- [structura-render](https://github.com/kirimba1024/structura-render):
  Python, VTK offscreen, full model JSON, measured at about two seconds
  for four textured views of a 100-cube build. **No license file.** Watch
  item: if it gains a permissive license it becomes the better choice.
- [Chunky](https://github.com/chunky-dev/chunky) (GPL-3): path tracer for
  worlds, headless but scene setup is GUI-driven. Hero shots only, later.
- Overviewer (unmaintained), Mapcrafter (abandoned), uNmINeD (closed
  source): world mappers, none take a structure.
- [SchematicWebViewer](https://github.com/EngineHub/SchematicWebViewer)
  (MIT): three.js viewer for `.schem`, resource pack via network proxy by
  default. Reference for the studio viewer if deepslate falls short.

### Builder knowledge in text

The community has already named the vocabulary. Sources used to seed the
technique catalog: the Minecraft wiki's construction and roof-type
tutorials, the Conquest Reforged gradient guide, Craftdex's massing
article, and several tips compilations. About thirty-six recurring named
techniques were extracted. See `04-building-api.md`.

### Data sources

Reality check on where builds come from. Full policy in
`05-data-strategy.md`.

- **Planet Minecraft**: the volume source, and its terms prohibit
  systematic extraction and importing site data into software. Not scraped.
  Individual builds a person downloads by hand for private analysis are a
  different matter.
- **Abfielder**: same prohibition. Not scraped.
- **GrabCraft**: hosts layer-by-layer web views, not files.
- **minecraft-schematics.com**: direct downloads, no scraping restriction,
  files remain the authors' copyright.
- **3D-Craft**: research license.
- Public "schematic datasets" on Kaggle and HuggingFace exist, some with
  tens of thousands of builds, and none document where the builds came
  from. Treated as a laundering risk and not used.

## The harness

Claude Code and OpenCode both read the same `SKILL.md` file from the same
paths, both view PNGs from disk with their own read tool, and both honor
`AGENTS.md`. That shared surface is why Baumeister ships a CLI and a skill
rather than an agent loop or an MCP server. Details, constraints, and
install paths in `10-harness.md`.

## Takeaways

1. **The loop shape is right, the harness is free.** Every piece of agent
   machinery the old design planned to build exists in Claude Code and
   OpenCode. Baumeister builds vocabulary, eyes, and memory.
2. **Taste is the gap.** Every existing tool produces shape. The wedge is
   named techniques, disciplined palettes, and critique against exemplars.
3. **Own the exporter and the finalizer.** No library writes current Sponge
   v3 under a permissive license, and nothing downstream fixes block states.
4. **Render with deepslate.** Real geometry and textures, MIT, maintained,
   and it doubles as the studio viewer.
5. **Curate, do not scrape.** The corpus is small, hand-picked, and
   provenance-tracked. That is enough for palettes, proportions, cards, and
   exemplars, which is all the strategy needs.
