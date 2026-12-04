# farmhouse

## Prompt
a farmhouse with an attached barn

## Palette
- Wall (house and barn): `parts.wall` whole. Primary cobblestone 10, mossy_cobblestone 3, andesite 3, stone 2, stone_bricks 2; secondary mossy_cobblestone 3, cobbled_deepslate 2, tuff 1 weathered onto the lowest two courses; trim stone_bricks 4, mossy_stone_bricks 2 as quoins; accent cracked_stone_bricks, sparse.
- Roof (both roofs): `parts.roof`. Primary spruce_stairs 5, dark_oak_stairs 2; secondary spruce_planks 3, dark_oak_planks 1; trim dark_oak_slab ridge; accent moss_block in clumps at the eaves.
- Roof edge: `parts.trim`. dark_oak_stairs barge boards, dark_oak_slab fascia and ridge cap, dark_oak_fence for rails and the hoist.
- Plinth: `parts.plinth`. cobbled_deepslate 3, mossy_cobblestone 2, tuff 1; drip cobbled_deepslate_slab.
- Floor: `parts.floor`. House ground floor flags (primary: cobblestone 4, andesite 3, stone 3, mossy_cobblestone 1); upper deck and barn loft spruce_planks 6, dark_oak_planks 1; stripped_dark_oak_log edge beams; barn floor packed_mud (accent).
- Frame: `parts.frame`. dark_oak_log posts, jambs, lintels and barn bays; andesite_slab sills; stripped_dark_oak_log wall plate; dark_oak_trapdoor shutters.
- Ground: `parts.ground`. grass_block turf, dirt subsoil, path dirt_path 3, gravel 1, coarse_dirt 1; damp accent podzol 2, rooted_dirt 1, moss_block 1 at the wall foot.
- Doors spruce_door, glazing glass_pane, lights lantern / wall_torch. Barn contents hay_block, spruce_fence stalls, barrels, composter, cauldron.

Roof and wall are different families: true, because every wall is stone from `parts.wall` and both roofs are spruce and dark oak stairs from `parts.roof`; no wall of either building is planked, so no wood sits in a wall face except the dark frame.
Frame darker than the wall, two timbers at most: true, because the frame is dark_oak_log against grey cobblestone, and the only timbers anywhere are dark oak (frame, trim) and spruce (roof, boards, doors).
Never-list check: no quartz, concrete, prismarine, copper, sea or soul lantern, glass block, birch, sandstone or smooth stone is on the list.

## Plan
- Footprint: house 13 x 9 (x0..12, z0..8), ridge east-west. Barn 11 x 13 (x12..22, z-2..10) on the house's east gable, ridge north-south, sharing the house's east wall. An L/T: the barn is the larger, taller mass (ridge 14 vs 13), the house the lived-in front.
- Storeys: house two storeys at 5 courses: flag deck y0, plank deck y5, walls to y7 (knee wall 2), eave y8. Barn one tall volume, walls to y7, a hayloft deck at y5 over its north half.
- Roofs: `parts.roof` timber, pitch 1, overhang 1, both gables in the wall stone, roof_trim barge boards and ridge. The house roof runs into the barn's west slope; overlap carved by column against RoofPlan.skin_y.
- Asymmetry: the barn on the east gable, a battered stone chimney on the west gable, a door hood on the south.
- Door: house door centred on the south face (x6). Barn cart door 3 wide on the barn's south gable, loft door over it. Internal doorway house to barn through the shared wall.
- Rooms: house ground floor a hall-kitchen: hearth on the west, table centre, counter on the east wall, stair up along the north wall rising east. Upper floor: two bed nooks on the south wall under the roof, rail around the stairwell. Barn: earth floor, stalls along the east wall, hay stacks, ladder on the west wall to the hayloft.
- Focal element: the barn's south gable with its big framed cart door and loft door, beside the house's framed front door and chimney.

