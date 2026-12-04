# timber-house

## Prompt
a two-story timber-framed house with an attic

## Palette
- Ground-floor walls: `parts.wall` primary (cobblestone 10, mossy_cobblestone 3, andesite 3, stone 2, stone_bricks 2); secondary (mossy_cobblestone 3, cobbled_deepslate 2, tuff 1) weathered onto the lowest two courses; trim (stone_bricks 4, mossy_stone_bricks 2) as quoins.
- Plinth: `parts.plinth` (cobbled_deepslate 3, mossy_cobblestone 2, tuff 1), drip cobbled_deepslate_slab.
- Frame: `parts.frame` primary dark_oak_log (posts, jambs, lintels, corbels), secondary andesite_slab (sills), trim stripped_dark_oak_log (jetty bressummer, girding beam at the attic floor), accent dark_oak_trapdoor (shutters).
- Upper-storey and gable infill: white_terracotta 3, calcite 1. This is the one hand-made set outside a part table. `prose.never` allows it explicitly ("only as plaster infill in a timber upper storey or gable"), and a timber-framed house needs it.
- Roof: `parts.roof` (spruce_stairs 5, dark_oak_stairs 2; secondary spruce_planks 3, dark_oak_planks 1; ridge dark_oak_slab; moss_block at the eaves).
- Roof trim: `parts.trim` (dark_oak_stairs barge, dark_oak_slab fascia and cap).
- Floors: `parts.floor` primary stone flags at grade, secondary spruce_planks 6 / dark_oak_planks 1 upstairs, accent packed_mud in the lean-to.
- Ground: `parts.ground` (grass_block, dirt, path dirt_path 3 / gravel 1 / coarse_dirt 1, damp accent podzol/rooted_dirt/moss).
- Openings: spruce_door, glass_pane. Stairs spruce_stairs, rail dark_oak_fence.

Roof and wall are different families: true, because the roof is spruce and dark oak stairs, while the walls are grey stone below and white plaster with dark oak above. No roof block appears in either wall.
Frame darker than the wall, two timbers at most: true, because dark oak logs stand against grey stone and white plaster, and the only timbers are dark oak (frame, trim) and spruce (roof, boards, door, stairs).

No block on the list is in `never`.

## Plan
- Footprint 13 x 9 (x 0..12, z 0..8), ridge east-west; stretched to 15 x 9 (x 0..14) in build 8 so the long side is about 1.7 times the short. Upper storey jettied one cell out north and south (z -1..9).
- Storeys at 5 courses: stone hall deck y0 with walls y1..4; upper deck y5 (stripped dark oak rim = jetty bressummer); timber-framed upper walls y6..11; attic deck y10 with a 1-course knee wall at y11.
- Roof: `parts.roof`, pitch 1, overhang 1, gable ends in the plaster infill, ridge at y18. One dormer on each slope over the centre bay lights the attic.
- Asymmetry: stone chimney stack on the east gable (the hall hearth fires into it), plus an open woodshed lean-to on the west.
- Door centred on the south face (x6, x7 after the stretch), sheltered by the jetty, with the path running south.
- Rooms: ground floor is the hall (hearth east, table centre, counter on the west wall), with the stair along the north wall climbing east. Upper floor has two chambers split by a plank partition (x7, x8 after the stretch) with a doorway, and the attic stair runs north along the partition in the west chamber. The attic is a sleeping loft and store.
- Focal element: the jettied, dark-framed upper storey over the stone ground floor, with the chimney stack on the east gable.

