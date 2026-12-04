# well-house

## Prompt
a well house and a small storage shed

## Palette
- wall (well house body, shed base course): `parts.wall` primary { cobblestone 10, mossy_cobblestone 3, andesite 3, stone 2, stone_bricks 2 }; secondary { mossy_cobblestone 3, cobbled_deepslate 2, tuff 1 } weathered on the lowest two courses; trim { stone_bricks 4, mossy_stone_bricks 2 } as quoins; accent cracked_stone_bricks sparsely.
- shed upper walls: `parts.floor` secondary { spruce_planks 6, dark_oak_planks 1 } (boards over a stone course).
- roof (both buildings): `parts.roof` primary { spruce_stairs 5, dark_oak_stairs 2 }, secondary { spruce_planks 3, dark_oak_planks 1 }, trim dark_oak_slab, accent moss_block at the eaves.
- roof trim: `parts.trim` primary dark_oak_stairs (barge), secondary dark_oak_slab (fascia), trim dark_oak_slab (ridge), accent dark_oak_fence (windlass posts).
- plinth: `parts.plinth` primary { cobbled_deepslate 3, mossy_cobblestone 2, tuff 1 }, trim cobbled_deepslate_slab.
- floor: `parts.floor` primary { cobblestone 4, andesite 3, stone 3, mossy_cobblestone 1 } in the well house; packed_mud (accent) in the shed.
- frame: `parts.frame` primary dark_oak_log (jambs, lintels, shed corner posts), secondary andesite_slab (sills), trim stripped_dark_oak_log (windlass beam), accent dark_oak_trapdoor (shutters).
- ground: `parts.ground` grass_block / dirt / path { dirt_path 3, gravel 1, coarse_dirt 1 } / damp accent { podzol 2, rooted_dirt 1, moss_block 1 }.
- well: mossy_cobblestone_wall curb, water_cauldron, iron_chain, lantern; shed: barrels, hay_block, composter (decor on top of the tables). Door spruce_door, glazing glass_pane.

Roof and wall are different families: true, because the roof is spruce and dark oak stairs over walls of cobblestone/andesite/stone, so timber reads against stone; the shed's plank boards sit under a stair roof with a dark-oak barge and fascia edge, and from build 5 both buildings' gable ends are in the wall's stone, not the roof's timber.
Frame darker than the wall, two timbers at most: true, because the frame is dark_oak_log against grey stone and the only timbers in the build are dark oak and spruce.
Never-list check: none of quartz, concrete, prismarine, copper, sea/soul lantern, glass block, birch, sandstone or smooth stone appear.

## Plan
- Footprint: well house 7 (x) by 9 (z), ridge north-south; storage shed 5 by 7, ridge north-south, standing 3 cells east of the well house and set 2 cells back (north) so the well house leads.
- Storeys: one each. Well house walls 4 courses (storey_courses 5 floor to floor); shed walls 4 courses too (a stone course under three of boards). Both were raised to 5 in builds 6 to 8.
- Roof: `parts.roof` timber gables. Well house pitch 2 (span 7 ≤ 9, the steep medieval roof), overhang 1, ridge N-S; shed pitch 1, overhang 1, ridge N-S. roof_trim on both, moss weathered at the eaves.
- Asymmetry: the shed itself, smaller, lower and set back on one side of the well house; plus a log pile lean-to on the shed's east side.
- Door side: both face south. Well house started with a wide (3) open arched doorway on its south gable; from build 2 it is a framed spruce door. Shed has a spruce door.
- Rooms: well house is one room with the well curb (3x3 mossy wall ring, water_cauldron centre), windlass posts and beam with chain and a hanging lantern; barrel and a bench. Shed is one storage room: barrels, hay, composter, counter, lantern. No stairs (single storey each).
- Focal element: the steep timber gable of the well house over its framed south door (the open arch of build 1 did not survive).

