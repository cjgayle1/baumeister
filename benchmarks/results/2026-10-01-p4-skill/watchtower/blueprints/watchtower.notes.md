# watchtower

## Prompt
a watchtower with an interior spiral stair

## Palette
- wall: `parts.wall` — primary {cobblestone 10, mossy_cobblestone 3, andesite 3, stone 2, stone_bricks 2}; secondary {mossy_cobblestone 3, cobbled_deepslate 2, tuff 1} weathered on the lowest two courses; trim {stone_bricks 4, mossy_stone_bricks 2} for quoins and buttress bands; accent cracked_stone_bricks, sparse.
- roof: `parts.roof` — primary {spruce_stairs 5, dark_oak_stairs 2}; secondary {spruce_planks 3, dark_oak_planks 1} behind each stair at pitch 2; trim dark_oak_slab; accent moss_block in clumps at the eaves. Lean-to roof: the same primary, with dark_oak_slab (the roof trim) as its slab course.
- roof trim: `parts.trim` — dark_oak_stairs barge, dark_oak_slab fascia and cap, dark_oak_fence rails.
- plinth: `parts.plinth` — {cobbled_deepslate 3, mossy_cobblestone 2, tuff 1}, cobbled_deepslate_slab drip.
- floor: `parts.floor` — ground flags {cobblestone 4, andesite 3, stone 3, mossy_cobblestone 1}; upper decks {spruce_planks 6, dark_oak_planks 1}; stripped_dark_oak_log edge beam on the jetty.
- frame: `parts.frame` — dark_oak_log posts, jambs, lintels and newel; andesite_slab sills; dark_oak_trapdoor shutters.
- lookout infill: white_terracotta plaster at first (allowed by prose.never only as infill in a timber upper storey). It rendered pink, and build 3 dropped it: the lookout is now open bays in a dark oak frame.
- stair: spruce_stairs treads, spruce_planks stringers (floor secondary family).
- ground: `parts.ground` — grass_block turf, dirt subsoil, {dirt_path 3, gravel 1, coarse_dirt 1} path, {podzol 2, rooted_dirt 1, moss_block 1} damp band.

Roof and wall are different families: true, because the roof is spruce and dark oak stairs on stone walls, the timber default from `parts.roof`, so the stone alternate's exception isn't needed.
Frame darker than the wall, two timbers at most: true, because the frame is dark_oak_log against grey cobblestone, and the only timbers are dark oak (frame, trim) and spruce (boards, treads, roof).
Nothing on the list is in `never` (glass_pane, not glass; andesite_slab sills, not smooth stone).
Re-checked against build 8's histogram: the roof is spruce_stairs 129 + dark_oak_stairs 80 over stone walls, with no white_terracotta left. The timbers are dark oak (log 270, stairs, slab, fence) and spruce (planks, stairs, door, log). Both checks still hold.

