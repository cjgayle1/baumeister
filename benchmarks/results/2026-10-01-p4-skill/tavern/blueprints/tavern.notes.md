# tavern

## Prompt
a tavern with a ground-floor common room and rooms above

## Palette
- Ground walls: `parts.wall` primary (cobblestone 10, mossy_cobblestone 3, andesite 3, stone 2, stone_bricks 2); secondary (mossy_cobblestone 3, cobbled_deepslate 2, tuff 1) weathered onto the lowest two courses; trim (stone_bricks 4, mossy_stone_bricks 2) as quoins; accent cracked_stone_bricks, sparse.
- Upper walls and gable ends: calcite plaster infill (build 1 used white_terracotta, which read pink), used only inside the timber upper storey, as `prose.never` permits.
- Frame: `parts.frame`: dark_oak_log posts, jambs and lintels; andesite_slab sills; stripped_dark_oak_log sill beam at the floor line; dark_oak_trapdoor shutters.
- Roof: `parts.roof`: spruce_stairs 5, dark_oak_stairs 2; spruce_planks 3, dark_oak_planks 1 behind; dark_oak_slab ridge; moss_block at the eaves.
- Roof trim: `parts.trim`: dark_oak_stairs barge boards, dark_oak_slab fascia and ridge cap, dark_oak_fence rails.
- Plinth: `parts.plinth`: cobbled_deepslate 3, mossy_cobblestone 2, tuff 1; cobbled_deepslate_slab drip.
- Floors: `parts.floor`: ground flags (cobblestone 4, andesite 3, stone 3, mossy_cobblestone 1); upper boards spruce_planks 6, dark_oak_planks 1.
- Ground: `parts.ground`: grass_block turf, dirt subsoil, path dirt_path 3 / gravel 1 / coarse_dirt 1, damp accent podzol 2 / rooted_dirt 1 / moss_block 1.
- Doors spruce_door, glazing glass_pane.

Roof and wall are different families: true, because the roof is spruce and dark oak timber stairs while the walls are stone below and white plaster above; no roof block is a stone or a plaster.
Frame darker than the wall, two timbers at most: true, because dark oak logs stand against grey stone and white calcite plaster, and the only timbers anywhere are dark oak (frame, trim) and spruce (roof, boards, doors).
Never-list: no block above is on `never` (glass_pane, not glass; andesite_slab, not smooth_stone).

## Plan
- Footprint: ground storey 13 x 9 (x 0..12, z 0..8), odd spans, ratio ~1.45. Upper storey jettied one cell out over both long sides: 13 x 11 (z -1..9), still odd.
- Storeys: stone ground floor, flags at y 0, room y 1..4; plank deck y 5 (5 courses floor to floor); timber-framed plaster upper y 6..10, a knee wall above the deck, rooms open to the roof.
- Roof: `parts.roof` gable, pitch 1, overhang 1, ridge east-west along the 13 side; eave y 11, ridge y 17. Plaster gable ends, dark oak barge boards and fascia.
- Asymmetry: a big stone chimney stack on the west gable only, carrying the common-room hearth.
- Door: south, centred at x 6, framed, with lanterns and a hanging sign under the jetty.
- Rooms: ground is one common room: hearth on the west wall, two tables with benches, a bar counter along the east wall, stair along the north wall rising east. Upper: corridor along the north (z 0..3), a partition at z 4, three guest rooms south (x 1..3, 5..7, 9..11) each with a bed, a stand, a lantern and a south window.
- Focal element: the jettied, dark-timbered upper storey over the stone base, with the chimney stack on the west gable.

