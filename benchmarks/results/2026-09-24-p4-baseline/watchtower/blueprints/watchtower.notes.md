# watchtower

## Prompt
a watchtower with an interior spiral stair

## Palette
- Wall: `parts.wall` whole. Primary is the mottled body (cobblestone 10, mossy_cobblestone 3, andesite 3, stone 2, stone_bricks 2). Secondary (mossy_cobblestone 3, cobbled_deepslate 2, tuff 1) is weathered in clumps onto the low courses. Trim (stone_bricks 4, mossy_stone_bricks 2) goes on the quoins, the pilaster bands and the newel. Accent cracked_stone_bricks is weathered sparsely.
- Plinth: `parts.plinth` (cobbled_deepslate 3, mossy_cobblestone 2, tuff 1; drip cobbled_deepslate_slab).
- Roof: `parts.roof`, the timber default (spruce_stairs 5, dark_oak_stairs 2; secondary spruce_planks 3, dark_oak_planks 1; ridge dark_oak_slab; moss_block accent at the eaves).
- Roof trim: `parts.trim` (dark_oak_stairs barge, dark_oak_slab fascia and cap, dark_oak_fence rails).
- Frame: `parts.frame` (dark_oak_log posts and jambs, andesite_slab sills, stripped_dark_oak_log plate and corbel course, dark_oak_trapdoor accent).
- Floors: `parts.floor`. Primary flags at grade, secondary spruce boards (spruce_planks 6, dark_oak_planks 1) for the upper decks.
- Spiral stair: stone_brick_stairs treads, stone_bricks stringer and landings (the stone_bricks come from the wall trim table). No style table has a stair part, so this is the one hand choice.
- Ground: `parts.ground`.

Roof and wall are different families: true, because the roof is spruce and dark oak stairs over walls that are entirely stone.
Frame darker than the wall, two timbers at most: true, because the frame is dark oak against grey stone, and the only other timber is spruce (boards and roof).

## Plan
- Footprint: a 9x9 stone shaft (odd span, centred door and stair core). A 3x3 stone newel sits in the middle, with a 2-wide stair ring around it.
- Storeys: ground room with a flag floor at y0; bunk room with a board floor at y12; lookout deck at y18, jettied one cell out on every side (11x11) over a dark oak corbel course. The lookout is an open timber gallery: posts at the corners and mid-sides, a rail, and a plate at y22.
- Stair: one continuous clockwise spiral. Six straight flights of 3 treads (N, E, S, W, N, E) with a stone landing at each 2x2 corner, rising 3 per quarter turn. It runs from the ground to y12 (a full turn) and on to y18 (half a turn). The last flight into each deck is a stairwell with a rail.
- Roof: a steep hip (pitch 2) in the timber roof table over the jettied lookout, with overhang 1 and dark oak trim. The peak sits high over the tower.
- Asymmetry: a lean-to woodstore on the east foot of the tower.
- Door: south, centred, framed, with a threshold. The path runs south.
- Rooms: ground room (entry and a fletching/barrel counter under the stair); bunk room (bed, counter, lantern); lookout (signal bell, lanterns on the rail).
- Depth: battered plinth, quoins, pilaster bands at positions 1 and 7 of every face rising into the corbel course, and framed arrow slits following the stair.
- Focal element: the jettied timber lookout under its steep spire roof.