## Plan
- Footprint: a 9 x 9 stone shaft (x 0..8, z 0..8). It stands under an 11 x 11 timber lookout jettied out one cell on every side.
- Storeys at 5 courses: ground deck y0 (guard room), plank deck y5 (bunk room), deck y10 (store and map room), jetty deck y15 (lookout, walls y16..19).
- Roof: `parts.roof` hip at pitch 2 (the style's tower pitch) with overhang 1 over the lookout, roof_trim, a fence-and-lantern finial at the peak.
- Asymmetry: a lean-to log store against the west face between two buttresses.
- Door: south, centred at x4.
- Stair: a square spiral of spruce stairs round a dark oak newel. It climbs one course per cell in 2-tread flights, 8 treads a turn, from y1 to the lookout deck at y15. In build 1 the well was 3 x 3 against the north wall. From build 3 it sits in the shaft centre (x3..5, z3..5, newel at (4,4)). From build 6 every floor opens the whole ring, railed except the step-off: y5 south at (4,6), y10 east at (6,3), y15 west at (2,4).
- Depth: battered plinth, quoins, stepped buttress bands (proud 2 low, 1 high) that carry the jetty, framed slit windows, and corbels under the jetty.
- Focal element: the jettied dark oak lookout, open on every side behind rails and shutters, under a hip roof with dark hips and a lantern finial. The roof was pitch 2 in build 1 and pitch 1 from build 2 on.

## Builds
| # | Run | Lint findings | Raw share | massing | depth | palette | roof | openings | interior | fidelity | builder | What changed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | runs/20261001-194759-watchtower | 251 (243 floating roof cells, 8 flat faces) | 0.0% | 3 | 4 | 3 | 3 | 4 | 4 | 3 | 3 | First build: pitch-2 hip on a jettied lookout, spiral in a north-wall well |
| 2 | runs/20261001-195211-watchtower | 0 | 0.0% | 4 | 4 | 4 | 4 | 3 | 3 | 3 | 3 | Hip at pitch 1 on a solid core (fixes floating); lean-to widened to a real woodshed; moss cleared from the upper shaft; lookout openings 3 tall, no fascia |
| 3 | runs/20261001-195523-watchtower | 4 (flat roof faces: joined lookout sills) | 0.0% | – | – | – | – | – | – | – | – | Spiral and newel moved to the shaft centre; two-light windows; lookout open in three bays a side with no plaster; buttresses at pitch 6 (not critiqued, fixed for lint straight away) |
| 4 | runs/20261001-195536-watchtower | 0 | 0.0% | 4 | 4 | 4 | 3 | 4 | 4 | 3 | 3 | Sill only on the middle lookout bay |
| 5 | runs/20261001-195825-watchtower | 0 | 0.0% | 4 | 4 | 4 | 4 | 4 | 3 | 3 | 4 | Roof laid on purpose: spruce field, dark oak eave and hips; lookout sills in dark oak slab |
| 6 | runs/20261001-200143-watchtower | 4 (2 unlit, 2 sealed rooms: furniture closing pockets) | 0.0% | – | – | – | – | – | – | – | – | Whole ring round the newel opened in every floor, railed except the exit; watch room refurnished (not critiqued, fixed for lint straight away) |
| 7 | runs/20261001-200228-watchtower | 0 | 0.0% | 4 | 4 | 4 | 3 | 4 | 4 | 4 | 4 | Furniture moved to the corners so no pocket is sealed |
| 8 | runs/20261001-200518-watchtower | 0 | 0.0% | 3 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | Lean-to roof in spruce stairs; roof moss moved off the corners onto the field above the eave; dark oak drip slabs under the eave |

## Delivered
runs/20261001-200518-watchtower (build 8). Five builds are lint-clean. Builds 7 and 8 tie on the highest critic sum (31), and the rule's last tie-break picks the later one.

## Known issues
- massing: every face carries the same pilaster-and-bay design. The west woodshed is the only asymmetry and almost disappears in iso_045 and iso_135. A corner bartizan or a stone-based outshot would fix it.
- depth: the jetty underside is one dark band with corbels only at the piers (iso_090, iso_180).
- palette: stone_bricks (212) outnumber cobblestone (105) because the buttress bands are drawn from the wall's trim role (iso_090, iso_000).
- roof: the 45-degree pyramid reads as a cap, not a spire. A couple of moss tiles sit a few courses up the south slope (iso_000).
- openings: the south door has no lantern or bench beside it (iso_000).
- interior: the fence ring round the well hides the turn of the stair in cut_y11 and cut_y16. Level 2 has only the bed and barrels.
- palette: spruce_log in the woodshed stack is a log of the spruce timber, not a third species, but the critic counted it as a third timber (cut_y06).

## What the vocabulary lacked
- A spiral or winder stair. `stair_run` and `stairwell` are straight flights only, so the spiral is a chain of 2-tread `stair_run` flights round a `pillar` newel. Well cutting is done with `box` air and rails by `place`. A `spiral_stair(region, newel=, turn=)` that cuts and rails each floor's ring would replace about 30 lines.
- A pitch-2 hip whose courses bear on each other. `hip_roof(pitch=2)` steps its rings so they touch only at the edges, and lint reads the whole roof as floating. I dropped to pitch 1 and filled a solid core with `box` under the skin.
- A drip or eave-bracket course on a hip with no fascia. I placed it by hand with `place` and `get_block`.
- Weathering that keeps a full block off a stair slope. `weather(reshape=True)` turns roof stairs into proud moss cubes, which the critic reads as pasted tiles. A "mossy stair" substitution (stairs that stay stairs) would read better.
- A square spiral in a 9-wide shaft. Treads at 8 a turn and storeys at 5 courses don't line up, so each floor's exit lands on a different side.
