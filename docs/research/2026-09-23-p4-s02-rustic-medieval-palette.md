---
type: research
title: What makes a build read as rustic medieval, and which of those blocks this engine can place
date: 2026-09-23
status: complete
phase: P4
slice: p4-s02
upstream:
  - docs/work/p4.md
  - docs/decisions/2026-09-22-p4-skill.md
  - docs/validations/2026-09-20-p3-s13-gate.md
  - docs/validations/2026-09-20-p3-s06-early-cottage.md
tags: [research, palette, style, tiers, registry, materials]
---

# Research: what makes a build read as rustic medieval

Step 2 writes `src/baumeister/data/styles/rustic-medieval.toml` (D9) from the community guides and
the gate cottage's materials (D2). This document is its source material: the palette per role
with ratios, the never-list and the proportion rules, each block checked against the pinned drop's
registry and the tier file. The short answer is that the guides agree on a few moves the gate
cottage did not make: a roof that contrasts with the walls, a second darker timber, a darker and
mossier base, and a lighter texture going up. The surprise is on our side: nine blocks the guides
name are off-tier, so lint would flag a style that uses them unless step 2 also edits
`tiers.toml`.

**Commit**: `bc402ae` on `main`

## Question

As given: gather the community building-guide consensus on stone cottage palettes (wall, roof,
trim, floor, frame, ground), the blocks the style never uses, and the proportion rules builders
state (storey height, window size and rhythm, roof overhang, roof pitch). Cross it against the
gate cottage's materials in `fixtures/` and against the tier files and registry, so every block
named is one this engine can place.

Sharper form researched: (1) what the guides say, per role, with ratios; (2) what the gate
cottage actually placed and where it diverges from that consensus; (3) for every candidate block,
is it in the 26.2 registry, which tier is it in, what shape family is it, and does the renderer
draw it; (4) which of the proportion rules the vocabulary can express at all.

## Provenance of the community half

The community consensus below comes from the sources `docs/02-research.md:160-166` names for the
technique catalog (the Minecraft wiki construction and roof tutorials, the Conquest Reforged
gradient guide, Craftdex's massing article, tips compilations) and from widely repeated builder
advice, summarized by the researcher. The URL-level citations arrived after the first draft and
are in `## Follow-up 2026-09-23` at the end, which also corrects this section where the sources
disagree with it. Read the follow-up before taking any ratio from this section. Every claim about
the engine carries a `file:line`.

## Summary

- **F1.** The gate cottage's roof and walls are the same material family (grey cobblestone and
  mossy cobblestone on both), so the building reads as one grey mass. The guides' strongest
  palette rule is roof-to-wall contrast. `fixtures/cottage.py:59-63` (roof) against
  `fixtures/cottage.py:47-51` (walls); final block shares measured below.
- **F2.** The gate cottage uses one wood species for everything: spruce planks, stripped spruce
  log, spruce stairs, slabs, trapdoors, door, fence (`fixtures/cottage.py:66-89`). The guides pair
  a dark timber (dark oak or spruce log) against a lighter plank. The early cottage, which the
  driving session scored Palette 4, used `dark_oak_log` for its frame (`fixtures/cottage_early.py:55`).
- **F3.** Nine blocks the guides reach for are in the registry but in no tier: `podzol`,
  `rooted_dirt`, `andesite_slab`, `andesite_stairs`, `cobbled_deepslate_stairs`,
  `cobbled_deepslate_slab`, `tuff_brick_stairs`, `tall_grass`, `large_fern`. Lint's
  `off_palette_blocks` flags anything in no tier (`src/baumeister/lint/checks.py:298-315`), so the
  style file either leaves them out or step 2 adds them to `tiers.toml`, which regenerates the
  reference and changes the coverage sheet (`tests/test_coverage_sheet.py:63-80`).
