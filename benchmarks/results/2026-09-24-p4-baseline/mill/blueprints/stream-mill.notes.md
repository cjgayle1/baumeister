# stream-mill

## Prompt
a mill by a stream, water excluded

## Palette
- Wall (`parts.wall`): primary cobblestone 10, mossy_cobblestone 3, andesite 3, stone 2, stone_bricks 2; secondary (weather, lowest two courses) mossy_cobblestone 3, cobbled_deepslate 2, tuff 1; trim (quoins) stone_bricks 4, mossy_stone_bricks 2; accent cracked_stone_bricks.
- Roof (`parts.roof`, timber default): primary spruce_stairs 5, dark_oak_stairs 2; secondary spruce_planks 3, dark_oak_planks 1; trim dark_oak_slab; accent moss_block (eaves only).
- Roof trim (`parts.trim`): dark_oak_stairs barge, dark_oak_slab fascia and ridge cap, dark_oak_fence accent.
- Plinth (`parts.plinth`): cobbled_deepslate 3, mossy_cobblestone 2, tuff 1; drip cobbled_deepslate_slab.
- Floor (`parts.floor`): ground flags cobblestone 4, andesite 3, stone 3, mossy_cobblestone 1; upper boards spruce_planks 6, dark_oak_planks 1; joists stripped_dark_oak_log; packed_mud in the lean-to.
- Frame (`parts.frame`): dark_oak_log jambs and lintels, andesite_slab sills, stripped_dark_oak_log string course, dark_oak_trapdoor shutters.
- Ground (`parts.ground`): grass_block turf, dirt subsoil, path dirt_path 3 / gravel 1 / coarse_dirt 1, damp accent podzol 2 / rooted_dirt 1 / moss_block 1.
- Stream bed (dry, no water): lined with the wall primary mix, bed gravel 3 / cobblestone 1 / mossy_cobblestone 1, coping from the wall trim, earth banks in the ground part.
- Waterwheel and launder (as delivered): spruce_planks rim, stripped_dark_oak_log spokes and axle, dark_oak_slab paddles, spruce_slab launder trough, dark_oak_log trestle posts.
- Chimney: the wall primary mix without the mossy share, cobbled_deepslate firebox lining, stone_bricks pot (its drip ring is removed).
- Lucam infill: calcite plaster between dark_oak_log framing (the style's "plaster infill in a timber upper" allowance; used only in the lucam).
- Door spruce_door, glazing glass_pane.

Roof and wall are different families: true, because the roof is spruce and dark oak timber stairs while every wall block is stone; the gable ends are built in the wall stone.
Frame darker than the wall, two timbers at most: true, because the frame is dark_oak_log against grey cobblestone, and the only timbers anywhere are dark oak and spruce.

Never-list check: no quartz, concrete, prismarine, copper, sea/soul lantern, glass block, birch, sandstone or smooth stone in the list above.

## Plan
- Footprint: main mill 11 (x, east-west) by 7 (z), odd spans, ratio about 1.6.
- Storeys: two. Ground (the milling floor) flag floor at y0, boarded deck at y5 (5 courses), walls run to y8 as a knee wall over the upper deck.
- Roof: `parts.roof` timber gable, pitch 1, overhang 1, ridge east-west along the long side, gable ends in wall stone, roof_trim barge boards and fascia, moss clumped at the eaves.
- Asymmetry: the waterwheel on the south long wall, offset east of centre; a lean-to cart store on the west gable; the chimney stack on the east gable.
- Door: north (landward) side, centred at x5, path running north.
- Stream: a dry stone-lined channel (no water, per the prompt) running east-west along the south wall; the wheel's bottom paddles hang in it, the axle runs through the wall and onto a pier on the far bank. A plank footbridge crosses it west of the wheel.
- Rooms: ground floor is the mill room (grindstone "millstones" behind the axle, sack barrels along the west wall, hearth on the east stack, stair up along the north wall); the upper floor is the miller's loft (bed, table, grain barrels and hay sacks). Lean-to through a doorway in the west wall.
- Focal element: the waterwheel.

## Builds
| # | Run | Lint findings | Raw share | massing | depth | palette | roof | openings | interior | fidelity | builder | What changed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | runs/20260924-172726-stream-mill | 15 | 0.0% | - | - | - | - | - | - | - | - | First build. Checked by my own look only, no critic run (a process miss). |
| 2 | runs/20260924-173244-stream-mill | 2 | 0.0% | 3 | 4 | 4 | 3 | 4 | 4 | 2 | 3 | Radius-4 wheel; door in the west doorway (the mill room now counts as a room); lucam over the north door; south dormer; no fascia; lighter eave moss. |
| 3 | runs/20260924-173802-stream-mill | 0 | 0.0% | 3 | 4 | 4 | 3 | 4 | 4 | 2 | 3 | Wheel sunk into a deeper race; cross spokes only; empty launder and sluice frame; stack 4 deep; calcite replaces pink white_terracotta. |
| 4 | runs/20260924-174320-stream-mill | 15 | 0.0% | - | - | - | - | - | - | - | - | Wider race running past both ends, lower far bank; one-plane wheel with pier in the bed; axle to a wall-mounted grindstone; table to the loft. Lint regressions (the ring touched only at corners; the loft table cut off the west half) were fixed straight away, without a critic run. |
| 5 | runs/20260924-174414-stream-mill | 0 | 0.0% | 3 | 4 | 4 | 2 | 4 | 3 | 4 | 3 | Face-connected ring; lectern replaces the loft table. |
| 6 | runs/20260924-174727-stream-mill | 0 | 0.0% | 3 | 3 | 4 | 3 | 3 | 3 | 2 | 3 | Dormer moved east off the lucam's line, built in wall stone; eave moss in clumps. |
| 7 | runs/20260924-175204-stream-mill | 0 | 0.0% | 3 | 4 | 4 | 3 | 3 | 3 | 4 | 3 | Race cut into earth with grass banks and a 5-deep ground block; stonecutter under the axle's grindstone; stack drip ring removed, stack moss removed, stone-brick pot. |
| 8 | runs/20260924-175709-stream-mill | 0 | 0.0% | 4 | 4 | 4 | 3 | 4 | 3 | 4 | 3 | Stack narrowed to 3x3 with a sloped stone foot on its east face; launder floor as a thin slab trough. Final build. |

## Delivered
runs/20260924-175709-stream-mill (build 8), final.schem. Five builds are lint-clean (3, 5, 6, 7, 8). Among them build 8 has the highest critic sum: 29, against 27 for builds 3, 5 and 7, and 24 for build 6.

Palette checks re-read against build 8's `query stats` histogram: every roof block is timber (spruce_stairs 68, dark_oak_stairs 59, dark_oak_slab 46) and every wall block is stone, so the roof and wall families differ: still true. The frame is dark_oak_log (130) against grey cobblestone (306), and the only timbers anywhere are dark oak and spruce: still true. No block on the never-list appears.

## Known issues
From the final critique of build 8 (roof 3, interior 3, builder 3 lowest):
- The launder over the wheel reads as a flat plank deck on posts rather than a pitched wheel-house, and its far post reads as a gallows (top, iso_045, iso_225, iso_000).
- The west lean-to's half-pitch slab roof reads as a flat shelf against the gable (top, iso_000, iso_315).
- The lucam's dark-oak barge boards zigzag across the main north slope; the roof reads as several small roofs (iso_225, top).
- The axle does reach the ground floor (it ends at z4 carrying the wall-mounted grindstone over a stonecutter), but the section and cut do not make the link legible; there is no pit wheel (sec_x10_e, cut_y10).
- The loft is a bedroom (bed, lectern, barrels) with no grain bin or hopper, and the lucam's front is a shuttered window, not a loading door (cut_y17, iso_180).
- Moss creeps up the east gable wall beside the stack (iso_090).
- The north ground storey reads as mostly dark frame and shutters; each window's two shutters make a field of dark squares (iso_180).
- South upper windows (x 2 and 7 blueprint) do not line up with the north ones (x 2 and 8), and the east gable has no window (iso_090, plan level 2).
- The dry race is a straight stone-lined channel with a brick coping, closer to a culvert than a natural stream (top, iso_045).
- The ground block is 5 deep under the whole plot, so a lot of each view is dirt.

## What the vocabulary lacked
- A waterwheel: built cell by cell with `box` (ring, spokes, paddles), with care to keep the ring face-connected and to avoid closing a pocket between the banks that lint reads as a room.
- A dry watercourse or race technique (bed, lining, sloped banks, open ends): built from stacked `box` calls.
- A launder or trough, and a sluice gate: built from `floor`, `beam` and `box`.
- A lucam or hoist bay (a jettied timber box with its own gable): built from `walls` + `frame` + `gable_roof` + corbels by `box`. `frame` on a 3-wide box turns every wall cell into a post, so plaster only shows in the middle column.
- A chimney without the wide drip ring, or with a stepped offset above the eave: I removed the ring by drawing `walls(..., "air")` over its course, and added the sloped foot by hand.
- A one-shutter-per-window or folded-shutter option on `framed_opening`/`window_row`.
- Mill machinery blocks (millstone pair, pit wheel, hopper): a wall-mounted grindstone on the axle over a stonecutter stood in for them.
- Moss that grows on roof stairs without turning them into full cubes (e.g. moss_carpet laid on the stairs): `weather(reshape=True)` leaves square green lumps on the eave.
- A flat-walls finding the fascia course could clear: I turned the fascia off rather than break a 13-long fascia run.
