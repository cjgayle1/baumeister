# timber-house

## Prompt
a two-story timber-framed house with an attic

## Palette
- Wall (ground storey, stone base): `parts.wall` — primary cobblestone 10 / mossy_cobblestone 3 / andesite 3 / stone 2 / stone_bricks 2; secondary (weather low courses) mossy_cobblestone 3 / cobbled_deepslate 2 / tuff 1; trim (quoins) stone_bricks 4 / mossy_stone_bricks 2; accent cracked_stone_bricks.
- Upper storey and gable infill (timber-framed panels): calcite 1 — the plaster infill `prose.never` allows only in a timber upper storey or gable, never on the stone.
- Frame: `parts.frame` — dark_oak_log posts, jambs, lintels, corner posts; stripped_dark_oak_log floor-line beams; andesite_slab sills; dark_oak_trapdoor shutters.
- Roof: `parts.roof` — spruce_stairs 5 / dark_oak_stairs 2 skin, spruce_planks 3 / dark_oak_planks 1 behind, dark_oak_slab ridge, moss_block in clumps at the eaves.
- Roof trim: `parts.trim` — dark_oak_stairs barge boards, dark_oak_slab fascia and ridge cap, dark_oak_fence accent.
- Plinth: `parts.plinth` primary — cobbled_deepslate 3 / mossy_cobblestone 2 / tuff 1 (no drip, so no slab sits in front of the low glazing).
- Floors: `parts.floor` — ground flags (cobblestone 4 / andesite 3 / stone 3 / mossy 1), upper boards spruce_planks 6 / dark_oak_planks 1, packed_mud in the lean-to.
- Ground: `parts.ground` — grass_block, dirt subsoil, dirt_path 3 / gravel 1 / coarse_dirt 1 path, podzol/rooted_dirt/moss damp band.
- Door spruce_door, glazing glass_pane.

Roof and wall are different families: true, because the roof is spruce/dark-oak timber stairs and slabs while the walls are grey stone below and white calcite plaster above; no wall block appears in the roof table.
Frame darker than the wall, two timbers at most: true, because the frame is dark oak log against light grey stone and white plaster, and the only timbers are dark oak (frame, trim) and spruce (boards, roof, door).
Every block above is checked against `never`: no quartz, concrete, copper, birch, sandstone, glass block or smooth stone; calcite is used only as timber-frame infill.

## Plan
- Footprint: ground storey 13 (x, E–W) × 9 (z) stone; upper storey jettied one cell out on north and south, 13 × 11, so the roof span is odd (11) and ridge centres. (Build 6 lengthened it to 17 × 9 / 17 × 11, four framed bays, after the critic read the 13-long body as nearly square.)
- Storeys at 5 courses: ground deck y0, rooms y1–4; upper deck y5 (jetty), rooms y6–9; attic deck y10 with a two-course knee wall (walls y6–11), eave y12, ridge y18.
- Roof: `parts.roof` timber gable, pitch 1, overhang 1, ridge east–west, gable ends in calcite infill with dark oak posts; roof_trim in dark oak; moss clumps at the eaves.
- Asymmetry: stone chimney stack on the east gable (fireplace on the ground floor), open lean-to woodshed on the west gable, one dormer on the south slope off-centre.
- Door: south, centred at x6, framed with a threshold step and a path leading south.
- Rooms: ground = hall/kitchen (hearth east, table, counter), stair along the north wall rising east; upper = two chambers split by a partition at x7 with a doorway, stair to the attic along the north wall of the west chamber; attic = loft bedroom/store lit by the west gable window and the dormers.
- Focal element: the jettied, dark-framed white upper storey over the stone base, with the chimney stack beside it.