- **F4.** Several blocks the style needs are decor, not core: `mossy_cobblestone_stairs`,
  `mossy_stone_brick_stairs`, `moss_block`, `moss_carpet`, `tuff`, `packed_mud`, `stone_stairs`,
  `spruce_wood` (`src/baumeister/data/palettes/tiers.toml:53-97`). Both the design doc ("per-style
  palettes are weighted subsets of the core", `docs/04-building-api.md:114`) and the reference
  ("pick five to fifteen blocks from one tier", `src/baumeister/reference/layout.py:387-388`) say
  otherwise. The mossy roof cannot be built from core alone. Lint is fine with decor; the two
  sentences are what is wrong.
- **F5.** The style's roles (wall, roof, trim, floor, frame, ground) are building parts, and a
  `MaterialSet`'s roles (primary, secondary, trim, accent) are something else
  (`src/baumeister/api/materials.py:42-66`). "Trim" appears in both vocabularies with different
  meanings. The loader maps one style role to one `MaterialSet`, and each part's table needs its
  own primary, secondary, trim and accent keys.
- **F6.** A roof's `primary` is its stair skin and its `trim` is the ridge; a bare stair set caps
  an odd span with unoriented stairs (`src/baumeister/api/materials.py:56-60`,
  `src/baumeister/api/roofs.py:223-225`). The style's roof table must declare a full block or a
  slab as trim.
- **F7.** Pitch is a whole number of rise per run, at least 1 (`src/baumeister/api/roofs.py:219-221`).
  The two pitches the guides name for a cottage, 45 degrees and the steeper 2:1, are pitch 1 and
  pitch 2. The shallow slab roof and the curved or bell-cast roof are not expressible.
- **F8.** Bare `oak_leaves` and `spruce_leaves` fill to `persistent=false, distance=7`
  (`src/baumeister/data/registry/26.2.json`, the leaves row) and decay after a paste. A ground or
  garden palette that names leaves must name the state `…_leaves[persistent=true]`. `MaterialSet`
  already accepts states (`src/baumeister/api/materials.py:189-190`); the style loader must too.
- **F9.** The guides' `chain` is `iron_chain` in 26.2 (the registry has no `minecraft:chain`).
  Any name lifted from a guide has to go through the registry, which `load_tiers` already does for
  the tier file (`src/baumeister/palette.py:170-194`) and which the style loader should repeat.
- **F10.** The owner's words on the gate cottage's Palette 3 were "it definitely doesn't have
  enough blocks, it doesn't scream the exact proper kind of blocks" (`docs/work/p3.md:191`). The
  cottage placed 39 materials; the building shell used about a dozen, all from two families
  (grey stone and spruce). The measured shortfall is contrast and characteristic blocks, not count.

## Findings

### What the gate cottage placed

Counted from the gate cottage's final schematic (`runs/20260921-111701-cottage/final.schem`,
1800 non-air blocks, the run of `fixtures/cottage.py`). The shares that matter for the palette:

| Block | Share | Role it played | Tier |
|---|---|---|---|
| `dirt` | 17.9% | apron fill under turf, unseen | core |
| `cobblestone` | 13.1% | wall, plinth, gable ends | core |
| `spruce_planks` | 7.8% | loft deck, partition, dormer walls | core |
| `mossy_cobblestone` | 7.5% | wall, weathering | core |
| `grass_block` | 6.9% | turf | core |
| `stripped_spruce_log` | 6.3% | wall trim, frames, corbels, beams | core |
| `cobblestone_slab` | 4.5% | sills, plinth drip, roof secondary | core |
| `mossy_cobblestone_stairs` | 4.5% | roof skin | decor |
| `stone_bricks` | 4.2% | quoins, secondary | core |
| `andesite` | 4.1% | wall, flags | core |
| `stone` | 3.3% | wall, flags | core |
| `cobblestone_stairs` | 3.1% | roof skin | core |
| `spruce_stairs` | 2.6% | barge boards, porch | core |
| `glass_pane` | 2.3% | glazing | core |
| `moss_block` | 2.2% | roof moss, eave cushions | decor |
| `coarse_dirt` | 1.6% | ground scatter | core |
| `mossy_stone_bricks` | 1.4% | quoins, weathering | core |
| `spruce_trapdoor` | 1.3% | shutters | core |

