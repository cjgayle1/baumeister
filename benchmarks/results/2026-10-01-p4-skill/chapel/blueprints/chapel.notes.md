# chapel

## Prompt
a small chapel with a bell tower

## Palette
- wall: `parts.wall` — primary cobblestone 10 / mossy_cobblestone 3 / andesite 3 / stone 2 / stone_bricks 2; secondary (low-course weathering) mossy_cobblestone 3 / cobbled_deepslate 2 / tuff 1; trim (quoins, buttresses) stone_bricks 4 / mossy_stone_bricks 2; accent cracked_stone_bricks.
- roof: `parts.roof` — spruce_stairs 5 / dark_oak_stairs 2, behind-stair fill spruce_planks 3 / dark_oak_planks 1, ridge dark_oak_slab, eave moss moss_block.
- trim: `parts.trim` — barge board dark_oak_stairs, fascia dark_oak_slab, ridge cap dark_oak_slab, accent dark_oak_fence.
- plinth: `parts.plinth` — cobbled_deepslate 3 / mossy_cobblestone 2 / tuff 1, drip cobbled_deepslate_slab.
- floor: `parts.floor` — flags cobblestone 4 / andesite 3 / stone 3 / mossy_cobblestone 1; belfry deck spruce_planks 6 / dark_oak_planks 1.
- frame: `parts.frame` — dark_oak_log jambs/lintels, andesite_slab sills, dark_oak_trapdoor shutters (unused on lancets).
- ground: `parts.ground` — grass_block turf, dirt subsoil, path dirt_path 3 / gravel 1 / coarse_dirt 1, damp band podzol 2 / rooted_dirt 1 / moss_block 1.
- fittings: spruce_door, glass_pane, spruce_stairs pews, lectern, candles, bell, wall_torch, lantern.

Roof and wall are different families: true, because the roof is spruce and dark oak timber stairs over a wall of cobblestone, andesite and stone, and the gable ends are filled in the wall's stone.
Frame darker than the wall, two timbers at most: true, because the frame is dark_oak_log against grey stone, and the only timbers are dark oak (frame, trim) and spruce (roof, boards, door, pews).
Never list checked: no block above is on `never` (glass_pane, not glass; andesite_slab, not smooth_stone).
Rechecked against the delivered build-8 histogram: the roof is spruce_stairs/planks and dark_oak_stairs/slab over cobblestone, stone_bricks, stone and andesite walls; the only timbers are spruce and dark oak; nothing on `never` appears.

## Plan
- Footprint: nave 9 × 13 (x 0..8, z 0..12), odd spans, long side about 1.5 × short. Chancel 5 × 3 off the north gable (x 2..6, z -3..-1). Bell tower 5 × 5 at the south-west corner (x -4..0, z 9..13), sharing the nave's west wall and standing one cell proud of the south front. (As built: the chancel grew to 5 × 5 and the tower moved to the middle of the west wall, x -4..0, z 4..8, rising to y 25.)
- Storeys: one tall nave storey, flags at y 0, walls y 1..5 (storey_courses 5). The tower has a ground room and a belfry deck at y 13, reached by a ladder against its west wall. (As built: nave walls y 1..7; tower decks at y 10 and y 20, ladder from the floor to the belfry.)
- Roof: `parts.roof` timber, pitch 2 (prose.roof: steep suits a chapel and a tower), overhang 1, ridge running north–south along the nave; the chancel has a lower pitch-2 gable; the tower carries a steep pitch-2 hip spire. Gable ends in the wall set. roof_trim gives dark oak verges and fascia. (As built: the skins are spruce only, with two dark oak courses on the nave; the tower cap is a pitch-1 stair pyramid with a one-cell eave.)
- Asymmetry: the tower on the south-west corner only, and the chancel off the north end. (As built: the tower is on the west flank, with a timber porch on the south door.)
- Door: south gable front, centred at x 4, framed, with a path leaving south.
- Rooms: the nave with two banks of spruce pews either side of a centre aisle facing north; the chancel through a 3-wide arch, with a lectern and candles as altar; the tower ground room off the nave's south-west corner through a doorway, ladder up to the belfry with the bell and a lantern.
- Depth: plinth around everything, quoins, buttresses between the nave windows, a string course around the tower at the belfry floor.
- Windows: lancets 1 wide and 3 tall (one taller than `window_height` because a chapel window is a lancet), framed in dark oak, three on the east wall, two on the exposed west wall, one in the chancel's north end, one over the door.
- Focal element: the belfry with open arches and its bell under the spire.

