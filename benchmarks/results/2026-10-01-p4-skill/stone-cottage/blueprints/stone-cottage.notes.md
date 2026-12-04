# stone-cottage

## Prompt
a stone cottage with a mossy roof

## Palette
- wall primary: `parts.wall.primary` (cobblestone 10, mossy_cobblestone 3, andesite 3, stone 2, stone_bricks 2)
- wall secondary (weather, lowest two courses): `parts.wall.secondary` (mossy_cobblestone 3, cobbled_deepslate 2, tuff 1)
- wall trim (quoins): `parts.wall.trim` (stone_bricks 4, mossy_stone_bricks 2)
- wall accent (weather, joints): cracked_stone_bricks
- gable ends: the wall set (`gable_roof(ends=WALL)`)
- roof: `parts.roof` (skin spruce_stairs 5, dark_oak_stairs 2; ridge dark_oak_slab); accent moss_block laid heavily in clumps at the eaves and a few whole bays, which is the "mossy" of the prompt
- roof trim: `parts.trim` (barge dark_oak_stairs, fascia dark_oak_slab, ridge cap dark_oak_slab)
- plinth: `parts.plinth` (cobbled_deepslate 3, mossy_cobblestone 2, tuff 1; drip cobbled_deepslate_slab)
- floor: `parts.floor` primary flags at grade; secondary boards (spruce_planks 6, dark_oak_planks 1) for the loft; trim stripped_dark_oak_log
- frame: `parts.frame` (dark_oak_log jambs/lintels, andesite_slab sills, dark_oak_trapdoor shutters)
- door: spruce_door; glazing: glass_pane
- ground: `parts.ground` (grass_block, dirt, path dirt_path 3 / gravel 1 / coarse_dirt 1, damp accent podzol/rooted_dirt/moss_block)

Roof and wall are different families: true, because the roof skin is spruce and dark oak stairs, timber, over walls of cobblestone, andesite and stone; the stone alternate was declined because the prompt asks for moss, not stone, and `prose.roof` makes timber the default.
Frame darker than the wall, two timbers at most: true, because the frame is dark_oak_log against grey stone, and the only timbers anywhere are dark oak (frame, trim, accents) and spruce (roof skin, boards, door).

Never-list check: no block above is on `never` (glass_pane not glass; andesite_slab, not smooth_stone).

## Plan
As first planned (build 1): 11 x 7 became 13 x 9 before the first build so a door bay and a framed window fit each side of it; stack on the west gable, lean-to on the east.
As delivered (build 7), after the critic's massing findings:
- Footprint 13 x 7 (x by z), long side east-west, ratio 1.86, odd spans so the ridge centres; a 5 x 4 gabled entry wing on the south front, a bay west of centre.
- Storeys: flagged hall on a deck at y=0, room y=1..4; boarded loft deck at y=5 with a one-course knee wall (walls y=1..6), eave y=7.
- Roof: `parts.roof`, gable, pitch 1, overhang 1, ridge east-west; wing gable N-S at the same pitch; roof_trim dark oak barge boards, fascia and ridge; moss clumped heavy at the eaves (0.7, cluster 2) and lighter up the slope.
- Asymmetry: the stone stack stands proud of the north wall, off the wing's axis; a spruce woodshed lean-to on the west gable; the entry wing set a bay west.
- Doors: main door south through the wing, framed, path leading south; back door east with a lantern post.
- Rooms: ground floor is one hall: hearth in the stack on the north wall, table and counter at the east end, a counter on the west wall; spruce stairwell along the north wall climbing east to the loft. Loft: bed at the east end, a table at the west, barrels, standing lanterns, a window in each gable.
- Focal element: the mossy timber roof over the stone, with the stack rising behind it.