## Builds
| # | Run | Lint findings | Raw share | massing | depth | palette | roof | openings | interior | fidelity | builder | What changed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | runs/20261001-172241-timber-house | 12 (1 sealed room, 11 flat faces) | 0.0% | 4 | 4 | 3 | 3 | 4 | 3 | 4 | 3 | First build. |
| 2 | runs/20261001-172726-timber-house | 4 (flat roof faces) | 0.0% | 4 | 4 | 4 | 3 | 4 | 4 | 5 | 4 | Plaster flush around the upper windows (frame read dark-on-dark); roof skin held to spruce with a dark-oak eave course; moss confined to the eave; a doorway in the partition; north ground windows; a second dormer. |
| 3 | runs/20261001-173150-timber-house | 0 | 0.0% | 3 | 4 | 4 | 3 | 4 | 4 | 4 | 3 | Four plaster dormers to break the slopes; rafter ends at the eave; chimney batter 1 and a slab drip; north-eave moss. |
| 4 | runs/20261001-173614-timber-house | 0 | 0.0% | 4 | 4 | 4 | 3 | 4 | 4 | 5 | 4 | One dormer per slope set off-centre; the west lean-to became a walled outshot with a spruce pent roof and a door through from the hall. |
| 5 | runs/20261001-174010-timber-house | 0 | 0.0% | 3 | 4 | 4 | 4 | 3 | 4 | 5 | 4 | Fascia of dark trapdoors on the eave between the posts; wider dormers; moss in clumps on the north eave and one bay. |
| 6 | runs/20261001-174433-timber-house | 3 (flat walls: turf raised a course by mistake) | 0.0% | 4 | 3 | 4 | 4 | 3 | 4 | 4 | 3 | Lengthened to four bays (17 long); plaster dormers with one framed light each. Regression: apron handed the wall region, so the turf rose to the plinth course. |
| 7 | runs/20261001-174748-timber-house | 0 | 0.0% | 4 | 4 | 4 | 4 | 3 | 4 | 5 | 4 | Apron back at grade; a mid-rail through every upper panel at the window heads; a lantern hung beside the front door. |
| 8 | runs/20261001-175049-timber-house | 0 | 0.0% | 4 | 4 | 4 | 4 | 4 | 3 | 5 | 4 | Final build. East-end windows on both storeys either side of the stack; ground windows framed in the quoin stone instead of dark shutters, so the base reads as stone; a bench beside the front door. |

## Delivered
runs/20261001-175049-timber-house (build 8). Five builds are lint-clean (3, 4, 5, 7, 8). Among those, builds 4, 7 and 8 tie on the highest critic sum, 32, so the rule falls through to the latest build, which is 8. After the final build the palette checks were read again against its `query stats` histogram. The roof holds only spruce_stairs, dark_oak_stairs, dark_oak_slab, spruce/dark_oak planks and moss_block. The walls hold cobblestone, andesite, stone, stone_bricks, mossy variants and calcite. So roof and wall still share no family. The only timbers are dark oak (log, stripped log, stairs, slab, trapdoor, fence) and spruce (planks, stairs, slab, door, fence), so the second check still holds too. No block from the `never` list appears.

## Known issues
- The attic (123 cells) has only two lanterns, both in the west half. The bed by the chimney sits in the dark east end and the room is sparsely furnished. Shows in cut_y18 and the level 3 plan.
- The two first-floor bedrooms hold a bed, a carpet and a barrel each, with no chest, table or seat. Shows in cut_y11.
- The ground storey is one open hall: counter, table, hearth and stair foot share it with no division. Shows in cut_y06.
- The west outshot's pent roof reads as a near-flat board deck from the west. Shows in iso_270 and iso_225.
- The long faces have no dark plinth standing proud between the jetty posts, and the foot of the wall reads pale rather than dark and mossy. Shows in iso_000 and iso_180.
- Roof moss runs in thin stripes near the north-west eave and down the east verge, not in clumps. Shows in iso_180 and iso_090.
- The dormers sit one cell off the window bays below, and their ridges run up to the main ridge, so from above the roof reads as a cross. Shows in iso_000, iso_180 and top.
- The ground-floor window heads meet the jetty beam with no lintel of their own, and no window carries shutters. Shows in iso_000 and iso_180.
- Reaching the attic means passing through both bedrooms. Shows in the level 2 plan.

## What the vocabulary lacked
- Diagonal braces in a timber frame: there is no primitive for a brace across a panel, so the frame is posts, sill beam, mid-rail and wall plate only.
- A jetty as a technique: the jettied upper storey, its proud bressummer ring and the posts under it were all hand-composed from floor, beam and pillar. A `jetty(walls, outward, depth)` that lays the overhanging deck, the bressummer and corbels would have saved most of the upper-storey code.
- A fascia for an eave that has posts rising into it: `roof_trim(fascia=)` hangs a slab only where there is air beneath, and the posts sit right there. Open trapdoors placed one by one stood in for it.
- A dormer roof that stops short of the main ridge: `dormer` runs its little ridge back until it meets the main skin, so on a 45-degree roof a dormer at the eave reaches the main ridge and reads as a cross-wing.
- A lean-to pitch steeper than half a block a cell: `lean_to` only drops half a course per cell, so the outshot reads nearly flat from the gable.
- `apron` reads the region's bottom course as grade. Handing it the walls region (which starts one course above the deck) silently raised the turf a course; lint caught it as flat walls one build later.
