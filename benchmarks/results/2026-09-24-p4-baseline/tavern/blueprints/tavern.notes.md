# tavern

## Prompt
a tavern with a ground-floor common room and rooms above

## Palette
- Ground-storey wall: `parts.wall` whole: primary cobblestone 10 / mossy_cobblestone 3 / andesite 3 / stone 2 / stone_bricks 2; secondary (damp foot) mossy_cobblestone 3 / cobbled_deepslate 2 / tuff 1; trim (quoins) stone_bricks 4 / mossy_stone_bricks 2; accent cracked_stone_bricks.
- Upper-storey wall and gable ends: calcite plaster infill (white_terracotta in build 1), which `prose.never` allows only "as plaster infill in a timber upper storey or gable"; that is exactly where it goes, boxed by dark oak posts, plates and the floor-line beam.
- Frame: `parts.frame`: dark_oak_log posts, plates, jambs, lintels; andesite_slab sills; stripped_dark_oak_log floor-line beam; dark_oak_trapdoor shutters.
- Roof: `parts.roof`: spruce_stairs field, with the table's dark_oak_stairs share moved into continuous runs (eave course and the stairs over each gable) from build 8; spruce_planks 3 / dark_oak_planks 1 behind; dark_oak_slab ridge; moss_block at the eaves.
- Roof edges: `parts.trim`: dark_oak_stairs barge boards, dark_oak_slab fascia and ridge cap.
- Plinth: `parts.plinth`: cobbled_deepslate 3 / mossy_cobblestone 2 / tuff 1, cobbled_deepslate_slab drip.
- Floors: `parts.floor`: flags at grade (cobblestone 4 / andesite 3 / stone 3 / mossy 1), spruce_planks 6 / dark_oak_planks 1 boards upstairs, packed_mud under the lean-to.
- Ground: `parts.ground`: grass_block, dirt, path dirt_path 3 / gravel 1 / coarse_dirt 1, damp accent podzol / rooted_dirt / moss.
- Door spruce_door, glazing glass_pane, lights lantern / wall_torch, sign spruce_wall_hanging_sign.

Roof and wall are different families: true, because the roof is spruce and dark oak timber stairs while the walls are stone below and calcite plaster above; the final histogram has no stone or plaster stairs at all, so none of either is in the skin.
Frame darker than the wall, two timbers at most: true, because dark oak logs read near-black against grey stone and white plaster, and the only other timber is spruce (roof, boards, door).

Never-list check: no quartz, concrete, glass block, birch, sandstone, smooth_stone, copper, soul or sea lantern in any role.

## Plan
- Footprint 13 x 9 (x east-west, z north-south), odd spans, long side about 1.45x the short.
- Storeys: flagged deck y0; stone ground storey walls y1-5 (common room y1-4, board deck y5); timber-framed plaster upper y6-9 as a knee wall, eave at y10.
- Roof: `parts.roof` gable, pitch 1, overhang 1, ridge east-west at y15, plaster gable ends, roof_trim.
- Asymmetry: stone chimney stack on the west gable (hearth into the common room); open lean-to outshot on the east ground wall as the ale-barrel store.
- Door: south long side, centred at x6, framed, with a hanging tavern sign beside it.
- Ground floor: one common room: hearth west, a freestanding bar at x9 with a keeper's aisle and casks racked on the east wall, two tables with benches by the hearth, stair along the north wall climbing east to the NE corner.
- Upper floor (as built from build 2): a landing along the north from the stairhead; a north-west guest room behind a partition at x4; two south guest rooms behind the partition at z4, split at x6. Each has a bed, a window, a table with a candle and a lamp. Above them a boarded ceiling carries a store loft, reached by a second flight from the landing and lit through two dormers.
- Focal element: the south front: framed door under the hanging sign, half-timbered plaster upper with three windows over the stone base.