## Builds
| # | Run | Lint findings | Raw share | massing | depth | palette | roof | openings | interior | fidelity | builder | What changed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | runs/20260924-133700-timber-house | 9 (flat walls) | 0.0% | 4 | 3 | 3 | 4 | 3 | 3 | 4 | 3 | First build. |
| 2 | runs/20260924-134259-timber-house | 2 (flat walls, eave course) | 0.0% | 4 | 4 | 4 | 3 | 4 | 4 | 5 | 4 | Fixes for gable framing, plinth and calcite freckling: proud posts and gable studs, collar beam, ground windows lifted and plinth laid after them, infill all calcite; eave-line dormers, fascia off, shorter lean-to, partition doorway moved clear of the stairwell. |
| 3 | runs/20260924-134825-timber-house | 2 (flat walls, eave course) | 0.0% | - | - | - | - | - | - | - | - | Dormer overhang 0; moss at the eave as mossy_cobblestone_stairs. Rebuilt at once for the lint finding, not critiqued. |
| 4 | runs/20260924-134915-timber-house | 0 | 0.0% | 3 | 4 | 4 | 4 | 3 | 3 | 5 | 3 | Dormers jettied over a cut-back eave on a post, which breaks the eave run. |
| 5 | runs/20260924-135456-timber-house | 3 (unreachable, unlit, sealed: pocket over the woodpile) | 0.0% | - | - | - | - | - | - | - | - | Stepped chimney breast with a dark slab drip, walled lean-to with cordwood, north dormer off centre. Rebuilt at once for the lint findings, not critiqued. |
| 6 | runs/20260924-135512-timber-house | 0 | 0.0% | 4 | 4 | 4 | 4 | 3 | 3 | 5 | 4 | Cordwood raised to fill the pocket under the shed roof. |
| 7 | runs/20260924-140036-timber-house | 0 | 0.0% | 3 | 4 | 4 | 3 | 4 | 4 | 4 | 3 | Barrels off the north wall for a stone buttress; proud lintel and two hanging lanterns at the door; north dormer over the east window on a short post. |
| 8 | runs/20260924-140516-timber-house | 0 | 0.0% | 4 | 4 | 4 | 3 | 4 | 4 | 4 | 4 | Footprint stretched to 15 x 9; both dormers centred and boarded in spruce and dark oak planks; stone kerb between the woodshed posts; table moved by the hearth. |

## Delivered
runs/20260924-140516-timber-house (build 8), `final.schem`. Builds 4, 6, 7 and 8 are lint-clean with no findings. Builds 6 and 8 tie on the highest critic sum (31), and the rule's last tiebreak takes the later build. After the final build, all renders of build 8 were read again, and both palette checks were re-read against its histogram. Roof: spruce_stairs 155, dark_oak_stairs 65, dark_oak_slab. Walls: cobblestone, andesite, stone and stone_bricks, plus calcite 189. Frame: dark_oak_log 153 and stripped_dark_oak_log 104, dark against both. The only timbers are dark oak and spruce. Nothing on the `never` list appears.

## Known issues
- Roof: the dark oak stairs are drawn per cell from the weighted table, so they read as freckles and not as courses (top, iso_180).
- Roof: 8 mossy_cobblestone_stairs at the eave read as stone lumps on a timber roof (top, iso_045, iso_135). Stone moss on the eave is the one place a wall-family block sits on the roof.
- Roof: the two dormers match and sit at the same x on both slopes (top, iso_315).
- Massing: the west lean-to is low and reads as a bench against the plinth (iso_225, iso_315).
- Depth: the upper frame is flush with the calcite infill, so it reads as printed on (iso_180).
- Palette: single cells of the damp ground accent dot the lawn away from the wall foot (top).
- Openings: no window on the east face on any level (iso_090). The north ground windows show one pane under the jetty (iso_180).
- Interior: the attic lanterns stand on the floor beside the stair rail. The hall has bare floor between the counter and the table (cut_y06).
- Fidelity: the frame starts at the jetty, and the ground storey is all stone (iso_090, iso_180).
- Process: builds 3 and 5 were rebuilt at once for their lint findings without a critic pass.

## What the vocabulary lacked
- A way to lay a weighted roof in courses or bays rather than per cell. I wanted dark oak as an eave band and every fourth course and could not get it; the skin stayed freckled.
- A moss accent for a timber roof that keeps the stair shape. `moss_block` needs `reshape` and sits as lumps, and `moss_carpet` cannot replace a stair. I used mossy_cobblestone_stairs, which reads as stone.
- A half-timbering technique: a stud, rail and brace grid with the infill set back. I placed posts, beams and proud pillars by hand, and the frame stays flush.
- Diagonal braces, which have no primitive. None were built.
- A jetty technique: an overhanging floor with a bressummer and corbels. I built it from floor, walls(one course) and single-cell beams.
- A lint-aware eave break. The flat-walls check flags every eave course over 8 long, and I broke it by jettying each dormer over a cut-back eave on a post.
- A chimney cap option narrower than the full drip ring. I used a slab trim to thin it.
