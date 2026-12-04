# blacksmith

## Prompt
a blacksmith's workshop with a chimney

## Palette
- wall: `parts.wall` — primary cobblestone 10 / mossy_cobblestone 3 / andesite 3 / stone 2 / stone_bricks 2; secondary (low weathering) mossy_cobblestone 3 / cobbled_deepslate 2 / tuff 1; trim (quoins) stone_bricks 4 / mossy_stone_bricks 2; accent cracked_stone_bricks.
- roof: `parts.roof` — primary spruce_stairs 5 / dark_oak_stairs 2; secondary spruce_planks 3 / dark_oak_planks 1; trim dark_oak_slab (ridge); accent moss_block (eave clumps).
- roof edges: `parts.trim` — dark_oak_stairs barge boards, dark_oak_slab fascia and ridge cap, dark_oak_fence accent (rails).
- plinth: `parts.plinth` — cobbled_deepslate 3 / mossy_cobblestone 2 / tuff 1, drip cobbled_deepslate_slab.
- floor: `parts.floor` — ground flags cobblestone 4 / andesite 3 / stone 3 / mossy_cobblestone 1; loft boards spruce_planks 6 / dark_oak_planks 1; joist stripped_dark_oak_log.
- frame: `parts.frame` — dark_oak_log posts/jambs/lintels, andesite_slab sills, dark_oak_trapdoor shutters.
- chimney: the wall set (stone stack, deepslate/mossy lining, stone-brick drip, cracked pot).
- ground: `parts.ground` — grass_block turf, dirt subsoil, dirt_path 3 / gravel 1 / coarse_dirt 1 path, podzol/rooted_dirt/moss damp band.
- door spruce_door, glazing glass_pane. Furniture on top: anvil, grindstone, smithing_table, blast_furnace, cauldron, barrels, bed, lanterns, campfire.
Roof and wall are different families: true, because the roof skin is spruce and dark oak stairs (timber) and the walls are cobblestone/andesite/stone (stone); the gable ends are the wall's stone.
Frame darker than the wall, two timbers at most: true, because the frame is dark_oak_log against grey stone, and the only timbers are dark oak (frame, trim) and spruce (roof skin, boards, door).
Re-checked against the build 8 histogram. The roof skin is spruce_stairs 115 and dark_oak_stairs 51, and the walls are cobblestone 242, andesite 90, stone 68 and stone_bricks 96, so the roof and walls stay different families. The only timbers are dark_oak_* (log 117, stairs, slab, stripped log, trapdoor, fence) and spruce_* (stairs, planks, door), and the dark oak frame reads dark against the grey stone. Both checks still hold.
Never-list check: none of the chosen blocks (no glass block, birch, sandstone, smooth_stone, quartz, copper, soul/sea lanterns) is on `never`.

## Plan
- Footprint 13 x 9 (x by z), odd spans, ratio 1.44; ridge runs east-west along the long side.
- Storeys: ground workshop, deck y0, walls y1..7; loft deck at y5 (storey_courses 5) over the east part only (x6..11), with a knee wall y6..7 above it; the forge end (x1..5) is open to the rafters.
- Roof: `parts.roof` timber gable, pitch 1, overhang 1, wall-stone gable ends, roof_trim in dark oak, moss clumps at the eaves.
- Asymmetry: the big forge stack straddling the west gable; an open-sided lean-to forge shed on the east gable on dark oak posts, with a flagged floor, quench cauldron and grindstone.
- Door: south wall, centred at x6, framed, path leading south.
- Rooms: ground — forge hearth (chimney firebox) at the west wall, anvil, smithing table, blast furnace, cauldron in the hot end; counter of barrels and work blocks against the east wall under the loft. Loft — the smith's bed and storage, reached by a stairwell flight along the north wall rising east, railed at the open edge.
- Focal element: the battered stone forge chimney on the west gable, rising three courses over the ridge.