## Builds
| # | Run | Lint findings | Raw share | massing | depth | palette | roof | openings | interior | fidelity | builder | What changed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | runs/20261001-164510-stone-cottage | 27 (floating 18 cells, flat walls 9) | 0.0% | 3 | 3 | 4 | 4 | 3 | 4 | 5 | 3 | first build: 13 x 9, west stack, east lean-to, window rows |
| 2 | runs/20261001-165037-stone-cottage | 5 (flat walls) | 0.0% | 2 | 3 | 3 | 3 | 2 | 3 | 4 | 3 | grounded the east porch and put a back door under it; added a gabled entry wing south; floor-line beams; added a north stack |
| 3 | runs/20261001-165436-stone-cottage | 3 (flat walls, roof) | 0.0% | 2 | 3 | 3 | 2 | 3 | 3 | 4 | 2 | dropped the north stack for a north lean-to; added north and south dormers |
| 4 | runs/20261001-165855-stone-cottage | 1 (sealed room) | 0.0% | 3 | 4 | 4 | 4 | 3 | 2 | 5 | 3 | cut back to one 13 x 7 block under one gable plus the wing; stack moved to the north wall over the hearth; dormers and lean-tos removed; west woodpile |
| 5 | runs/20261001-170201-stone-cottage | 1 (sealed room) | 0.0% | 3 | 4 | 4 | 3 | 3 | 3 | 4 | 3 | interior: bed moved east, loft table, hall counter on the west wall |
| 6 | runs/20261001-170546-stone-cottage | 0 | 0.0% | 3 | 4 | 4 | 3 | 2 | 3 | 4 | 3 | wing a bay off-centre; west woodshed lean-to; loft lanterns placed by hand (cleared sealed room) |
| 7 | runs/20261001-170942-stone-cottage | 0 | 0.0% | 4 | 4 | 4 | 3 | 4 | 4 | 4 | 4 | a framed window either side on both long walls; stack moved off the wing's axis; passage cleared of its post; back door got a lantern post |
| 8 | runs/20261001-171439-stone-cottage | 0 | 0.0% | 4 | 4 | 4 | 3 | 4 | 4 | 4 | 3 | south dormer; eave moss widened over the verges; damp band of podzol and rooted dirt at the wall foot |

## Delivered
runs/20261001-170942-stone-cottage (build 7). Builds 6, 7 and 8 are all lint-clean with no findings. Build 7 has the highest critic sum, 31, against 30 for build 8 and 26 for build 6, so the rule picks it. Build 8's moss over the verges made the gables read as a mossy hood, and its dormer left a ragged band under the ridge, which cost it a builder point. `blueprints/stone-cottage.py` is the build-8 blueprint, the latest edit. The blueprint that produced the delivered run is kept as `blueprints/stone-cottage.build7.py`.
Palette re-check against build 7's `query stats`: the roof is spruce_stairs 72 and dark_oak_stairs 45 with moss_block 50 over walls of cobblestone, andesite, stone and stone_bricks, so roof and wall are still different families. The frame is dark_oak_log 80, and the only timbers are dark oak and spruce. Nothing from `never` appears: no glass, smooth_stone, birch or sandstone.

## Known issues
- Both gable triangles are spruce boarding with a dark oak king post rather than the wall's stone, so the roof runs down into the gable and the ends read half-timbered (iso_090, iso_270).
- The dark oak stairs in the roof skin fall in square patches rather than singly, so the south slope reads as a patchwork (iso_000, top).
- The south slope's moss is one large patch mid-slope while the eave course stays timber, and the east and west ends carry little (iso_000, iso_315).
- The chimney crown is a 5 x 5 stepped cap on a 3-wide shaft and stands high over the ridge, so it reads as a small tower (iso_045, iso_135, top).
- The woodpile's log ends under the west lean-to read as a panelled door (iso_270, iso_225).
- The turf runs clean to the plinth, with no damp band at the wall foot (top, iso_135). Fixed in build 8, which was not delivered.
- The ground-floor windows run straight up into the timber band under the eave (iso_000, iso_180).
- The loft has no window on the long sides. Its light comes only from the two gable windows (iso_000, iso_180).
- The loft deck reads as stone flags in cut_y06, where boards were intended, and cut_y10 sits mostly above the loft, so the loft is hard to read in the cutaways.

## What the vocabulary lacked
- A `gable_roof(ends=)` fill that stays the wall's material: the delivered gables show spruce and a king post above the wall top. I could not find which call wrote them over the stone ends, and the budget did not allow chasing it.
- A roof material set that keeps the second timber to edges or single cells: weights mottle the skin in clumps, and I wanted spruce as the field with dark oak only at the verges.
- A chimney cap/crown parameter: `chimney` draws a drip ring that reads as a 5-wide crown on a 3-wide stack; I wanted a one-cell corbel.
- A "moss skin" weathering that keeps the stair shape (a moss carpet on a stair is not possible): `weather(reshape=True)` turns stairs into full moss blocks, which flattens the slope into terraces.
- A log-pile primitive: a beam of logs reads as a panelled door end-on; I used `beam` with `axis=x`.
- A cut view through the loft: the default cut_y10 lands at the roof, so the loft room is read only from `query plan --level 2`.