## Builds
| # | Run | Lint findings | Raw share | massing | depth | palette | roof | openings | interior | fidelity | builder | What changed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | runs/20260924-160316-watchtower | 264 (floating 241 roof cells, 3 unlit, 1 sealed, 19 flat) | 0.0% | 3 | 3 | 3 | 3 | 4 | 2 | 4 | 3 | first build |
| 2 | runs/20260924-160659-watchtower | 133 (floating 121 roof cells, 12 flat) | 0.0% | - | - | - | - | - | - | - | - | top three interior findings (one-wide west flight so the bunk room is reached, lanterns in every room and the lookout), corbels as brackets, buttress feet, pitch 1 roof; not critiqued, lint follow-up went straight to build 3 |
| 3 | runs/20260924-160745-watchtower | 9 (1 floating apex, 8 flat eave courses) | 0.0% | 3 | 4 | 3 | 4 | 4 | 3 | 2 | 3 | stepped plank boarding under the hip so its courses bear |
| 4 | runs/20260924-161004-watchtower | 8 (flat eave courses) | 0.0% | 4 | 4 | 4 | 3 | 3 | 3 | 4 | 3 | spruce treads and landings so the spiral reads, cobble newel, lean-to raised to a walled woodstore, upper moss cleaned off the dressed stone, apex seated |
| 5 | runs/20260924-161335-watchtower | 8 (flat plate and eave courses) | 0.0% | 4 | 4 | 3 | 3 | 4 | 3 | 4 | 3 | spruce-only skin with a dark oak eave course, no roof moss, four gablets, mid-height north slit |
| 6 | runs/20260924-161624-watchtower | 8 (flat eave courses) | 0.0% | 4 | 4 | 4 | 4 | 4 | 3 | 4 | 4 | pilaster bands in the cobble mix, moss stripped above the first storey, gablets pulled up the slope inside the eave with dark oak faces |
| 7 | runs/20260924-161924-watchtower | 8 (flat eave courses) | 0.0% | 4 | 4 | 4 | 3 | 3 | 3 | 4 | 3 | a lantern on every landing to mark the turns, the 2-high pocket under the upper landing filled as a barrel cupboard |
| 8 | runs/20260924-162423-watchtower | 8 (flat eave courses) | 0.0% | 4 | 4 | 4 | 3 | 4 | 3 | 4 | 4 | one south gablet instead of four, top north slit dropped a course (final build) |

## Delivered
runs/20260924-161624-watchtower (build 6). Builds 4 to 8 tie on lint: 8 findings each, all flat roof courses, and nothing else. On the sum of the critic's scores build 6 is highest at 31, against 30 for build 8 and 28 for builds 4, 5 and 7. Re-read after the final build: the histogram shows a cobble body (cobblestone 301 ahead of stone_bricks 189). The roof is spruce and dark oak over all-stone walls, the frame is dark oak, and the only timbers are dark oak and spruce, so both palette checks still hold.

## Known issues
- Lint flat_walls, 8 roof faces: the hip's eave course (13 long) and the next skin course (11 long) on every side have nothing standing proud. Seen in iso_090 and iso_180 as one dark fascia band.
- The four gablets' ridges meet as a dark oak X on the crown, and their cheeks leave small sky holes near the top. Seen in the four diagonals, top and sec_x08_e.
- The spiral is hard to read from a picture. The flights are only 3 treads between 2x2 corner landings, so the cutaways show short spruce runs and landings rather than a continuous helix. Seen in cut_y05, cut_y08, cut_y11 and sec_x05_e.
- Storey heights don't follow the stair: the ground storey is 12 courses of shaft (floor y0 to y12, build y1 to y13) and the upper flights break at the bunk-room floor. Seen in sec_x05_e.
- Level 2 keeps a 2-high pocket, 10 cells under the upper north flight, which lint derives as its own room. Seen in the query stats.
- The lean-to woodstore shelters only two log beams, and the door has nothing beside it. Seen in iso_090 and iso_000.
- No roof moss and a plain turf apron with a straight path. Seen in top.

## What the vocabulary lacked
- A spiral or winder stair. stair_run and stairwell build straight flights only, so the spiral was faked as six 3-tread flights with 2x2 landings round a 3x3 newel. A winding primitive (a newel, a radius, a rise per quarter-turn) would make the prompt's main feature legible.
- A stair part in the style. No table lists stair treads, so the treads were a hand choice (spruce stairs and planks, which do come from the roof table).
- Rafter tails, or eave brackets, to break a hip eave. The flat-walls rule flags every hip eave, and neither roof_trim nor hip_roof offers a way to stand anything proud along it.
- A small hip dormer or gablet that sits inside a pyramid's slope. dormer() is gable-only and its ridge runs back into the hip's apex.
- A corbel-course technique for a jetty. The brackets were placed one at a time with place().

## What the vocabulary lacked