What the renders show (`runs/20260921-111701-cottage/iter_01/renders/iso_045.png`, `iso_225.png`):
the roof skin and the walls are both grey rubble speckled with moss, so the roof does not read as
a separate plane from any iso; the only colour separation is the spruce barge boards and
shutters. The moss blocks read as green lumps on the roof. There is no darker base course, no
lighter upper band and no dark timber.

The early cottage (`fixtures/cottage_early.py:33-57`) is the useful contrast: the same grey rubble
walls, but a `dark_oak_log` frame at the corners and door, a plank loft mixing in
`dark_oak_planks` at one in seven, and a roof of `mossy_cobblestone_stairs` 5,
`cobblestone_stairs` 3, `mossy_stone_brick_stairs` 2. It was scored Palette 4 by proxy
(`docs/validations/2026-09-20-p3-s06-early-cottage.md:65`) and the same record says ground
dressing of `coarse_dirt` at one in ten "reads as measles from above".

### Community consensus by role

Stated as the consensus the guides repeat. Ratios are the typical ranges builders give, not
measurements. Every block named here is checked in the next section.

**Wall.** A stone cottage wall is a mottled mix of three to five grey stones, never one block.
Cobblestone is the body; mossy cobblestone, stone, andesite and stone bricks break it up. The
typical mix is a majority base around 50 to 60 percent, one or two secondaries around 20 to 30
percent, and one or two accents under 10 percent. Tuff and cobbled deepslate are the modern
darkening blocks, used low on the wall. The strongest texture rule is a vertical gradient: darker
and mossier at the base where damp sits (mossy cobblestone, cobbled deepslate, tuff), cleaner and
lighter going up (stone, andesite, stone bricks), and often a change of material at the upper
storey or gable (plaster or planks in a timber frame over a stone ground floor). Cracked and mossy
stone bricks are accents at corners and around openings, not a wall body.

**Frame.** Timber framing reads as medieval when it is darker than the wall and the infill. The
guides pair stone with dark oak log or spruce log, or their stripped forms for a flatter look.
Frames go at the corners, along the floor line between storeys, around windows and doors, and as
the posts of a jetty or porch. Oak log is lighter and more "village"; birch is not used. Logs
stand upright at posts and lie along the run at beams.

**Roof.** The roof is the largest single surface and must contrast with the walls. For a stone
cottage the commonest pairings are dark timber stairs (spruce or dark oak) or deepslate tile
stairs over grey stone walls. A stone roof over a stone wall is the exception and needs heavy
moss to separate them. A mossy roof is built by mixing mossy variants into the stair skin
(mossy cobblestone stairs among cobblestone stairs) and by adding moss blocks or moss carpet in
clumps along the eaves and valleys, where water runs off, rather than as an even sprinkle.
Roof trim is contrasting: a timber barge board along the gable edge and a ridge of full blocks or
slabs. Pitch: 45 degrees is the default; the steeper roof (two courses per step) is repeatedly
recommended as reading more medieval and giving a usable loft. Overhang is one block, sometimes
two on the eaves; no overhang reads as a box with a hat. Gable ends are built in the wall's
material or in timber framing with plaster or plank infill, not in the roof block.

**Trim.** Trim is a line in a second material that finishes an edge: a plinth or base course one
block proud, a stair or slab course under the eave, sills below windows, lintels above, quoins at
corners. Stone trim (stone brick stairs and slabs, cobblestone walls, smooth stone slab) under a
stone wall is common; timber trim (spruce or dark oak stairs, slabs, trapdoors, fences) is the
contrast. Trapdoors as shutters and window boxes, fences and walls as rails, lanterns on chains
or on posts.

**Floor.** Ground floors are stone flags (cobblestone, stone, andesite, stone bricks, mixed) or
packed earth tones; upper floors are planks, spruce or dark oak, often with stripped logs as
joists or borders. Carpet is a rug, not a floor.

**Ground.** The cottage sits on a worn surround: grass with paths of dirt path, coarse dirt and
gravel, podzol and rooted dirt under trees and by walls, moss where it is damp. Paths are mixed,
never a single block, and blend into the grass at their edges. Stone foundations meet the ground
with a darker, mossier course.