## Builds
| # | Run | Lint findings | Raw share | massing | depth | palette | roof | openings | interior | fidelity | builder | What changed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | runs/20261001-183534-blacksmith | 20 (17 flat walls, unsupported door, unlit room, sealed room) | 0.0% | 4 | 3 | 4 | 4 | 3 | 4 | 5 | 4 | First build of the plan. |
| 2 | runs/20261001-184108-blacksmith | 3 (flat walls: 2 eave courses, east gable) | 0.0% | 4 | 4 | 3 | 3 | 4 | 3 | 5 | 3 | Proud dark oak posts on both long walls, apron laid first, plinth reserves the window bays, loft rail closed to the stair head with a lantern, a south loft window and a door hood, a bigger chimney batter, and two dormers tried. |
| 3 | runs/20261001-184449-blacksmith | 0 | 0.0% | 4 | 4 | 4 | 3 | 3 | 4 | 4 | 4 | Moss kept below course 3, dark oak stairs moved into a single eave band, moss_block replaced by moss carpet, beam ends over the posts, a hoist beam on the east gable. |
| 4 | runs/20261001-184719-blacksmith | 0 | 0.0% | – | – | – | – | – | – | – | – | Not critiqued: a failed edit script left the blueprint unchanged, so this run is identical to build 3. It still counts against the budget. |
| 5 | runs/20261001-184738-blacksmith | 0 | 0.0% | 4 | 4 | 4 | 4 | 3 | 4 | 5 | 4 | Removed the dormers, which did not read as dormers. Heavier moss clumps on the north slope. |
| 6 | runs/20261001-185018-blacksmith | 0 | 0.0% | 4 | 4 | 4 | 4 | 3 | 4 | 5 | 4 | Chimney batter cut from 3 to 1 and the stack made 4 deep. A two-wide shop hatch by the forge on the south front. A north loft window. Wall plates closing the eave pocket. |
| 7 | runs/20261001-185321-blacksmith | 0 | 0.0% | 4 | 4 | 4 | 4 | 3 | 4 | 5 | 4 | South posts reset to x 1/4/8/12 so the door has its own bay. Hatch and east window moved into their bays. A second north ground window. |
| 8 | runs/20261001-185607-blacksmith | 0 | 0.0% | 4 | 4 | 4 | 4 | 4 | 4 | 5 | 4 | Both north ground windows on one sill line, shutters on every window, a propped flap over the shop hatch, the east-bay post moved off the window. Final build. |

## Delivered
runs/20261001-185607-blacksmith (build 8). Builds 3 and 5 to 8 are all lint-clean, and build 8 has the highest critic sum among them, 33 against 32 for builds 5 to 7 and 30 for build 3.

## Known issues
- The chimney cap's drip ring flares one cell out all round and reads as a top hat over the stack (iso_090, sec_x10_e, iso_045).
- The west face of the stack is a tall plain run with no set-off or shoulder (iso_225, iso_315).
- The stack is the cleanest stone on the building, with no soot near the pot, and ageing is about 8% of the stone, a little under the style's tenth (iso_090, stats).
- The roof moss still falls in a regular rhythm between the beam ends on both slopes (iso_000, iso_180, top).
- The beam ends over the posts stand a cell outside the eave line and read as stubs from above (top, iso_090).
- The south loft window sits right under the wall plate with no lintel of its own, and the shop hatch reads as a dark hole from the street (iso_000).
- The lanterns under the loft hang from the deck with no chain. In cut_y06 they read as standing among the tools.
- The door path is a short three-cell stub (top).

## What the vocabulary lacked
- A chimney cap option. `chimney` always lays a drip ring one cell proud plus a pot, and nothing sets the drip to flush or slab or puts a set-off shoulder partway up the stack. I lived with the flared crown.
- A hanging lantern on a chain. `light_rhythm` hangs lanterns straight off the deck. I wanted `iron_chain` + `lantern[hanging=true]` as one call.
- A dormer for a wall-plate (eyebrow) window at the eave. `dormer` needs its face one course above the skin, and on this 9-span loft that puts the glass above head height, so I dropped the dormers and used gable and knee-wall windows.
- An eave-level rafter-tail or bracket technique. To break the flat eave course I placed stripped log beam ends by hand with `beam`, and they stick out past the overhang.
- A shop hatch or serving counter. I built it from `doorway` + `framed_opening(glazing=None)` + a trapdoor flap laid with `beam`, and it reads as a hole.
- A way to weather stone toward soot rather than moss, such as `weather` with a darkening ramp up a stack.