## Builds
| # | Run | Lint findings | Raw share | massing | depth | palette | roof | openings | interior | fidelity | builder | What changed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | runs/20260924-152336-farmhouse | 28 (flat_walls 22, off_palette 6 ladder) | 0.0% | 4 | 3 | 3 | 4 | 4 | 4 | 4 | 4 | first build |
| 2 | runs/20260924-152844-farmhouse | 21 (flat_walls 21) | 0.0% | 4 | 4 | 4 | 4 | 3 | 3 | 4 | 3 | barn north gable posts, girt and byre door; floor-line girts on the house; mossy stone cleared above y3; ladder replaced by a stair |
| 3 | runs/20260924-153319-farmhouse | 22 (flat_walls 20, unsupported_doors 2) | 0.0% | 4 | 3 | 3 | 4 | 3 | 3 | 4 | 3 | cart doors on a centre post; upper windows aligned over the ground pair; both wall plates raised a course |
| 4 | runs/20260924-153701-farmhouse | 19 (flat_walls 19, 15 of them roof) | 0.0% | 4 | 4 | 4 | 4 | 3 | 3 | 3 | 3 | barn south gable framed (tie beam, posts, king post); proud posts up the house faces; roof moss confined to the eave courses; cart-door threshold |
| 5 | runs/20260924-154048-farmhouse | 18 (flat_walls 18, 14 of them roof) | 0.0% | 4 | 4 | 4 | 4 | 4 | 3 | 4 | 3 | one wide cart entry with open leaves; lantern and bench at the house door; north barn gable framed like the south |
| 6 | runs/20260924-154436-farmhouse | 20 (flat_walls 18, sealed_rooms 1, unlit_rooms 1: a stall pocket) | 0.0% | 4 | 4 | 4 | 4 | 4 | 3 | 4 | 4 | fenced stalls with gates under the loft; barn openings unglazed; second light upstairs |
| 7 | runs/20260924-154858-farmhouse | 19 (flat_walls 18, sealed_rooms 1: stall pocket) | 0.0% | 4 | 4 | 4 | 4 | 3 | 4 | 3 | 3 | loft floored over the whole barn with a stairwell and posts; gates opened; counter without smokers; barn vents slatted in spruce fence (fixing a build-6 regression) |
| 8 | runs/20260924-155423-farmhouse | 18 (flat_walls 18: 14 roof, 4 barn gable fill) | 0.0% | 4 | 4 | 4 | 4 | 4 | 3 | 4 | 4 | cart entry 5 wide by 4 tall under a proud lintel, loft door raised, hoist; third north window each storey; path from house door to cart entry; stall opened (sealed_rooms cleared). Final build |

## Delivered
runs/20260924-155423-farmhouse (build 8). No build is lint-clean: every one has flat-walls faces, mostly on the roof slopes. Builds 5 and 8 tie for fewest findings at 18. Build 8 has the higher critic sum (31 against 30), so the rule picks it. It is also the only build besides build 7 with no sealed, unlit or door findings.
Palette re-check against its histogram: the walls are stone (cobblestone, andesite, stone, stone_bricks, mossy variants, tuff, cobbled_deepslate) and the roof is spruce_stairs 164 and dark_oak_stairs 122, so the roof and the wall are different families. The frame is dark_oak_log 341 plus stripped_dark_oak_log 66, darker than the grey stone. The only timbers are dark oak and spruce. No never-list block appears; glazing is glass_pane only.

## Known issues
- flat_walls: 14 roof faces (the long house slopes and the barn's east slope, 12 to 15 long) and 4 barn gable fill faces at build (15, 5, 1), (15, 9, 1) and (15, 9, 15). The posts are flush with the infill (iso_000, iso_180, iso_090).
- The critic's top final finding, "no way up to the barn loft", is wrong. A spruce stairwell rises along the barn's east wall at build x24, z12 to z8 (query block confirms it). The loft is not derived as a room, so it does not show in the plan's room list.
- The barn ground floor is sparse: one stall pair, hay, a trough and a composter (cut_y06).
- The house ground storey reads as timber-heavy: proud posts every four cells and 341 dark oak log against 356 cobblestone. It is not the solid stone base the style prefers (iso_180, iso_000).
- There is no cracked_stone_bricks accent. The replace() that cleans the upper walls swaps it out above y3, and none lands below (iso_000).
- The roof moss reads as flat green panels at the valley where the house roof meets the barn (iso_000, iso_180, around build (13, 9, 3) and (13, 9, 13)).
- The barn is dressed much like the house: stone, frame and shutters. Only the cart entry, the loft door and the slatted vents say barn (iso_090, iso_180).
- The chimney cap's stone-brick drip ring is wide for the stack (iso_090, sec_x14_e).
- The house's upper windows sit tight under the eave fascia (iso_180).

## What the vocabulary lacked
- Roof intersections: no primitive joins two gable roofs at a valley. I built both roofs and carved the overlap column by column against RoofPlan.skin_y with box("air"). A valley or cross-gable technique would do this cleanly and dress the valley.
- An infill panel set back behind flush frame posts (a timber-framed gable with recessed infill): wall_relief(inset=) cuts the panels back but would also cut the room behind, so the barn gables stayed flat fill.
- A barn or cart door: a wide opening with two tall plank leaves. The doors are two-block spruce doors set open at the jambs.
- A path between two points: apron paths only run straight out from one face, so the path from the house door to the cart entry was place() calls with GROUND.pick.
- Weathering that stays on a roof's surface: weather(reshape=True) turns stairs into full moss blocks that read as pads standing proud of the slope. A moss-carpet overlay or a moss-coloured stair would read better.
- Loft detection: a floored barn loft reached by a stairwell is not derived as a storey, so neither lint nor the plan confirms it is reachable.