**Never.** The blocks builders name as breaking the look: quartz in any form, concrete and
concrete powder, bright or glazed terracotta, wool as a wall, prismarine, purpur, end stone,
polished blackstone and gilded blackstone, copper blocks, iron and gold and diamond blocks, glass
blocks as windows (panes are the medieval opening), full glass walls, sea lanterns, smooth stone as
a wall body, birch in any structural role, crimson and warped wood, and colour used as decoration
(banners in bright dyes aside, which the tier file already holds as decor). Disagreement exists
on white terracotta, calcite and white concrete as plaster infill: the half-timber guides use them
for the upper storey of a Tudor-style house; a pure stone cottage does not need them.

**Proportions.**

- **Storey height.** A ground storey of four to five courses floor to floor, giving a room three
  to four tall inside; builders say three is cramped and five is a hall. The design doc says
  "ceiling height of three to four" (`docs/04-building-api.md:96-97`).
- **Windows.** Small and vertical: one wide by two tall is the cottage window, two by two the
  largest a stone cottage takes. Windows are recessed one block into the wall, or framed so the
  frame stands proud, never flush glass in a flat plane. Rhythm is regular within a face,
  typically two to three blocks of wall between windows, with a margin of at least one block at
  the corners.
- **Overhang.** One block at the eaves and gables; two at most.
- **Pitch.** 45 degrees by default; steeper (2:1) for a loft or a more medieval silhouette.
- **Footprint.** Small odd-numbered spans (7, 9, 11, 13) so a gable ridge and a front door can be
  centred. Long side roughly 1.3 to 1.6 times the short.
- **Jetty.** An upper storey stepping out one block over the ground floor on timber brackets is
  a recurring medieval marker; it applies to a timber upper storey, less to an all-stone cottage.
- **Depth.** No flat run over about five blocks: pillars, frames, sills and plinths break a face.
  `docs/04-building-api.md:88` records the same rule.

**What makes it read as medieval**, in the order the guides stress it: contrast between a heavy
stone base and a timber or plank upper or roof; a steep roof with a real overhang; texture in
every surface through mottled mixes and a dark-to-light gradient; weathering concentrated where
water and damp would put it; depth in every wall; small framed openings; asymmetry in the
massing (an outshot, a chimney stack on one gable, a lean-to) rather than a symmetric box.

### Every candidate block against the registry and the tiers

Checked with `default_registry()` and `default_tiers()` on the pinned drop 26.2. "Family" is the
shape family the finalizer reads (`src/baumeister/registry/families.py:33-43`). No block below is
in the unrendered list (`src/baumeister/data/palettes/tiers.toml:12-17`), so all draw.

**Core, safe to name.** Wall and floor stone: `cobblestone`, `mossy_cobblestone`, `stone`,
`andesite`, `polished_andesite`, `stone_bricks`, `mossy_stone_bricks`, `cracked_stone_bricks`,
`chiseled_stone_bricks`, `smooth_stone`, `cobbled_deepslate`, `deepslate_bricks`,
`deepslate_tiles`, `bricks`, `mud_bricks`. Stone shapes: `cobblestone_stairs`,
`cobblestone_slab`, `cobblestone_wall`, `mossy_cobblestone_wall`, `stone_brick_stairs`,
`stone_brick_slab`, `stone_brick_wall`, `smooth_stone_slab`, `deepslate_tile_stairs`,
`deepslate_tile_slab`, `brick_stairs`, `brick_slab`. Timber: `spruce_log`, `stripped_spruce_log`,
`dark_oak_log`, `stripped_dark_oak_log`, `oak_log`, `stripped_oak_log`, `spruce_planks`,
`dark_oak_planks`, `oak_planks`, and the stairs, slab, fence, door and trapdoor of spruce, dark
oak and oak (fence gates for oak and spruce only). Plaster: `white_terracotta`, `terracotta`,
`calcite`. Glazing: `glass_pane`. Ground: `grass_block`, `dirt`, `coarse_dirt`, `dirt_path`,
`gravel`. Light: `lantern`, `torch`, `wall_torch`. (`src/baumeister/data/palettes/tiers.toml:19-51`)