## Builds
| # | Run | Lint findings | Raw share | massing | depth | palette | roof | openings | interior | fidelity | builder | What changed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | runs/20261001-203431-well-house | 7 | 0.0% | 3 | 3 | 4 | 3 | 3 | 2 | 4 | 3 | First build: 7x9 stone well house at pitch 2 with open arch, 5x7 boarded shed 3 cells east, lean-to log store. |
| 2 | runs/20261001-203832-well-house | 8 | 0.0% | – | – | – | – | – | – | – | – | Windlass posts removed; arch became a framed spruce door; shed moved 2 east; stone buttresses (wall_relief outset 2) on the well house; plank ceilings added. Not sent to the critic: the ceilings made sealed lofts, so I went straight to the lint fix. |
| 3 | runs/20261001-203958-well-house | 1 | 0.0% | 3 | 3 | 3 | 3 | 2 | 3 | 3 | 3 | Roof voids packed solid instead of lofts (no unreachable storey, no roof faces); windlass beam raised; single chain. |
| 4 | runs/20261001-204254-well-house | 0 | 0.0% | 4 | 4 | 4 | 3 | 3 | 4 | 3 | 3 | Well moved to the north end (room no longer split); north windows on both buildings; shed lantern hung from the ceiling. |
| 5 | runs/20261001-204622-well-house | 0 | 0.0% | 4 | 4 | 4 | 3 | 4 | 3 | 3 | 3 | Roof field spruce-only with dark oak backing and edges; gable planes turned to wall stone; shed gables in stone; moss only on the eave course. |
| 6 | runs/20261001-204950-well-house | 1 | 0.0% | – | – | – | – | – | – | – | – | Well-house walls raised one course; a dark board course under the verge in each gable; water sunk into a lined shaft. Not sent to the critic: it had one flat-wall finding, the shed's east eave now inside the room courses. |
| 7 | runs/20261001-205018-well-house | 0 | 0.0% | 3 | 4 | 3 | 3 | 4 | 3 | 3 | 3 | Shed walls raised one course to clear that finding. |
| 8 | runs/20261001-205353-well-house | 0 | 0.0% | 3 | 4 | 4 | 4 | 3 | 3 | 3 | 3 | Final: well house to pitch 1; water cauldron set in the deck (no block hanging below grade); buttresses in the wall's cobble mix. |

## Delivered
runs/20261001-204622-well-house (build 5). Builds 4, 5, 7 and 8 are all lint-clean with zero findings. Builds 4 and 5 tie on the highest critic sum, 28 (build 8 scores 27, build 7 scores 26), and the rule breaks the tie toward the later build, so build 5 is delivered. All of its renders were re-read after build 8. The blueprint on disk is the build 8 state; build 5's exact blueprint is kept at runs/20261001-204622-well-house/iter_01/blueprint.py. The palette checks hold against its histogram: the roof is spruce stairs (120) with dark oak stairs (30) only at the barge boards, over cobble, andesite and stone walls. The timbers are dark oak and spruce only, and the dark_oak_log frame stands dark against the grey stone. Nothing from the never-list appears.

## Known issues
- Grey gable stone shows at the ends of the dark backing courses along every verge, so the roof looks holed at its edges (iso_270, iso_090, iso_045). Fixed in build 6 with a dark board course, but that build was not delivered.
- The steep pitch-2 well-house roof takes about two-thirds of each elevation and reads as stacked shelves with dark risers (iso_000, iso_180, iso_045).
- The well is a water cauldron in a mossy-wall curb at deck level plus one, with a beam and chain over it. There is no visible shaft, and nothing outside says "well" (cut_y06, iso_000).
- The room is tight: one-cell aisles beside the curb (cut_y06).
- The two buildings read as twins: parallel N-S ridges, both gables south, a narrow slot between the eaves (top, iso_045).
- The upper gable of the well house carries some mossy stone (iso_180).
- Neither door has a lantern or a barrel beside it outside (iso_000).

## What the vocabulary lacked
- A ceiling or roof-void fill tied to a roof. A deck under the eave makes a sealed one-high "loft" storey, and with no deck the room's courses run up into the roof, so its 11-long slopes trip flat_walls. I packed the void with a per-column box() driven by RoofPlan.skin_y instead.
- A way to dress gable planes at pitch 2. The roof's plank backing shows in the gable and between the verge stairs. I used replace() column by column against RoofPlan.
- A well, or any shaft or curb primitive with water: water is off-palette, and a cauldron can't hang. I used a water_cauldron in a wall ring.
- Hanging a chain under a chain is refused, so a well rope can only be one link long.
- An open-sided shelter on posts (a well canopy or a lych roof) that lint reads as a room with a way in. The 3-wide open arch in build 1 was not counted as a door.
- A per-side ridge choice for stone_gables-style helpers, so I could turn the shed's ridge east-west without rewriting the gable logic.
- A way to break the flat run of a plinth or fascia except by something standing two cells proud. Buttresses at outset 2 were the only tool.