## Builds
| # | Run | Lint findings | Raw share | massing | depth | palette | roof | openings | interior | fidelity | builder | What changed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | runs/20260924-163132-tavern | 28 (floor_gaps 12, unreachable 1, flat_walls 15) | 0.0% | 4 | 4 | 4 | 3 | 4 | 3 | 4 | 3 | First build. |
| 2 | runs/20260924-163854-tavern | 7 (unreachable 1, sealed 1, off-palette ladder 5) | 0.0% | 4 | 4 | 4 | 3 | 4 | 3 | 4 | 3 | Gable ends flush with posts in plaster (calcite); board ceiling over the rooms and a loft; rooms re-planned (3 rooms around a north landing); windows aligned storey over storey; corbels at floor beam and eave; dormers; fascia off. |
| 3 | runs/20260924-164325-tavern | 2 (unreachable 1, sealed 1) | 0.0% | - | - | - | - | - | - | - | - | Dormers staggered with no overhang; moss lighter; loft ladder replaced by a stairwell (fixes lint). No critic: lint fix only, rebuilt at once. |
| 4 | runs/20260924-164346-tavern | 0 | 0.0% | 4 | 4 | 3 | 3 | 4 | 3 | 4 | 3 | Hay bale moved off the loft stairhead (clears lint). |
| 5 | runs/20260924-164820-tavern | 0 | 0.0% | 4 | 4 | 4 | 4 | 4 | 3 | 4 | 4 | Roof field clean spruce with dark oak scattered singly; chimney stone without moss (moss only at its foot); damp soil as a band on the north and west only. |
| 6 | runs/20260924-165219-tavern | 1 (sealed 1) | 0.0% | - | - | - | - | - | - | - | - | Freestanding bar counter with a keeper's aisle and a longer back-bar of casks; second table by the hearth; a table, candle and stool in each guest room; loft stores grouped and lit. No critic: lint fix only, rebuilt at once. |
| 7 | runs/20260924-165247-tavern | 0 | 0.0% | 4 | 4 | 4 | 3 | 4 | 4 | 5 | 3 | Dormer lantern moved out of the loft passage (clears lint). |
| 8 | runs/20260924-165650-tavern | 0 | 0.0% | 4 | 4 | 4 | 4 | 4 | 4 | 5 | 4 | Dark oak share moved into continuous eave and gable-edge runs; dormer roofs in plain spruce; dormer cheeks in dark oak planks. Final build. |

## Delivered
runs/20260924-165650-tavern (build 8). Lint-clean builds were 4, 5, 7 and 8, so the rule went to the critic's sums: 28, 31, 31 and 33. Build 8 has the highest.

## Known issues
- Chimney cap: the chimney() drip ring reads as a wide flat hat over the ridge (iso_090, iso_000, sec_x10_e, build (2, 17, 6)).
- The east lean-to is an open post-and-roof frame over casks with no door through from the bar, and it hides the east ground wall (iso_045, iso_135, iso_090).
- The plinth breaks under each ground-floor sill, so the deepslate base steps unevenly (iso_180, iso_000).
- Mossy cobble from the wall mix shows on the inside faces of the common room; the cracked_stone_bricks accent is never placed (cut_y06, sec_x10_e).
- Roof moss is three full cubes standing proud of the stair slope, not clumps set into the eave (iso_045, top).
- The east upper storey has one window south of centre and a blank bay north of it (iso_090).
- The north-west guest room is 3 x 3, with five standing cells (plan level 2).
- The sign is a small wall hanging sign by the door, not bracketed out over the street (iso_000).

## What the vocabulary lacked
- A plaster/infill part in the style: the timber upper storey needed a hand-made calcite set, which prose allows but no table lists.
- A chimney cap option (a slab or single-course cap): chimney() always lays a drip ring wider than the stack, and above a short stack it reads as a hat.
- A projecting bracket sign (a sign on a fence arm): a wall hanging sign sits flat by the door.
- A partial-height counter cluster, a bar you stand behind: Cluster.COUNTER only lines a wall, so the freestanding bar is a beam of logs under a beam of slabs.
- A weather option that stays on the exterior face: weathering the wall's lowest courses also moss-stains the inside faces.
- A way to place roof moss flush: weather(reshape=True) puts full moss cubes into stair cells, which stand proud of the slope.
- A jetty technique (an upper storey projecting on corbels): I faked it with a proud floor-line beam, upside-down stair corbels and proud posts.
