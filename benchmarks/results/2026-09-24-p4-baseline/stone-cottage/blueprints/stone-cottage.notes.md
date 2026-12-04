# stone-cottage

## Prompt
a stone cottage with a mossy roof

## Palette
- Wall primary: `parts.wall.primary` (cobblestone 10, mossy_cobblestone 3, andesite 3, stone 2, stone_bricks 2).
- Wall secondary (damp foot, weather on lowest two courses): `parts.wall.secondary` (mossy_cobblestone 3, cobbled_deepslate 2, tuff 1).
- Wall trim (quoins): `parts.wall.trim` (stone_bricks 4, mossy_stone_bricks 2).
- Wall accent (sparse cracks): cracked_stone_bricks.
- Roof: `parts.roof` (spruce_stairs 5, dark_oak_stairs 2; solid behind stairs spruce_planks 3, dark_oak_planks 1; ridge dark_oak_slab; moss accent moss_block, weathered heavily in clumps at the eaves and in a few bays). The timber roof, not the stone alternate: the prompt asks for a mossy roof, not a stone one, and a timber roof mossed heavily keeps the roof a separate plane from the stone walls.
- Roof trim: `parts.trim` (barge dark_oak_stairs, fascia dark_oak_slab, ridge cap dark_oak_slab, accent dark_oak_fence).
- Plinth: `parts.plinth` (cobbled_deepslate 3, mossy_cobblestone 2, tuff 1; drip cobbled_deepslate_slab).
- Floor: `parts.floor` (ground flags cobblestone 4, andesite 3, stone 3, mossy_cobblestone 1; loft boards spruce_planks 6, dark_oak_planks 1; joist/border stripped_dark_oak_log).
- Frame: `parts.frame` (dark_oak_log jambs and lintels, andesite_slab sills, stripped_dark_oak_log floor-line beam, dark_oak_trapdoor shutters).
- Ground: `parts.ground` (grass_block turf, dirt subsoil, path dirt_path 3 / gravel 1 / coarse_dirt 1, damp podzol 2 / rooted_dirt 1 / moss_block 1).
- Door spruce_door, glazing glass_pane, lanterns.

Roof and wall are different families: true, because the roof skin is spruce and dark oak stairs over walls of cobblestone, andesite and stone; the moss on it is green and sits on timber, not grey stone.
Frame darker than the wall, two timbers at most: true, because the frame is dark oak log against grey stone, and the only timbers are dark oak (frame, trim) and spruce (roof, boards, door).
Never list checked: no glass block, birch, sandstone, smooth_stone, quartz, copper or soul lanterns anywhere on the list.