**Decor, placeable and lint-clean, but not core.** `mossy_cobblestone_stairs`,
`mossy_cobblestone_slab`, `mossy_stone_brick_stairs`, `mossy_stone_brick_slab`,
`mossy_stone_brick_wall`, `stone_stairs`, `stone_slab`, `polished_andesite_stairs`,
`polished_andesite_slab`, `andesite_wall`, `deepslate_brick_stairs`, `deepslate_brick_slab`,
`deepslate_brick_wall`, `deepslate_tile_wall`, `cobbled_deepslate_wall`, `mud_brick_stairs`,
`mud_brick_slab`, `mud_brick_wall`, `brick_wall`, `iron_bars`, `tuff`, `tuff_bricks`,
`polished_tuff`, `chiseled_tuff`, `packed_mud`, `mud`, `spruce_wood`, `stripped_spruce_wood`,
`oak_wood`, `stripped_oak_wood`, `dark_oak_wood`, `moss_block`, `moss_carpet`, `vine`,
`glow_lichen`, `hay_block`, `short_grass`, `fern`, the leaves, the flowers, `iron_chain`, the
hanging signs, `barrel`, `composter`, `campfire`. (`src/baumeister/data/palettes/tiers.toml:53-97`)

**Off-tier: in the registry, flagged by lint if placed.** `podzol`, `rooted_dirt`, `mycelium`,
`andesite_stairs`, `andesite_slab`, `cobbled_deepslate_stairs`, `cobbled_deepslate_slab`,
`tuff_brick_stairs`, `tuff_stairs`, `tall_grass`, `large_fern`, `bush`, `firefly_bush`,
`leaf_litter`, `dripstone_block`, `cobweb`, `stripped_dark_oak_wood`. The ones a rustic medieval
style actually wants are `podzol` and `rooted_dirt` (ground), `cobbled_deepslate_stairs` and
`_slab` (a dark base course and trim that match `cobbled_deepslate`), and `andesite_slab` and
`andesite_stairs` (trim in the wall's own stone). `tall_grass`, `large_fern`, `bush` and
`leaf_litter` are dressing that would help the ground read as lived in.

**Not in the registry.** `chain`: 26.2 names it `iron_chain`.

**Already in core that the never-list must forbid.** `white_concrete`, `birch_planks`, `glass`
(the block, as a window), `sandstone`, `smooth_sandstone`, `cut_sandstone` and `sandstone_*` are
core for other styles (`src/baumeister/data/palettes/tiers.toml:21-37`), and `quartz_block`,
`quartz_pillar`, `smooth_quartz`, `dark_prismarine`, `prismarine_bricks`, the copper blocks,
`sea_lantern` and `soul_lantern` are decor (`src/baumeister/data/palettes/tiers.toml:57-97`).
Lint will not catch any of them, because they are listed. The never-list is the only place that
says "not in this style", which is why it matters and why lint cannot enforce it: nothing records
which set drew a cell (`src/baumeister/lint/checks.py:299-305`).

### Proportions the vocabulary can and cannot express

- **Pitch.** `gable_roof`, `hip_roof` and `shed_roof` take an integer `pitch >= 1`: 1 is 45
  degrees, 2 is a stair and a solid block per course from `secondary`
  (`src/baumeister/api/roofs.py:1-6`, `219-221`). So "steep" means pitch 2, and at pitch 2 the
  roof needs a declared `secondary` full block or it falls back to the stair.
- **Overhang.** An integer on every roof, default 1, applied to all four sides including the
  gable ends (`src/baumeister/api/roofs.py:219-221`, `docs/api-reference.md:576-584`). An
  eave-only overhang with flush gables is not expressible.
- **Storey height and the loft.** Walls to `y = 4` put the eave at 5 and the first skin cell over
  the wall at 6, so an upper storey needs a knee wall (`docs/api-reference.md:586-589`). The gate
  cottage's shell is seven courses (`fixtures/cottage.py:93`), a four-course ground room under a
  deck at `y = 5` (`fixtures/cottage.py:96`). A style key for storey height should be stated in
  courses floor to floor, with the knee-wall rule beside it.
- **Window size and rhythm.** `window_row` takes `width`, `gap` and `margin` counted outside the
  frames, and a run needs `width + 2 + 2 * margin` cells (`src/baumeister/api/techniques/openings.py:184-212`).
  The gate cottage used `width=1, gap=2, margin=1` on two-course bands (`fixtures/cottage.py:124-135`),
  which is the guides' cottage window. Recess is expressed through `framed_opening`, whose frame
  stands one cell outward with a proud sill (`src/baumeister/api/techniques/openings.py:137-149`).
- **Jetty.** No technique builds a jettied upper storey; it is two `walls` calls offset by hand.
  Not a P4 addition; the style prose can mention it as optional.
- **Depth.** `plinth`, `quoins` and `wall_relief` exist (`src/baumeister/api/techniques/depth.py:66`,
  `159`, `204`), and `flat_walls` counts occlusion, not material change
  (`docs/validations/2026-09-20-p3-s13-gate.md`, "Things the reference did not tell me").

### Techniques per rubric line

The fifteen techniques that exist (`src/baumeister/api/techniques/*.py`, each `@technique`) mapped
to the rubric lines of `docs/09-evaluation.md:93-102`, which is the shape D9's "techniques to reach
for per rubric line" asks for:

- Massing: `lean_to`, `chimney`, `dormer`.
- Depth and texture: `plinth`, `quoins`, `wall_relief`, `weather`.
- Palette: `weather` (gradient and moss where water runs), `scatter` and `replace`
  (`src/baumeister/api/postprocess.py:68`, `100`).
- Roof: `roof_trim`, `dormer`, `chimney`, `weather(reshape=True)`.
- Openings: `framed_opening`, `window_row`, and the `door` and `doorway` primitives.
- Interior: `stairwell`, `hearth`, `furnish`, `light_rhythm`.
- Ground (not a rubric line, but a style role): `apron`.

## Modules and seams

- **`src/baumeister/palette.py`** loads and validates `tiers.toml` against the registry. Its
  helpers (`_read`, `_parsed`, `_name`, `_object`) are the pattern a style loader copies: package
  resource by default, an explicit path for tests, every name checked against the registry, one
  error class. The style loader sits beside it or in a sibling module under the same
  `data/styles/` resource path D9 names.
- **`src/baumeister/api/materials.py`** is where a loaded style role becomes a value: one
  `MaterialSet.of(primary, secondary=, trim=, accent=)` per style role. Weights are kept as written
  (`materials.py:19-20`), so the TOML's weights can be integers and survive a round trip. This is
  the seam "a blueprint can take a material set by style and role" (`docs/work/p4.md`, step 2)
  plugs into.
- **`src/baumeister/data/palettes/tiers.toml`** is the other file step 2 may touch (F3). Adding
  names there changes `docs/api-reference.md` through `render_reference`
  (`src/baumeister/reference/__init__.py:63-69`) and the coverage sheet's subjects
  (`tests/test_coverage_sheet.py:63-80`), and the render lane must still draw them.
- **`src/baumeister/lint/checks.py:298`**, `off_palette_blocks`, is tier-only and stays so; the
  style's never-list is advisory for the agent and the critic, not a lint rule, unless the planner
  decides otherwise.

## Conventions to follow

- Data files are TOML with a `schema` integer and exact top-level keys, validated on load with
  messages that name the file, the key and the fix (`src/baumeister/palette.py:94-113`).
- Block names in data are bare, namespaced on load, and rejected if they carry states
  (`src/baumeister/palette.py:170-194`). A style file needs states in a few places (F8, and
  `lantern[hanging=true]` as the gate cottage used it at `fixtures/cottage.py:295`), so the style
  loader has to relax that rule deliberately and say why.
- Weighted lists are `(block, weight)` pairs, the shape every blueprint already writes
  (`fixtures/cottage.py:47-51`).
- `@cache`d default loaders over the pinned registry (`src/baumeister/palette.py:116-118`).

## History (from docs/)

- `docs/decisions/2026-09-22-p4-skill.md` D2 and D9: hand-authored from the guides, reviewed by the
  owner, one TOML read by agent and code. D12: no exemplars, so the style prose carries the whole
  "what it looks like" load.
- `docs/work/p3.md:186-209`: the Palette 3 and the owner's words; the gate was scored against the
  absence of this file.
- `docs/validations/2026-09-20-p3-s06-early-cottage.md:65-66`: coarse dirt at one in ten reads as
  measles; moss as dots rather than moss; 45 degrees the only pitch at the time.
- `docs/04-building-api.md:89-90`, `114-117`: 60/30/10 ratios in primary, secondary and accent,
  five to fifteen blocks chosen before design. The "subset of the core" wording is contradicted
  by the style's needs (F4).
- `docs/plans/2026-09-16-p1-s09-palettes.md:182-188`: the tier contents were chosen for the
  medieval and rustic vocabulary and deferred to curation, which is why most of what the style
  needs is already listed.
- `docs/05-data-strategy.md:16-21`: palettes per style as TOML under the package; P6 derives them
  from a dozen builds per style and swaps the tables, so the schema should keep weights per block
  per role in a shape a histogram can fill.

## Open questions

- **For the owner (taste, at step 2's review):** the roof material. The prompt says "mossy roof";
  the guides say contrast with the walls. Options are a mossy stone roof over stone walls (what
  the gate cottage did, needs heavy moss to separate), a dark timber roof with moss clumps, or
  deepslate tiles with moss. Recommendation for the draft: two roof tables, stone-mossy and
  timber-mossy, with the prose saying the roof must contrast with the wall.
- **For the owner:** whether plaster (white terracotta, calcite) belongs in a rustic medieval
  stone cottage's upper storey or gable, or only in a half-timbered variant.
- **For the planner (mechanics):** whether step 2 promotes the off-tier blocks of F3 into decor.
  Recommendation: promote `podzol`, `rooted_dirt`, `cobbled_deepslate_stairs`,
  `cobbled_deepslate_slab`, `andesite_slab`, `andesite_stairs` and `tall_grass`; it is a small
  edit, but it carries the reference regeneration and the coverage sheet with it.
- **For the planner:** whether the style loader accepts block states (F8), and how the TOML names
  a table per building part with MaterialSet roles inside it without the two meanings of "trim"
  colliding (F5).
- **For the planner:** whether the never-list becomes a lint check. Recommendation: no in P4. The
  finished grid cannot say which set drew a cell, and a never-list check would have to be a
  per-style lint that knows the requested style.

## Follow-up 2026-09-23: the sources

A web search for the community consensus, run beside the codebase research. It respected the
repository's data rules: PlanetMinecraft refuses automated fetching and was cited by title only;
Reddit threads did not surface as individual posts and are not cited.

**How much weight the sources bear.** The genuine sources are two official wiki tutorials and
three Minecraft Forum threads. Most search results are templated SEO pages that repeat the same
wall ratio word for word across different domains ("cobblestone 40%, oak planks 30%, stone bricks
20%, dark oak planks 10%", for example
[blockblend.app](https://blockblend.app/guides/medieval-palette-guide)). That repetition points
to one recycled origin, not to consensus. **No genuine source gives a numeric palette ratio.** The
qualitative rules are consensus. Every weight step 2 writes is its own calibrated choice, and the
owner's review should treat it that way.

**What the genuine sources settle.**

- Roof pitch. The wiki names three vanilla pitches: 63.4 degrees (full blocks stepped), 45
  degrees (stairs), 22.5 degrees (alternating slabs). It says steeper roofs belong to wetter
  climates, and it gives the odd-width rule: "if you want a central 'feature' that is an odd
  number of blocks wide (such as a door) make the entire building an odd number of blocks wide."
  [Tutorials/Roof construction guidelines](https://minecraft.wiki/w/Tutorials/Roof_construction_guidelines).
  Against the engine: pitch 2 is the 63.4 degree roof, pitch 1 the 45. The 22.5 degree slab roof
  is not expressible (F7 stands).
- Never flat. "Never use flat roofs for rustic homes. Instead, make high differences with stairs
  and slabs and build it up towards one point."
  [MC Building tips #1 Medieval/Rustic house](https://www.minecraftforum.net/forums/minecraft-java-edition/creative-mode/2700932-mc-building-tips-1-medieval-rustic-house).
  The same thread puts the palette first and sets the minimum room height at three: "you don't
  want to have a 2 block high room."
- Texture. "Mixing regular stone bricks with cracked variants and cobblestone suggests age and
  wear", and "depth is crucial to making your buildings stand out."
  [Tutorials/Adding beauty to constructions](https://minecraft.fandom.com/wiki/Tutorials/Adding_beauty_to_constructions).
- Timber frame and jetty. Vertical log posts at intervals, horizontal log beams at ceiling level,
  an upper storey jettied "one block out and up one" with upside-down stairs as corbels under it,
  white wool as plaster infill (pargetting) between the timbers, and in the roof a slab inserted
  at the third stair course "to maintain vertical lines."
  [Rillian's Advanced Medieval House Tutorial](https://www.minecraftforum.net/forums/show-your-creation/screenshots/1601499-rillians-advanced-medieval-house-tutorial-pic).
  A second thread adds logs for the frame with light infill panels, jettied upper storeys on
  corbels, "a box with a few decorative touches is still a box," and "prioritize proportion over
  excessive detail."
  [Help with Medieval Buildings?](https://www.minecraftforum.net/forums/minecraft-java-edition/creative-mode/361454-help-with-medieval-buildings).

**Corrections and additions to the first draft.**

- **The cottage roof is timber by default.** The sources treat spruce or dark oak stairs and slabs
  as the cottage roof. Cobblestone-stair and deepslate-tile roofs belong to the manor or keep
  variant. That strengthens F1. For "a mossy roof" the documented technique is `moss_block` and
  `moss_carpet` over `mossy_cobblestone_stairs`, but its placement ratios are unsourced. The
  roof question for the owner stands, and the evidence now leans to a timber roof carrying moss,
  with the stone roof as the variant.
- **Plaster infill.** The half-timber sources use white wool, which is decor
  (`src/baumeister/data/palettes/tiers.toml`, `decor.materials`), where the first draft named
  white terracotta and calcite. Any of the three works. Plaster belongs to a timber upper storey
  or gable, not to an all-stone cottage.
- **Wood character.** In the secondary sources, dark oak reads heavier and warmer (inns, manors)
  and spruce cooler (cottages, northern builds). Oak is the older forum default. Stripped against
  bark-on logs is taste; no source rules on it. Birch is a soft avoid, not a documented ban.
- **Ageing share.** The secondary sources converge on cracked and mossy variants making up about
  10 to 25 percent of the stone, concentrated low on the wall and in the joints. That is the one
  numeric claim more than one of them makes independently.
- **Openings.** An upside-down stair as the lintel, a stair or slab as the sill, a fence post as a
  mullion, the window recessed one block. Secondary sources, but a well-known technique, and
  `framed_opening` already covers the frame and sill.
- **Floor and footprint** are the weakest-evidenced categories. Stone at grade and planks above
  is inference from vernacular building, not sourced consensus. "9x9" is only a common tutorial
  title ([PlanetMinecraft, title only](https://www.planetminecraft.com/project/how-to-build-a-9x9-medieval-house-3847991/)).
  The odd-width rule is the only sourced footprint constraint.
- **Never-list disputes.** Blackstone and polished blackstone: nobody recommends them for a
  cottage, and both are off-tier here, so lint already flags them. `quartz_pillar` is allowed by
  one source for a chapel, and offered by the forum only as a Greek-style alternative to logs.
  It is decor here and stays on the cottage never-list. `soul_lantern` is suggested once for a
  cold keep variant; it is off the cottage list.
- **Chimney.** Stone or mossy cobblestone, directly over the hearth, with a campfire for smoke:
  secondary sources only, and consistent with what `chimney` and `hearth` already build.

## Status notes

- 2026-09-23 Follow-up appended: the web sources, their weight, and the corrections above. The
  frontmatter date is unchanged.
