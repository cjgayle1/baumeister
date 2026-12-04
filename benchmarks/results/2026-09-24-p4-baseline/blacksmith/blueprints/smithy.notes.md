# smithy

## Prompt
a blacksmith's workshop with a chimney

## Palette
- wall: `parts.wall` primary (cobblestone 10, mossy_cobblestone 3, andesite 3, stone 2, stone_bricks 2); secondary (mossy_cobblestone 3, cobbled_deepslate 2, tuff 1) weathered on the lowest two courses; trim (stone_bricks 4, mossy_stone_bricks 2) as quoins; accent cracked_stone_bricks sparsely.
- gable ends: the wall set (`ends=WALL`).
- roof: `parts.roof` (spruce_stairs 5, dark_oak_stairs 2; secondary spruce_planks 3, dark_oak_planks 1; ridge dark_oak_slab; moss_block at the eaves).
- roof trim: `parts.trim` (dark_oak_stairs barge boards, dark_oak_slab fascia and cap; dark_oak_fence accent).
- plinth: `parts.plinth` (cobbled_deepslate 3, mossy_cobblestone 2, tuff 1; drip cobbled_deepslate_slab).
- floor: `parts.floor` primary stone flags at grade (forge floor and yard under the lean-to), secondary spruce planks upstairs, trim stripped_dark_oak_log for the floor-line band.
- frame: `parts.frame` (dark_oak_log jambs, lintels, posts; andesite_slab sills; dark_oak_trapdoor shutters).
- chimney: the wall set, lined with its secondary (deepslate), drip and pot from the wall set's trim/accent.
- ground: `parts.ground` (grass, dirt, path mix; damp accent at the wall foot).
- smithy fittings on top: anvil, grindstone, water_cauldron, smithing_table, blast_furnace, barrel, campfire in the forge.

Roof and wall are different families: true, because the roof is spruce and dark oak timber stairs and the walls and gables are all stone.
Frame darker than the wall, two timbers at most: true, because the frame is dark oak log against grey stone, and the only timbers are dark oak and spruce.

## Plan
- Footprint 11 x 7 (x by z), odd spans, ridge east-west along the long side.
- Two storeys: stone-flag forge room on the deck at y=0 (room y1..4), spruce plank loft deck at y=5, walls run to y=7 as a two-course knee wall; eave y=8, ridge y=12.
- Roof: `parts.roof` timber gable, pitch 1, overhang 1, stone gable ends, dark oak roof trim.
- Asymmetry: a big stone forge chimney straddling the east gable, battered, rising past the ridge; and an open-fronted timber lean-to (the shoeing/working canopy) on the south face, posts on dark oak.
- Door: south, centred at x=5, under the lean-to.
- Rooms: ground is the forge: hearth in the east chimney, blast furnace and anvil beside it, a counter of barrels and smithing table on the west wall, a stair along the north wall rising east to the loft. Loft is the smith's lodging: bed, table, barrel.
- Under the lean-to: stone yard with anvil, grindstone and quenching cauldron.
- Focal element: the chimney stack on the east gable.

## Builds
| # | Run | Lint findings | Raw share | massing | depth | palette | roof | openings | interior | fidelity | builder | What changed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | runs/20260924-144820-smithy | 11 (1 sealed room, 10 flat faces) | 0.0% | 4 | 4 | 4 | 3 | 3 | 3 | 5 | 3 | First build: 11x7 stone shell, loft, east stack, south lean-to canopy. |
| 2 | runs/20260924-145339-smithy | 4 (flat roof faces) | 0.0% | 3 | 4 | 4 | 3 | 4 | 3 | 4 | 3 | Walls up a course (upper windows clear the eave); dark oak roof courses instead of patches; two dormers; buttress and log pile break the long faces; loft table moved so the room is one room. |
| 3 | runs/20260924-145705-smithy | 5 (flat roof faces) | 0.0% | 4 | 4 | 4 | 3 | 4 | 4 | 4 | 3 | Stack moved into the east wall, batter 3 to 1 (no rubble ramp); north dormer off-centre. |
| 4 | runs/20260924-150004-smithy | 4 (flat roof faces) | 0.0% | 4 | 4 | 4 | 3 | 4 | 3 | 4 | 3 | One dark course at the eave only (no stripes); dormers on one axis; roof moss lumps replaced by a damp ground band. |
| 5 | runs/20260924-150432-smithy | 4 (flat roof faces) | 0.0% | 3 | 4 | 3 | 4 | 3 | 3 | 4 | 3 | Dark eave course dropped (roof is spruce field, dark oak edges); dormers without overhang, staggered so they no longer cross the ridge; anvil moved clear of the door path. |
| 6 | runs/20260924-150805-smithy | 4 (flat roof faces) | 0.0% | 4 | 4 | 4 | 3 | 3 | 4 | 5 | 3 | Stack in clean stone with a thinner, dark cap; moss cleaned from the upper walls and gables; west fuel lean-to added as a second asymmetry. |
| 7 | runs/20260924-151140-smithy | 4 (flat roof faces) | 0.0% | 3 | 4 | 4 | 3 | 3 | 4 | 4 | 3 | Upper windows dropped a course; dormers faced in dark oak frame; moss laid in two eave bays. |
| 8 | runs/20260924-151525-smithy | 4 (flat roof faces) | 0.0% | 4 | 4 | 3 | 4 | 3 | 3 | 4 | 3 | West lean-to removed; chimney drip brim carved back to the shaft. |

## Delivered
runs/20260924-150805-smithy (build 6). No build is lint-clean; builds 2 and 4 to 8 tie at four findings (all flat roof courses), and build 6 has the highest critic sum among them (30, against 27 to 29 for the rest). Note the blueprint on disk is build 8's version; build 6's is recorded in that run's directory.

## Known issues
- lint flat_walls: four 13-long roof courses, build (3, 9, 3), (3, 9, 11), (3, 11, 4), (3, 11, 10); the slopes read as one plain spruce field in iso_180 and iso_000.
- The chimney cap's drip ring stands two cells proud all round and reads as a top hat (iso_090, iso_270, iso_135); fixed in build 8, which lost on the score sum.
- The west fuel lean-to repeats the south canopy at the same height and its eave crosses the canopy's at the south-west corner (iso_270, iso_315, iso_000).
- Dormers show stone cheeks and peak just above the main ridge in the straight-on views (iso_000, iso_180); moss on the roof is only two blocks.
- Upper windows sit tight under the eave fascia (iso_180, iso_000); two unglazed dark openings flank the stack on the east face (iso_090).
- Both storeys are the same stone body; the style's stone base under a timber upper is not there (iso_180, iso_225).
- The forge is a campfire in the stack's firebox, visible only from inside; the loft is open to the rafters (sec_x10_e) and cut_y14 shows only the roof.
- Damp ground patches sit out at the apron corners rather than hard against the plinth (top); the path is two blocks long.

## What the vocabulary lacked
- A chimney cap option: the drip ring always stands a cell proud all round; I carved it back with box(air) in build 8.
- A roof-mix control per course or bay: a weighted stair set patches in blocks, and replace() gives only whole courses, so a mottled or banded skin is hard to get.
- A ceiling/collar-joist technique for a loft under a roof, so an upper room does not open to the rafters.
- A way to hand weather() an 'against the wall foot' band: I passed strips by hand, and the damp still reads as patches.
- lean_to always starts at the face's head course; a pent roof over a door needed a shorter face region to sit low.