## Plan
- Footprint 11 x 7 (x 0..10 east-west, z 0..6), odd spans, ridge running east-west over the 7 span.
- Storeys: ground floor deck at y0, walls y1..6; loft deck at y5 (5 courses floor to floor), wall runs one course past it as a knee wall.
- Roof: `parts.roof` gable, pitch 2 (the steep medieval roof, span 7 is within the 9 limit), overhang 1, ridge E-W at y15, gable ends in the wall mix; roof_trim barge boards, fascia and ridge cap; heavy moss clumps along both eaves and in a few bays.
- Asymmetry: chimney stack on the east gable (straddling the wall, firebox into the room) and a timber lean-to woodshed on the west gable.
- Door on the south face, centred at x5, framed, with a threshold and path leaving south.
- Rooms: ground floor is the one living room, hearth on the east wall, table on the west, counter along the north wall east of the stair; a straight flight along the north wall (x1..5, climbing east) to the loft; loft is the bedroom with a bed and a chest, lit by a west-gable window and a lantern.
- Focal element: the mossy steep roof with its dark eave line, with the chimney as the second read.
- As built (changed in build 2 on the critic's findings): pitch 1 instead of 2, eave y7, ridge y11; the stack moved to the north long wall (x 7..9) with the fire opening south into the room; a gabled stone porch added on the south, door at its outer face; the lean-to kept as an open woodshed on the west gable; loft windows in both gables, ground windows south (2), north (1), east (1).

## Builds
| # | Run | Lint findings | Raw share | massing | depth | palette | roof | openings | interior | fidelity | builder | What changed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | runs/20260924-125640-stone-cottage | 7 (flat_walls) | 0.0% | 4 | 3 | 4 | 3 | 2 | 4 | 4 | 3 | First build: 11x7, pitch 2, stack on east gable, west lean-to. |
| 2 | runs/20260924-130411-stone-cottage | 0 | 0.0% | 3 | 4 | 4 | 2 | 3 | 3 | 4 | 3 | Pitch 1; north wall stack; south porch; north and east windows; east relief; lintel beams. |
| 3 | runs/20260924-130718-stone-cottage | 0 | 0.0% | 3 | 4 | 4 | 4 | 3 | 3 | 4 | 3 | Moss moved to eave courses; stack in clean wall stones. |
| 4 | runs/20260924-131154-stone-cottage | 0 | 0.0% | 4 | 4 | 4 | 3 | 4 | 4 | 4 | 3 | Stack shortened, corbel ring removed; log pile in lean-to; plinth bays; lintel beam material. |
| 5 | runs/20260924-131612-stone-cottage | 0 | 0.0% | 4 | 4 | 4 | 3 | 4 | 3 | 5 | 4 | Plinth laid before openings; roof field all spruce with a dark band under the ridge; heavier eave moss. |
| 6 | runs/20260924-131958-stone-cottage | 0 | 0.0% | 4 | 4 | 4 | 4 | 3 | 4 | 5 | 4 | Dark ridge band removed; moss to eaves and porch valleys; loft table, lamp and store. |
| 7 | runs/20260924-132429-stone-cottage | 0 | 0.0% | 4 | 4 | 3 | 4 | 3 | 4 | 5 | 4 | Lintel beams removed; lamp post at the door; woodshed opened to a low log stack on packed mud. |
| 8 | runs/20260924-132839-stone-cottage | 0 | 0.0% | 4 | 4 | 4 | 3 | 4 | 4 | 4 | 3 | Mossy stone cleaned above course 2; eave moss less dense; east piers one proud. Final build. |

## Delivered
runs/20260924-131958-stone-cottage (build 6). Builds 2 to 8 are all lint-clean, so the rule falls to the critic's sum: build 6 scores 32, the highest (builds 5 and 7 score 31, build 8 scores 30).
Palette checks re-read against its histogram: the roof is 88 spruce_stairs and 10 dark_oak_stairs over walls of cobblestone 130, stone_bricks 79, andesite 64 and stone 62, so roof and wall are different families. The frame is dark_oak_log (73) against grey stone, and the only timbers are dark oak and spruce. No block from `never` is in the histogram.

## Known issues
- South windows are one pane tall behind a proud dark lintel beam (iso_000); build 7 removed the beam.
- Nothing lights the front door (iso_000); build 7 added a lamp post.
- The west woodshed is filled solid with spruce logs and reads as a closed wall (iso_225, iso_315).
- The dark plinth shows only at the south corners; the andesite sills interrupt it (iso_000).
- Plain stone and andesite run heavier than the wall table's weights (query stats); the stack and east piers are clean stone brick.
- The porch cross-gable is lopsided: its east slope is mostly moss (iso_045, top).
- The north slope's moss is a thin band at the eave (iso_180, top).
- The loft repeats the ground floor's table and has its lantern at the far end from the bed (cut_y10).
- The stack stands well above the ridge and reads as tall for a cottage (iso_000, iso_135).
- Loft windows are in the gables only; there is no dormer on the long slopes (iso_000, iso_180).

## What the vocabulary lacked
- A dormer on a pitch 2 roof with a knee-walled loft: the face has to start a course over the skin, which on this span put the window above head height, so the pitch dropped to 1 and the loft got gable windows instead.
- A chimney without the corbelled drip ring, or a ring one course wide: the ring was carved back out with `box(..., "air")` after `chimney`.
- A way to weather or replace by course band within one call ("ageing below course N, clean above"): done as a `replace` of the mossy variants over the upper region.
- Moss that follows the pitch: `weather(reshape=True)` turns stairs into full moss blocks, which step out of the slope; moss carpet on the stair tops would read as grown rather than stacked.
- A woodpile or log-stack technique for an outshot: laid with `box` in spruce_log.
- A porch or door canopy technique (an open timber hood on posts): built as a small stone gable with `walls` and `gable_roof`.