## Builds
| # | Run | Lint findings | Raw share | massing | depth | palette | roof | openings | interior | fidelity | builder | What changed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | runs/20261001-201144-tavern | 18 (2 roof_coverage, 16 flat_walls) | 0.0% | 3 | 3 | 2 | 3 | 3 | 3 | 4 | 3 | First build. Critic: no stone base reads (dark oak everywhere), white_terracotta reads pink, moss freckled up the stack. |
| 2 | runs/20261001-201704-tavern | 10 (unreachable 1, sealed 1, off-palette ladder 5, flat_walls 3) | 0.0% | - | - | - | - | - | - | - | - | Stone piers under the jetty, no ground shutters, single-cell sills, calcite plaster, clean stack stone, flue off, ceiling over the upper rooms, ladder to a loft. Not critiqued: lint showed the ladder is off-palette and the loft sealed, so it was rebuilt at once. |
| 3 | runs/20261001-201739-tavern | 8 (unreachable 1, unlit 2, sealed 2, flat_walls 3) | 0.0% | - | - | - | - | - | - | - | - | Ladder and loft dropped; the void under the roof packed with roof backing. Not critiqued: two pockets over the wall heads were left, rebuilt at once. |
| 4 | runs/20261001-201753-tavern | 0 | 0.0% | 3 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | Fill widened over the wall heads. Critic: chimney too big, ground bays still dark timber between the piers, mossy blocks at pier heads. |
| 5 | runs/20261001-202110-tavern | 0 | 0.0% | - | - | - | - | - | - | - | - | Accidental rebuild of build 4 unchanged: the edit script failed and the build ran anyway. Identical to build 4, not critiqued. |
| 6 | runs/20261001-202132-tavern | 0 | 0.0% | 3 | 4 | 4 | 4 | 3 | 3 | 4 | 3 | Ground piers, window and door frames in plain stone_bricks; stack split into a 5-wide base to the eave and a 3-wide flue above; roof moss limited to the skin stairs. Critic: box needs an east outshot, stack crown reads as a top hat, unbroken roof wants dormers. |
| 7 | runs/20261001-202455-tavern | 0 | 0.0% | 4 | 4 | 4 | 3 | 3 | 4 | 4 | 3 | East lean-to keg store (pier at the east gable removed), stack flue ends two over the ridge with a slab drip, two dormers on the south slope with the void behind them packed. Critic: dormers ride above the main ridge, calcite dormer cheeks read as holes, roof moss loose cells. |
| 8 | runs/20261001-202801-tavern | 0 | 0.0% | 4 | 4 | 4 | 3 | 3 | 3 | 4 | 3 | Final build. Dormer faces moved onto the wall line with plank cheeks; roof moss in clumps along the south eave and behind the stack. Critic: dormers still ride above the ridge and their windows light only the packed roof backing; ground windows unframed; no bar counter. |

## Delivered
runs/20261001-201753-tavern (build 4). Every build from 4 to 8 is lint-clean with no findings, so the rule falls to the critic's sum: build 4 scored 31, build 7 scored 29, builds 6 and 8 scored 28. The east lean-to, the narrowed flue and the dormers of builds 6 to 8 cost more on openings, interior and roof than they won on massing. Note: `blueprints/tavern.py` on disk is the build-8 blueprint, and the run directory keeps no copy of the source. Build 4 is builds 6 to 8's blueprint without the DRESSED piers and frames, the split stack, the lean-to, the dormers and the eave-moss calls.
Palette checks re-read against build 4's histogram: the roof is spruce_stairs and dark_oak_stairs over cobblestone, andesite, stone, stone_bricks and calcite walls, with no shared block; the frame is dark_oak_log against grey stone and white calcite; the only timbers are dark oak and spruce. Both hold.

## Known issues
- Chimney crown is oversized: a 5-wide stack rising well over the ridge with a wide cap (iso_225, iso_315, iso_090).
- Ground-floor bays between the stone piers read as dark timber rather than a solid stone base (iso_180, iso_045, iso_135).
- Mossy stone bricks sit at the pier heads under the jetty as well as at their feet (iso_180, iso_000).
- Dark oak stairs blotch the roof slopes instead of lying in courses (iso_180, iso_000, top).
- Ground-floor windows have no shutters, and the door has a lantern on one side only (iso_180, iso_090, iso_000).
- No bar counter in front of the barrels on the east wall of the common room (cut_y06).
- Bedroom lanterns stand on the floor by the doors rather than hanging (cut_y11, plan level 2).
- The hanging sign is too small to read the building as a tavern from the road (iso_000).
- The main block is close to square with a symmetric body apart from the stack (iso_045, iso_135).

## What the vocabulary lacked
- A way to pack the dead space between a ceiling and a roof skin: done by hand with box() columns sized from RoofPlan.skin_y, and by hand again behind each dormer, reading get_block.
- A dormer on a roof with a ceiling under it: dormer() cuts the skin but leaves a void or a sealed pocket behind its face, and its ridge stands above the main ridge when the face sits low on a 45-degree slope.
- A per-cell sill: framed_opening(sill=True) lays a three-wide sill that collided with the plinth; turned off and a single andesite_slab placed with place().
- A chimney that steps in: two chimney() calls (a broad base and a narrower flue) stand in for a stack with offsets.
- A ladder block on the palette tiers: ladder() places minecraft:ladder, which lint reports off-palette, so a loft ladder was dropped.
- A bar counter cluster with a free-standing front: furnish(COUNTER) only lays against a wall.
- A projecting sign bracket: dark_oak_hanging_sign could only hang flat under the jetty.