## Builds
| # | Run | Lint findings | Raw share | massing | depth | palette | roof | openings | interior | fidelity | builder | What changed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | runs/20261001-175848-chapel | 75 across 5 checks (49 floating spire cells, 3 sealed rooms, 1 unlit, 14 ladder off-palette, 8 flat faces) | 0.0% | 3 | 4 | 3 | 3 | 4 | 3 | 4 | 3 | First build. |
| 2 | runs/20261001-180512-chapel | 23 across 4 checks (unreachable tower storey, unlit spire pocket, 20 ladder, 1 flat face) | 0.0% | 3 | 3 | 3 | 3 | 3 | 2 | 4 | 3 | Tower raised a storey clear of the ridge and moved to mid west wall; spire filled to rest on shaft; nave walls raised; east stack added. |
| 3 | runs/20261001-180947-chapel | 27 across 2 checks (20 ladder, 7 flat faces) | 0.0% | 3 | 3 | 3 | 3 | 3 | 4 | 4 | 3 | Stack and hearth swapped for an east lean-to; ladder runs through both tower decks; spire fill only above the shaft. |
| 4 | runs/20261001-181355-chapel | 28 across 2 checks (20 ladder, 8 flat faces) | 0.0% | 4 | 3 | 3 | 3 | 3 | 2 | 4 | 3 | Nave walls down a course; lean-to moved to the south door as a porch; spire laid in spruce alone; timber cross on the spire. |
| 5 | runs/20261001-181731-chapel | 26 across 2 checks (20 ladder, 6 flat roof faces) | 0.0% | 4 | 4 | 3 | 3 | 4 | 3 | 4 | 3 | Chancel deepened to 5 × 5 with an altar under the north window; third east lancet; stepped buttresses between east lancets. |
| 6 | runs/20261001-182204-chapel | 26 across 2 checks (same) | 0.0% | 4 | 4 | 4 | 3 | 4 | 3 | 5 | 4 | Roof skins in spruce with dark oak only at the edges; moss cleaned off upper courses; damp under the eaves; cracked stone bricks. |
| 7 | runs/20261001-182536-chapel | 26 across 2 checks (same) | 0.0% | 4 | 4 | 4 | 3 | 4 | 3 | 4 | 3 | Spire flush at pitch 3; two dark oak bands in the nave skin; nave north gable closed where the chancel roof ran into it. |
| 8 | runs/20261001-182904-chapel | 26 across 2 checks (same) | 0.0% | 4 | 4 | 4 | 4 | 3 | 3 | 5 | 4 | Tower cap as a 45-degree stair pyramid with a one-cell eave; roof moss only on the eave course; timber altar; lectern out of the chancel arch. |

## Delivered
runs/20261001-182904-chapel (build 8), `final.schem`. No build is lint-clean. Builds 3 to 8 each fail the same two checks: 20 ladder cells counted off-palette (the ladder is the only climber the vocabulary has) and the long east roof slope. Build 2 has a lower raw count (23 against 26), but it fails four checks, including an unreachable tower storey and an unlit room. I read "fewer findings" as fewer failing checks, not cells, so builds 3 to 8 rank level on findings. Among them, builds 6 and 8 tie on the highest critic sum, 31, and the rule then takes the latest build, which is 8.

## Known issues
- Lint flat_walls: the east nave roof slope is 6 faces, 15 long, at build (15, 8, 6) to (10, 19, 6). A dormer does not work on a pitch-2 slope, and an earlier chimney read as a second tower (iso_090).
- Lint off_palette_blocks: 20 ladder cells in the tower at build (3, 2..21, 12). The ladder is the climber the stairs/ladder check needs.
- The porch roof reads as a flat box over a single door, and there is almost no path south of it (iso_000).
- The lowest west window of the tower sits on the plinth, and the openings are spaced unevenly up the shaft (iso_270).
- The south and north gables are plain cobble triangles above their windows (iso_000, iso_180).
- The pews are uneven: three seats west of the aisle and two east, with an empty strip at build x 13 (plan level 1, cut_y13).
- The tower's middle stage is a bare shaft nine courses high with one lantern (sec_z12_s, plan level 2).
- The chancel has no step up from the nave, and the altar candles are its only light (plan level 1).
- The tower stands mid west wall, which makes the west elevation near-symmetric and away from the entrance (iso_270, top).
- The ground steps between apron heights at the corners (iso_090, iso_315).
- Stray single proud blocks on the tower shaft: belfry sills and window sills read as stubs (iso_270, iso_000).
- The dark oak bands in the nave skin are regular full courses, so the slope reads as striped (top, iso_090).

## What the vocabulary lacked
- A dormer on a pitch-2 slope. The style asks for pitch 2 on a chapel, so nothing could break the long east slope except a chimney, and a chimney reads wrong on a chapel.
- A spire primitive: a hip roof at pitch 2 or 3 steps in two- or three-course rings, which read as a mushroom or a plank box. I used pitch 1 with a hand fill (`rest_spire`) to keep it from floating.
- A filled steep hip: at pitch above 1, `hip_roof` leaves its upper rings floating, and I filled under the skin by hand with `box`.
- Ladders count as off-palette in lint, although they are the only climber and lint's reachability check needs one.
- A gable-to-roof junction: a lower roof against a taller gable writes its back overhang into the gable, so I re-filled the gable by hand.
- A bell rope, an altar cloth or a cross. The cross is built from fence posts placed by hand.
- An apron over an L or T footprint: three overlapping aprons leave stepped ground and gaps at the corners.
